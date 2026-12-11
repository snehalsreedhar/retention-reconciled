"""Stage 2: the specification curve, which choices matter, the joint test, reference points
and event studies.

    python -m retention.curve                 # everything, after the grid is locked
    python -m retention.curve --draws 100     # quicker joint test while iterating
    python -m retention.curve --no-cache      # ignore cache/stage2 and re-estimate everything

Specification results and the joint test are cached in cache/stage2/<fingerprint>/, where the
fingerprint covers the cohort panel and the estimation code (spec.py, and the joint-test
functions here). Change either and everything is re-estimated; change only a figure and nothing
is. One JSON file per specification, so adding a grid option (a logged deviation) only
estimates the new specifications.

Refuses to run until the pre-registered grid is locked (git tag grid-v1), because these are
post-period estimates. Outputs go to reports/stage2/ (numbers) and reports/figures/ (PNGs).
"""

from __future__ import annotations

import argparse
import hashlib
import inspect
import json
import subprocess
import sys
from pathlib import Path

import duckdb
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from retention import config, spec
from retention.figures import FIG_DIR, GRID, TEXT, TEXT_2

OUT_DIR = config.ROOT / "reports" / "stage2"
CACHE_DIR = config.ROOT / "cache" / "stage2"
LOCK_TAG = "grid-v1"
BLUE = "#257de0"  # Stack Overflow's color in every figure


# --- guard ----------------------------------------------------------------------------------


def require_lock() -> None:
    try:
        tags = subprocess.run(
            ["git", "tag", "-l", LOCK_TAG],
            cwd=config.ROOT,
            capture_output=True,
            text=True,
            check=True,
        ).stdout.split()
    except (OSError, subprocess.CalledProcessError) as e:
        raise SystemExit(f"Can't check for the {LOCK_TAG} tag: {e}") from e
    if LOCK_TAG not in tags:
        raise SystemExit(
            f"The grid isn't locked: no git tag {LOCK_TAG}. Commit docs/grid.md and run\n"
            f"  git tag {LOCK_TAG}\nbefore computing any post-period estimate."
        )


# --- data -----------------------------------------------------------------------------------


def build_panel() -> pd.DataFrame:
    """Run sql/cohort_panel.sql over every site's newcomer table; cache as CSV."""
    con = duckdb.connect()
    glob = (config.PARQUET_DIR / "*" / "newcomers.parquet").as_posix()
    con.execute(f"SET VARIABLE newcomers_glob = '{glob}'")
    panel = con.execute((config.ROOT / "sql" / "cohort_panel.sql").read_text()).fetchdf()
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    panel.to_csv(OUT_DIR / "cohort_panel.csv", index=False)
    return panel


# --- cache ----------------------------------------------------------------------------------


def fingerprint(panel: pd.DataFrame) -> str:
    """Hash of the raw cohort panel and spec.py: what every specification estimate depends on."""
    h = hashlib.sha256()
    h.update(",".join(panel.columns).encode())
    h.update(pd.util.hash_pandas_object(panel, index=False).to_numpy().tobytes())
    h.update(Path(spec.__file__).read_bytes())
    return h.hexdigest()[:16]


def _json_default(o):
    return o.item() if hasattr(o, "item") else str(o)


def cached_spec(s: dict, panel: pd.DataFrame, cache: Path | None) -> dict:
    """run_spec(), read from cache/stage2/<fingerprint>/specs/ when already estimated."""
    if cache is None:
        return spec.run_spec(s, panel)
    path = cache / "specs" / ("__".join(s[k] for k in spec.SPEC_GRID) + ".json")
    if path.exists():
        return json.loads(path.read_text())
    res = spec.run_spec(s, panel)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(res, default=_json_default))
    return res


# --- the curve ------------------------------------------------------------------------------


def run_curve(panel: pd.DataFrame, cache: Path | None = None) -> pd.DataFrame:
    rows = [{**s, **cached_spec(s, panel, cache)} for s in spec.grid()]
    curve = pd.DataFrame(rows)
    curve["primary"] = np.all([curve[k] == v for k, v in spec.PRIMARY.items()], axis=0)
    curve["sig_negative"] = (curve.p < 0.05) & (curve.effect < 0)
    return curve.sort_values("effect").reset_index(drop=True)


def choice_importance(curve: pd.DataFrame) -> pd.DataFrame:
    """Regress the estimates on choice indicators; each choice's share of the variance.

    The grid is a full factorial, so the choices are orthogonal and each choice's share is
    the R-squared of the estimates on that choice alone. 'interactions' is what's left.
    """
    d = curve.dropna(subset=["effect"])
    y = d.effect.to_numpy()
    tss = ((y - y.mean()) ** 2).sum()
    X = pd.get_dummies(d[list(spec.SPEC_GRID)], drop_first=True).astype(float)
    X.insert(0, "const", 1.0)
    beta, *_ = np.linalg.lstsq(X.to_numpy(), y, rcond=None)

    rows = []
    for choice, options in spec.SPEC_GRID.items():
        means = d.groupby(choice).effect.mean()
        ess = d.groupby(choice).effect.agg(lambda s: len(s) * (s.mean() - y.mean()) ** 2).sum()
        for opt in options:
            col = f"{choice}_{opt}"
            rows.append(
                {
                    "choice": choice,
                    "option": opt,
                    "mean_effect": means.get(opt, np.nan),
                    "coef_vs_first_option": beta[list(X.columns).index(col)]
                    if col in X.columns
                    else 0.0,
                    "variance_share": ess / tss if tss > 0 else np.nan,
                }
            )
    out = pd.DataFrame(rows)
    main = out.drop_duplicates("choice").variance_share.sum()
    out.attrs["interactions_share"] = 1 - main
    return out


# --- joint test: forced-null moving-block bootstrap -----------------------------------------


def _null_frames(panel: pd.DataFrame, curve: pd.DataFrame, calendar: pd.PeriodIndex):
    """For each specification: design matrix and outcome with its own effect removed,
    stored by calendar position so one block draw can be applied to every specification."""
    out = []
    for _, row in curve.iterrows():
        s = {k: row[k] for k in spec.SPEC_GRID}
        df = spec.spec_frame(panel, s)
        X, names = spec.design(df, s["counterfactual"])
        y = df.y.to_numpy()
        if np.isnan(row.effect):
            out.append(None)
            continue
        beta, _ = spec.ols_hac(X, y)
        # impose the null: remove the post-period level (and slope) change
        drop = [names.index(c) for c in ("post", "post_slope") if c in names]
        y_null = y - X[:, drop] @ beta[drop]
        pos = np.full(len(calendar), -1)
        pos[calendar.get_indexer(df.index)] = np.arange(len(df))
        out.append((X, y_null, pos, names.index("post")))
    return out


def _curve_stats(effects: np.ndarray, z: np.ndarray, p: np.ndarray) -> tuple[float, float, float]:
    ok = np.isfinite(effects) & np.isfinite(z)
    if not ok.any():
        return np.nan, np.nan, np.nan
    e, zz, pp = effects[ok], z[ok], p[ok]
    return (
        float(np.median(e)),
        float(np.mean((pp < 0.05) & (e < 0))),
        float(zz.sum() / np.sqrt(len(zz))),
    )


def _p(as_extreme: np.ndarray) -> float:
    return float((as_extreme.sum() + 1) / (len(as_extreme) + 1))


def joint_test(
    panel: pd.DataFrame, curve: pd.DataFrame, draws: int = 500, block: int = 6, seed: int = 20261211
) -> dict:
    """Simonsohn, Simmons & Nelson (2020) joint inference, one-sided (drop in retention).

    Each draw resamples calendar months in moving blocks (the same months for every
    specification, so their correlation is kept) from data where every specification's own
    effect has been removed, then re-estimates all of them.
    """
    calendar = pd.period_range(
        min(pd.Period(spec.SPEC_GRID["pre_start"][0], "M"), panel.month.min()),
        panel.month.max(),
        freq="M",
    )
    frames = _null_frames(panel, curve, calendar)
    rng = np.random.default_rng(seed)
    L = len(calendar)
    n_blocks = int(np.ceil(L / block))
    null = np.full((draws, 3), np.nan)
    for d in range(draws):
        starts = rng.integers(0, L - block + 1, size=n_blocks)
        idx = (starts[:, None] + np.arange(block)).ravel()[:L]
        eff, z, p = (np.full(len(frames), np.nan) for _ in range(3))
        for i, f in enumerate(frames):
            if f is None:
                continue
            X, y, pos, j = f
            rows = pos[idx]
            rows = rows[rows >= 0]
            Xb = X[rows]
            post = Xb[:, j]
            if post.sum() < 3 or (1 - post).sum() < 3 or len(rows) <= X.shape[1] + 1:
                continue
            beta, cov = spec.ols_hac(Xb, y[rows])
            se = np.sqrt(max(cov[j, j], 0.0))
            if se > 0:
                eff[i], z[i] = beta[j], beta[j] / se
                p[i] = spec._p_two_sided(z[i])
        null[d] = _curve_stats(eff, z, p)

    obs = _curve_stats(curve.effect.to_numpy() / 100, curve.z.to_numpy(), curve.p.to_numpy())
    valid = ~np.isnan(null).any(axis=1)
    nv = null[valid]
    return {
        "draws": draws,
        "valid_draws": int(valid.sum()),
        "block_months": block,
        "seed": seed,
        "observed": {
            "median_effect_pp": 100 * obs[0],
            "share_sig_negative": obs[1],
            "stouffer_z": obs[2],
        },
        # (count + 1) / (draws + 1): a p-value can't be smaller than one draw allows
        "p_values_one_sided": {
            "median_effect": _p(nv[:, 0] <= obs[0]),
            "share_sig_negative": _p(nv[:, 1] >= obs[1]),
            "stouffer_z": _p(nv[:, 2] <= obs[2]),
        },
        "null_median_effect_pp_95": [float(100 * q) for q in np.quantile(nv[:, 0], [0.025, 0.975])],
    }


# --- figures --------------------------------------------------------------------------------

OPTION_LABELS = {
    "first_question": "first question",
    "first_post": "first post",
    "any_post_90d": "any post, 90 days",
    "any_post_365d": "any post, 365 days",
    "question_365d": "question, 365 days",
    "own_trend": "own pre-trend",
    "did": "vs math sites",
    "did_trend": "vs math sites + trend",
    "2018-01": "pre from 2018-01",
    "2020-07": "pre from 2020-07",
    "2024-05": "post to 2024-05",
    "last_complete": "post to last complete",
}
CHOICE_LABELS = {
    "newcomer_def": "Newcomer",
    "outcome": "Retained",
    "counterfactual": "Counterfactual",
    "pre_start": "Pre-period",
    "post_end": "Post-period",
}


def _style(ax) -> None:
    for side in ("top", "right", "left"):
        ax.spines[side].set_visible(False)
    ax.spines["bottom"].set_color(GRID)
    ax.tick_params(colors=TEXT_2, length=0)


def curve_figure(curve: pd.DataFrame, refs: dict[str, dict], stem) -> None:
    n_opt = sum(len(v) for v in spec.SPEC_GRID.values())
    fig, (top, bot) = plt.subplots(
        2,
        1,
        figsize=(11, 8.6),
        dpi=150,
        sharex=True,
        gridspec_kw={"height_ratios": [1.35, 1], "hspace": 0.06},
    )
    x = np.arange(len(curve))
    sig = curve.ci_high < 0
    top.vlines(x, curve.ci_low, curve.ci_high, color=BLUE, lw=1, alpha=0.45)
    top.scatter(x[sig], curve.effect[sig], s=22, color=BLUE, zorder=3, label="95% interval below 0")
    top.scatter(
        x[~sig],
        curve.effect[~sig],
        s=22,
        facecolor="white",
        edgecolor=BLUE,
        lw=1.4,
        zorder=3,
        label="interval includes 0",
    )
    pr = curve.index[curve.primary]
    if len(pr):
        top.scatter(pr, curve.effect[pr], s=110, facecolor="none", edgecolor=TEXT, lw=1.4, zorder=4)
        top.annotate(
            "primary",
            (pr[0], curve.effect[pr[0]]),
            xytext=(6, -14),
            textcoords="offset points",
            color=TEXT,
            fontsize=8,
        )
    top.axhline(0, color=TEXT_2, lw=0.8)
    shown = sorted(
        ((k, r["effect"]) for k, r in refs.items() if np.isfinite(r.get("effect", np.nan))),
        key=lambda kv: kv[1],
    )
    for _, eff in shown:
        top.axhline(eff, color=TEXT_2, lw=1, ls=(0, (4, 3)))
    # one label per group of lines that sit too close to read apart
    lo, hi = top.get_ylim()
    groups: list[list[tuple[str, float]]] = []
    for kv in shown:
        if groups and kv[1] - groups[-1][-1][1] < 0.04 * (hi - lo):
            groups[-1].append(kv)
        else:
            groups.append([kv])
    for g in groups:
        top.annotate(
            " " + ", ".join(f"{k}: {e:.1f}" for k, e in g),
            (1.0, np.mean([e for _, e in g])),
            xycoords=("axes fraction", "data"),
            color=TEXT,
            fontsize=8,
            va="center",
        )
    top.set_ylabel("Effect on retention (percentage points)", color=TEXT_2)
    top.yaxis.grid(True, color=GRID, lw=0.8)
    top.set_axisbelow(True)
    top.legend(frameon=False, loc="lower left", bbox_to_anchor=(0.0, 1.0), ncol=2, fontsize=8)
    _style(top)
    top.set_title(
        f"Newcomer retention effect across {len(curve)} pre-registered specifications",
        loc="left",
        color=TEXT,
        fontsize=12,
        pad=24,
    )

    row, yticks, ylabels = 0, [], []
    for choice, options in spec.SPEC_GRID.items():
        for opt in options:
            on = (curve[choice] == opt).to_numpy()
            bot.scatter(x[on], np.full(on.sum(), row), s=9, color=TEXT, marker="s")
            yticks.append(row)
            ylabels.append(f"{CHOICE_LABELS[choice]}: {OPTION_LABELS[opt]}")
            row += 1
        bot.axhline(row - 0.5, color=GRID, lw=0.8)
    bot.set_yticks(yticks, ylabels, fontsize=8, color=TEXT)
    bot.set_ylim(n_opt - 0.5, -0.5)
    bot.set_xlabel("Specifications, sorted by estimate", color=TEXT_2)
    bot.set_xticks([])
    _style(bot)
    fig.text(
        0.01,
        0.005,
        "Dashed lines: reference points P (Pospisil's before/after design), R (Research Square "
        "design applied to Stack Overflow), U (Russian Stack Overflow control). See docs/grid.md.",
        color=TEXT_2,
        fontsize=8,
    )
    fig.subplots_adjust(left=0.27, right=0.9, top=0.91, bottom=0.07)
    fig.savefig(stem.with_suffix(".png"))
    plt.close(fig)


def event_figure(es: pd.DataFrame, stem) -> None:
    cfs = list(es.counterfactual.unique())
    fig, axes = plt.subplots(1, len(cfs), figsize=(12, 4.2), dpi=150, sharey=True)
    axes = np.atleast_1d(axes)
    colors = {"pre": TEXT_2, "transition": "#b3b3b3", "post": BLUE}
    for ax, cf in zip(axes, cfs):
        d = es[es.counterfactual == cf]
        for period in ("pre", "transition", "post"):
            g = d[d.period == period]
            if g.empty:
                continue
            ax.vlines(g.k, g.ci_low, g.ci_high, color=colors[period], lw=1)
            ax.scatter(g.k, g.coef, s=16, color=colors[period], label=period, zorder=3)
        ax.axhline(0, color=TEXT_2, lw=0.8)
        ax.axvline(-0.5, color=TEXT_2, lw=1, ls=(0, (4, 3)))
        ax.set_title(OPTION_LABELS[cf], loc="left", color=TEXT, fontsize=10)
        ax.set_xlabel("Quarters from December 2022", color=TEXT_2)
        ax.yaxis.grid(True, color=GRID, lw=0.8)
        ax.set_axisbelow(True)
        _style(ax)
    axes[0].set_ylabel("Gap vs reference quarter (points)", color=TEXT_2)
    axes[-1].legend(frameon=False, fontsize=8, loc="lower left")
    fig.suptitle(
        "Event study at the primary specification, by counterfactual",
        x=0.01,
        ha="left",
        color=TEXT,
        fontsize=12,
    )
    fig.text(
        0.01,
        0.01,
        "Reference: last clean pre-period quarter. Transition cohorts (partly exposed) are shown "
        "but excluded from estimates. Trend panels are detrended on clean pre-period months.",
        color=TEXT_2,
        fontsize=8,
    )
    fig.subplots_adjust(left=0.06, right=0.99, top=0.85, bottom=0.2, wspace=0.08)
    fig.savefig(stem.with_suffix(".png"))
    plt.close(fig)


def cached_joint_test(
    panel: pd.DataFrame, curve: pd.DataFrame, draws: int, cache: Path | None
) -> dict:
    """joint_test(), cached by the panel/spec fingerprint, the joint-test code and draws."""
    if cache is None:
        return joint_test(panel, curve, draws=draws)
    code = "".join(inspect.getsource(f) for f in (_null_frames, _curve_stats, _p, joint_test))
    key = hashlib.sha256(f"{code}|{draws}".encode()).hexdigest()[:12]
    path = cache / f"joint_{key}.json"
    if path.exists():
        return json.loads(path.read_text())
    res = joint_test(panel, curve, draws=draws)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(res, indent=2))
    return res


# --- main -----------------------------------------------------------------------------------


def run_all(panel: pd.DataFrame, draws: int = 500, use_cache: bool = True) -> dict:
    cache = CACHE_DIR / fingerprint(panel) if use_cache else None
    panel = spec.prepare_panel(panel)
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    FIG_DIR.mkdir(parents=True, exist_ok=True)

    curve = run_curve(panel, cache)
    curve.to_csv(OUT_DIR / "curve.csv", index=False)

    importance = choice_importance(curve)
    importance.to_csv(OUT_DIR / "choice_importance.csv", index=False)

    refs = spec.reference_points(panel)
    pd.DataFrame(refs).T.rename_axis("point").to_csv(OUT_DIR / "reference_points.csv")

    es = pd.concat(
        [
            spec.event_study(panel, {**spec.PRIMARY, "counterfactual": cf})
            for cf in spec.SPEC_GRID["counterfactual"]
        ],
        ignore_index=True,
    )
    es.to_csv(OUT_DIR / "event_study.csv", index=False)

    joint = cached_joint_test(panel, curve, draws, cache)

    curve_figure(curve, refs, FIG_DIR / "stage2_specification_curve")
    event_figure(es, FIG_DIR / "stage2_event_study")

    prim = curve[curve.primary].iloc[0]
    main = importance.drop_duplicates("choice").set_index("choice").variance_share
    summary = {
        "specifications": len(curve),
        "estimated": int(curve.effect.notna().sum()),
        "effect_range_pp": [float(curve.effect.min()), float(curve.effect.max())],
        "median_effect_pp": float(curve.effect.median()),
        "share_sig_negative": float(curve.sig_negative.mean()),
        "primary": {
            k: (float(prim[k]) if isinstance(prim[k], (int, float, np.floating)) else prim[k])
            for k in ("effect", "ci_low", "ci_high", "effect_rel", "so_pre_rate", "so_post_rate")
        },
        "variance_share_by_choice": {k: float(v) for k, v in main.items()},
        "variance_share_interactions": float(importance.attrs["interactions_share"]),
        "reference_points_pp": {
            k: {"effect": float(v["effect"]), "ci": [float(v["ci_low"]), float(v["ci_high"])]}
            for k, v in refs.items()
            if np.isfinite(v.get("effect", np.nan))
        },
        "joint_test": joint,
    }
    (OUT_DIR / "summary.json").write_text(json.dumps(summary, indent=2))
    print(json.dumps(summary, indent=2))
    return summary


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawTextHelpFormatter)
    ap.add_argument("--draws", type=int, default=500, help="joint-test bootstrap draws")
    ap.add_argument(
        "--use-cached-panel",
        action="store_true",
        help="read reports/stage2/cohort_panel.csv instead of rebuilding it from parquet",
    )
    ap.add_argument("--no-cache", action="store_true", help="ignore and don't write cache/stage2")
    args = ap.parse_args(argv)
    require_lock()
    panel = pd.read_csv(OUT_DIR / "cohort_panel.csv") if args.use_cached_panel else build_panel()
    run_all(panel, draws=args.draws, use_cache=not args.no_cache)
    return 0


if __name__ == "__main__":
    sys.exit(main())
