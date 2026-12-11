"""Stage 3: composition versus behaviour.

    python -m retention.composition pool          # has the newcomer pool changed?
    python -m retention.composition decompose     # composition vs unexplained, bootstrap
                                                  # (resumable: rerun until all draws are done)

Newcomer = first question on the site (stage 3 uses this definition only). Arrival features
come from sql/arrival_features.sql and are fixed when the first question is posted.
Plan and fixed rules: docs/decomposition.md. Outputs: reports/stage3/ and reports/figures/.
"""

from __future__ import annotations

import argparse
import json
import sys
import time

import duckdb
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from retention import config, reweight
from retention.figures import FIG_DIR, GRID, TEXT, TEXT_2

OUT_DIR = config.ROOT / "reports" / "stage3"
CACHE = config.ROOT / "cache" / "stage3"
BLUE = "#257de0"  # Stack Overflow's color in every figure
ORANGE = "#f47230"

SITES = ("stackoverflow", "math", "mathoverflow")
# Reference (pre-period) mix: arrivals whose 365-day window ends before ChatGPT, after the
# COVID months; arrival features only exist from 2020 (grid option pre_start = 2020-07).
REF = ("2020-07", "2021-11")
POST = ("2022-12", "2024-05")  # primary post-period (before Staging Ground)
LATE = ("2024-06", "2025-03")  # rest of the 365-day post-period (post_end = last_complete)
TOP_TAGS = {"stackoverflow": 50, "math": 30, "mathoverflow": 30}
HOUR_BLOCKS = 6  # 4-hour blocks of the UTC posting hour
AGE_BINS = [
    (-1, 0, "age_same_day"),
    (0, 30, "age_1_30d"),
    (30, 365, "age_31_365d"),
    (365, 10**6, "age_over_1y"),
]


# --- data -----------------------------------------------------------------------------------


def build_arrivals(site: str, rebuild: bool = False) -> str:
    """Run sql/arrival_features.sql for one site; cache to cache/stage3/<site>_arrivals.parquet."""
    out = CACHE / f"{site}_arrivals.parquet"
    if out.exists() and not rebuild:
        return out.as_posix()
    CACHE.mkdir(parents=True, exist_ok=True)
    d = config.PARQUET_DIR / site
    con = _connect()
    variables = {
        "newcomers_path": (d / "newcomers.parquet").as_posix(),
        "users_path": (d / "users.parquet").as_posix(),
        "text_path": (d / "posts_text.parquet").as_posix(),
        "arrivals_from": config.TEXT_SINCE,
        "vocab_from": config.TEXT_SINCE,
        "vocab_to": "2022-12-01",
    }
    for k, v in variables.items():
        con.execute(f"SET VARIABLE {k} = '{v}'")
    query = (config.ROOT / "sql" / "arrival_features.sql").read_text().strip().rstrip(";")
    con.execute(f"COPY ({query}) TO '{out.as_posix()}' (FORMAT parquet, COMPRESSION zstd)")
    return out.as_posix()


def _connect() -> duckdb.DuckDBPyConnection:
    con = duckdb.connect()
    tmp = config.ROOT / "data" / "tmp"
    tmp.mkdir(parents=True, exist_ok=True)
    con.execute(f"SET temp_directory = '{tmp.as_posix()}'")
    con.execute("SET preserve_insertion_order = false")
    return con


def top_tags(path: str, k: int, start: str = REF[0]) -> list[str]:
    """The k most used tags on first questions from `start` on (pre and post together)."""
    return [
        r[0]
        for r in duckdb.sql(
            f"""
            SELECT tag FROM (SELECT unnest(tags) AS tag FROM '{path}'
                             WHERE cohort_month >= DATE '{start}-01')
            GROUP BY tag ORDER BY COUNT(*) DESC, tag LIMIT {k}
            """
        ).fetchall()
    ]


def load(site: str, start: str = REF[0], rebuild: bool = False) -> tuple[pd.DataFrame, list[str]]:
    """Arrival table for one site from `start` on, with one indicator per top tag."""
    path = build_arrivals(site, rebuild)
    tags = top_tags(path, TOP_TAGS[site], start)
    tag_cols = ", ".join(
        f"list_contains(tags, '{t.replace(chr(39), chr(39) * 2)}') AS \"tag:{t}\"" for t in tags
    )
    df = duckdb.sql(
        f"""
        SELECT * EXCLUDE (tags), {tag_cols}
        FROM '{path}' WHERE cohort_month >= DATE '{start}-01'
        """
    ).df()
    df["month"] = pd.to_datetime(df.cohort_month).dt.to_period("M")
    return df, tags


def period_of(month: pd.Series) -> pd.Series:
    """'ref', 'post', 'late' or None (transition and other months)."""
    out = pd.Series(None, index=month.index, dtype=object)
    for name, (a, b) in {"ref": REF, "post": POST, "late": LATE}.items():
        out[(month >= pd.Period(a, "M")) & (month <= pd.Period(b, "M"))] = name
    return out


# --- features -------------------------------------------------------------------------------


def features(df: pd.DataFrame, tags: list[str]) -> tuple[np.ndarray, list[str], dict[str, str]]:
    """Design matrix of arrival features (no intercept), names, and each feature's group.

    Groups: topic (tags), question (length, code), timing (hour, weekday), asker (account
    age, answered before asking). Categorical features keep every level: the logit has an
    L2 penalty, and the linear decomposition reports group totals, which don't depend on the
    baseline level.
    """
    cols: dict[str, np.ndarray] = {}
    group: dict[str, str] = {}

    def add(name, values, g):
        cols[name] = np.asarray(values, dtype=np.float64)
        group[name] = g

    for t in tags:
        add(f"tag:{t}", df[f"tag:{t}"], "topic")
    add("new_tag", df.n_new_tags > 0, "topic")
    for k in range(1, 6):
        add(f"n_tags_{k}", df.n_tags == k, "topic")

    lt, lb = np.log1p(df.title_chars), np.log1p(df.body_chars)
    add("log_title", lt, "question")
    add("log_title_sq", (lt - lt.mean()) ** 2, "question")
    add("log_body", lb, "question")
    add("log_body_sq", (lb - lb.mean()) ** 2, "question")
    add("has_code", df.has_code, "question")
    add("has_code_block", df.has_code_block, "question")

    block = df.hour_utc // (24 // HOUR_BLOCKS)
    for b in range(HOUR_BLOCKS):
        h = 24 // HOUR_BLOCKS
        add(f"hour_{b * h:02d}_{(b + 1) * h:02d}", block == b, "timing")
    add("weekend", df.weekday >= 6, "timing")

    age = df.account_age_days
    for lo, hi, name in AGE_BINS:
        add(name, (age > lo) & (age <= hi), "asker")
    add("answered_before_asking", df.answered_before_asking, "asker")

    names = list(cols)
    return np.column_stack([cols[n] for n in names]), names, group


# --- has the newcomer pool changed? ---------------------------------------------------------


def pool_shift(df: pd.DataFrame, tags: list[str]) -> pd.DataFrame:
    """Mean of every arrival feature by period, and the standardized difference vs ref."""
    X, names, group = features(df, tags)
    per = period_of(df.month)
    rows = []
    for j, n in enumerate(names):
        x = X[:, j]
        r = {"feature": n, "group": group[n]}
        for p in ("ref", "post", "late"):
            r[p] = x[(per == p).to_numpy()].mean()
        sd = np.sqrt((x[(per == "ref").to_numpy()].var() + x[(per == "post").to_numpy()].var()) / 2)
        r["smd_post"] = (r["post"] - r["ref"]) / sd if sd > 0 else np.nan
        sd_l = np.sqrt(
            (x[(per == "ref").to_numpy()].var() + x[(per == "late").to_numpy()].var()) / 2
        )
        r["smd_late"] = (r["late"] - r["ref"]) / sd_l if sd_l > 0 else np.nan
        rows.append(r)
    out = pd.DataFrame(rows)
    # plain-language extras for the README (not model features)
    extras = []
    for p in ("ref", "post", "late"):
        d = df[(per == p).to_numpy()]
        extras.append(
            {
                "period": p,
                "newcomers": len(d),
                "months": d.month.nunique(),
                "median_body_chars": d.body_chars.median(),
                "median_title_chars": d.title_chars.median(),
                "share_new_tag": (d.n_new_tags > 0).mean(),
                "share_has_code_block": d.has_code_block.mean(),
                "share_account_same_day": (d.account_age_days <= 0).mean(),
                "share_answered_before": d.answered_before_asking.mean(),
                "retention_365d": d.any_post_365d.mean(),
            }
        )
    return out, pd.DataFrame(extras)


LABELS = {
    "log_body": "Body length (log)",
    "log_title": "Title length (log)",
    "has_code": "Has inline code",
    "has_code_block": "Has a code block",
    "new_tag": "Uses a tag new since ChatGPT",
    "age_same_day": "Account created the same day",
    "age_1_30d": "Account 1-30 days old",
    "age_31_365d": "Account 31-365 days old",
    "age_over_1y": "Account over a year old",
    "answered_before_asking": "Answered before first asking",
    "weekend": "Asked at the weekend",
    "n_tags_1": "One tag",
    "n_tags_5": "Five tags",
}


def pool_figure(shift: pd.DataFrame, stem) -> None:
    """Standardized differences vs the reference period: interpretable features plus the
    largest tag movers."""
    s = shift.copy()
    s["label"] = s.feature.map(LABELS)
    tags = s[s.feature.str.startswith("tag:")]
    movers = tags.reindex(tags.smd_post.abs().sort_values(ascending=False).index).head(8)
    movers = movers.assign(label="Tag: " + movers.feature.str[4:])
    hours = s[s.feature.str.startswith("hour_")].assign(
        label=lambda d: "Asked " + d.feature.str[5:7] + "-" + d.feature.str[8:10] + " UTC"
    )
    show = pd.concat([s.dropna(subset=["label"]), hours, movers]).sort_values("smd_post")

    fig, ax = plt.subplots(figsize=(9, 0.32 * len(show) + 1.6), dpi=150)
    y = np.arange(len(show))
    ax.axvline(0, color=TEXT_2, lw=0.8)
    for v in (-0.1, 0.1):
        ax.axvline(v, color=GRID, lw=0.8, ls="--")
    ax.hlines(y, 0, show.smd_post, color=GRID, lw=1.5)
    ax.scatter(show.smd_post, y, color=BLUE, s=28, zorder=3, label="Dec 2022 - May 2024")
    ax.scatter(
        show.smd_late, y, color=ORANGE, s=18, zorder=3, marker="D", label="Jun 2024 - Mar 2025"
    )
    ax.set_yticks(y, show.label, fontsize=8.5, color=TEXT)
    ax.set_xlabel("Standardized difference from Jul 2020 - Nov 2021 newcomers", color=TEXT_2)
    ax.set_title(
        "Stack Overflow's first-question newcomers after ChatGPT, vs Jul 2020 - Nov 2021",
        loc="left",
        color=TEXT,
        fontsize=12,
    )
    ax.legend(frameon=False, fontsize=8.5, loc="lower right")
    for sp in ("top", "right", "left"):
        ax.spines[sp].set_visible(False)
    ax.tick_params(length=0)
    fig.tight_layout()
    fig.savefig(stem.with_suffix(".png"))
    plt.close(fig)


def run_pool(site: str = "stackoverflow") -> None:
    df, tags = load(site)
    shift, extras = pool_shift(df, tags)
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    shift.to_csv(OUT_DIR / f"pool_shift_{site}.csv", index=False)
    extras.to_csv(OUT_DIR / f"pool_summary_{site}.csv", index=False)
    if site == "stackoverflow":
        pool_figure(shift, FIG_DIR / "stage3_pool_shift")
    print(extras.to_string(index=False))
    print(shift.sort_values("smd_post", key=abs, ascending=False).head(15).to_string(index=False))


# --- decomposition --------------------------------------------------------------------------

OUTCOMES = ("any_post_365d", "any_post_90d", "question_365d")
SEED = 20261211
DRAWS = 500
TRIM = 0.999
BOOT_DIR = CACHE / "bootstrap"


def _setup(site: str = "stackoverflow"):
    """Rows in the three analysis periods only, their features, periods and outcomes."""
    df, tags = load(site)
    per = period_of(df.month)
    df = df[per.notna().to_numpy()].reset_index(drop=True)
    per = period_of(df.month).to_numpy()
    X, names, groups = features(df, tags)
    Y = {o: df[o].to_numpy(dtype=float) for o in OUTCOMES}
    months = df.month.map(lambda m: m.ordinal).to_numpy()
    return df, X, names, groups, per, Y, months


def month_freq(months: np.ndarray, rng: np.random.Generator) -> np.ndarray:
    """Frequency weight per row: how many times its arrival month was drawn."""
    uniq, inv = np.unique(months, return_inverse=True)
    counts = np.bincount(rng.integers(0, len(uniq), len(uniq)), minlength=len(uniq))
    return counts[inv].astype(float)


def _decompose_all(X, Y, per, target, trim=TRIM, f=None, scale=None, init=None, both=True):
    """Weights for `target` vs ref, and the decomposition for every outcome."""
    ref, tgt = per == "ref", per == target
    fr = None if f is None else f[ref]
    ft = None if f is None else f[tgt]
    W = reweight.dfl_weights(
        X[tgt], X[ref], trim_q=trim, f_target=ft, f_ref=fr, scale=scale, init=init
    )
    rows = []
    for o in OUTCOMES:
        d = reweight.decompose(Y[o][ref], Y[o][tgt], W.w, f_pre=fr, f_post=ft)
        rows.append({"period": target, "outcome": o, "reference": "post_to_pre", **d})
    if both:
        Wr = reweight.dfl_weights(X[ref], X[tgt], trim_q=trim)
        for o in OUTCOMES:
            d = reweight.decompose(Y[o][ref], Y[o][tgt], Wr.w, reweighted="pre")
            rows.append({"period": target, "outcome": o, "reference": "pre_to_post", **d})
    return W, rows


def _boot_draw(i, X, Y, per, months, scales, inits) -> dict:
    rng = np.random.default_rng([SEED, i])
    f = np.zeros(len(per))
    for p in ("ref", "post", "late"):
        m = per == p
        f[m] = month_freq(months[m], rng)
    out = {"draw": i}
    for target in ("post", "late"):
        _, rows = _decompose_all(
            X, Y, per, target, f=f, scale=scales[target], init=inits[target], both=False
        )
        for r in rows:
            for k in ("raw", "composition", "unexplained", "share_composition"):
                out[f"{target}|{r['outcome']}|{k}"] = r[k]
    return out


def run_decompose(draws: int = DRAWS, max_seconds: float | None = None) -> bool:
    """Point estimates, diagnostics, and as many bootstrap draws as fit in max_seconds.

    Returns True once every draw is done and the summary has been written.
    """
    t0 = time.time()
    df, X, names, groups, per, Y, months = _setup()
    ref = per == "ref"
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    BOOT_DIR.mkdir(parents=True, exist_ok=True)

    # point estimates: both references, and trimming variants for the primary reference
    rows, W_main, scales, inits = [], {}, {}, {}
    for target in ("post", "late"):
        tgt = per == target
        scales[target] = reweight.standardize(np.vstack([X[tgt], X[ref]]))
        W, r = _decompose_all(X, Y, per, target, scale=scales[target])
        W_main[target], inits[target] = W, (W.coef, W.intercept)
        rows += [{**x, "trim": "p99.9"} for x in r]
        for label, q in {"none": None, "p99": 0.99}.items():
            _, r2 = _decompose_all(X, Y, per, target, trim=q, scale=scales[target], both=False)
            rows += [{**x, "trim": label} for x in r2]
    point = pd.DataFrame(rows)

    # bootstrap draws not yet cached
    done = {int(p.stem.split("_")[1]) for p in BOOT_DIR.glob("draw_*.json")}
    todo = [i for i in range(draws) if i not in done]
    for i in todo:
        if max_seconds is not None and time.time() - t0 > max_seconds:
            break
        res = _boot_draw(i, X, Y, per, months, scales, inits)
        (BOOT_DIR / f"draw_{i:04d}.json").write_text(json.dumps(res))
    n_done = len(list(BOOT_DIR.glob("draw_*.json")))
    print(f"bootstrap: {n_done}/{draws} draws cached")
    if n_done < draws:
        return False

    boot = pd.DataFrame(
        [json.loads((BOOT_DIR / f"draw_{i:04d}.json").read_text()) for i in range(draws)]
    )
    boot.to_csv(OUT_DIR / "bootstrap_draws.csv", index=False)
    for k in ("raw", "composition", "unexplained", "share_composition"):
        lo, hi = [], []
        for _, r in point.iterrows():
            col = f"{r.period}|{r.outcome}|{k}"
            primary = r.reference == "post_to_pre" and r.trim == "p99.9"
            lo.append(boot[col].quantile(0.025) if primary else np.nan)
            hi.append(boot[col].quantile(0.975) if primary else np.nan)
        point[f"{k}_lo"], point[f"{k}_hi"] = lo, hi
    point.to_csv(OUT_DIR / "decomposition.csv", index=False)

    # Oaxaca-Blinder by feature group (pre- and post-period coefficients)
    glist = [groups[n] for n in names]
    orows = []
    for target in ("post", "late"):
        tgt = per == target
        for o in OUTCOMES:
            for coefs in ("pre", "post"):
                orows.append(
                    {
                        "period": target,
                        "outcome": o,
                        "coefficients": coefs,
                        **reweight.oaxaca(X[ref], Y[o][ref], X[tgt], Y[o][tgt], glist, coefs),
                    }
                )
    pd.DataFrame(orows).to_csv(OUT_DIR / "oaxaca.csv", index=False)

    diag = diagnostics(df, X, names, per, Y, W_main)
    (OUT_DIR / "diagnostics.json").write_text(json.dumps(diag, indent=2))
    decomposition_figure(point, FIG_DIR / "stage3_decomposition")
    print(point[point.trim == "p99.9"].round(4).to_string(index=False))
    print(json.dumps(diag, indent=2))
    return True


def diagnostics(df, X, names, per, Y, W_main) -> dict:
    """Balance, trimming, common support, and how well the features predict retention."""
    from sklearn.linear_model import LogisticRegression
    from sklearn.metrics import roc_auc_score

    ref = per == "ref"
    mu, sd = reweight.standardize(X[ref])
    out: dict = {"features": len(names)}
    for o in ("any_post_365d", "any_post_90d"):
        m = LogisticRegression(C=1.0, max_iter=500).fit((X[ref] - mu) / sd, Y[o][ref])
        out[f"auc_retention_ref_{o}"] = float(
            roc_auc_score(Y[o][ref], m.predict_proba((X[ref] - mu) / sd)[:, 1])
        )
    for target, W in W_main.items():
        tgt = per == target
        before = reweight.balance(X[tgt], np.ones(tgt.sum()), X[ref])
        after = reweight.balance(X[tgt], W.w, X[ref])
        thr = float(np.quantile(W.p_ref, 0.999))
        off = W.p_target > thr
        new_tag = (df.n_new_tags.to_numpy() > 0)[tgt]
        y = Y["any_post_365d"][tgt]
        out[target] = {
            "newcomers": int(tgt.sum()),
            "max_abs_smd_before": float(np.nanmax(np.abs(before))),
            "max_abs_smd_after": float(np.nanmax(np.abs(after))),
            "feature_max_smd_after": names[int(np.nanargmax(np.abs(after)))],
            "weight_cap": W.cap,
            "n_trimmed": W.n_trimmed,
            "share_weight_trimmed": W.share_weight_trimmed,
            "effective_sample_size": float(W.w.sum() ** 2 / np.sum(W.w**2)),
            "outside_support_n": int(off.sum()),
            "outside_support_share": float(off.mean()),
            "outside_support_retention_365d": float(y[off].mean()) if off.any() else None,
            "inside_support_retention_365d": float(y[~off].mean()),
            "new_tag_share": float(new_tag.mean()),
            "new_tag_retention_365d": float(y[new_tag].mean()),
            "other_retention_365d": float(y[~new_tag].mean()),
        }
    return out


OUTCOME_LABELS = {
    "any_post_365d": "Any post within a year",
    "any_post_90d": "Any post within 90 days",
    "question_365d": "Another question within a year",
}


def decomposition_figure(point: pd.DataFrame, stem) -> None:
    """Raw change split into its unexplained and composition parts, with bootstrap intervals."""
    d = point[(point.reference == "post_to_pre") & (point.trim == "p99.9")].copy()
    d["label"] = d.outcome.map(OUTCOME_LABELS) + np.where(
        d.period == "post", "\nDec 2022 - May 2024", "\nJun 2024 - Mar 2025"
    )
    d = d.iloc[::-1].reset_index(drop=True)
    fig, ax = plt.subplots(figsize=(10, 5.6), dpi=150)
    y = np.arange(len(d))
    h = 0.32
    ax.barh(
        y + h / 2,
        100 * d.unexplained,
        height=h,
        color=BLUE,
        label="Unexplained by arrival features",
    )
    ax.barh(
        y - h / 2, 100 * d.composition, height=h, color=ORANGE, label="Composition: who arrived"
    )
    for col, off, color in (("unexplained", h / 2, TEXT), ("composition", -h / 2, TEXT)):
        ax.errorbar(
            100 * d[col],
            y + off,
            xerr=[100 * (d[col] - d[f"{col}_lo"]), 100 * (d[f"{col}_hi"] - d[col])],
            fmt="none",
            ecolor=color,
            lw=1,
            capsize=2,
        )
    ax.scatter(100 * d.raw, y + h / 2, marker="|", s=260, color=TEXT, zorder=4, label="Raw change")
    for i, r in d.iterrows():
        ax.annotate(
            f"{100 * r.composition:+.1f} ({100 * r.composition_lo:+.1f} to "
            f"{100 * r.composition_hi:+.1f})",
            (max(0.0, 100 * r.composition_hi) + 0.4, i - h / 2),
            ha="left",
            va="center",
            fontsize=8,
            color=TEXT_2,
        )
    ax.axvline(0, color=TEXT_2, lw=0.8)
    ax.set_xlim(100 * d.raw.min() - 1.5, 6.5)
    ax.set_yticks(y, d.label, fontsize=8.5, color=TEXT)
    ax.set_xlabel(
        "Change in newcomer retention vs Jul 2020 - Nov 2021 arrivals (points, 95% "
        "month-bootstrap intervals)",
        color=TEXT_2,
    )
    ax.set_title(
        "Who arrived explains almost none of Stack Overflow's newcomer retention drop",
        loc="left",
        color=TEXT,
        fontsize=11.5,
    )
    ax.legend(frameon=False, fontsize=8.5, loc="upper left", bbox_to_anchor=(0.0, -0.1), ncol=3)
    for sp in ("top", "right", "left"):
        ax.spines[sp].set_visible(False)
    ax.tick_params(length=0)
    fig.tight_layout()
    fig.savefig(stem.with_suffix(".png"))
    plt.close(fig)


# --- CLI ------------------------------------------------------------------------------------


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawTextHelpFormatter)
    ap.add_argument("step", choices=["pool", "decompose", "all"])
    ap.add_argument("--draws", type=int, default=DRAWS, help="bootstrap draws")
    ap.add_argument("--max-seconds", type=float, help="stop drawing after this long (resumable)")
    ap.add_argument("--rebuild", action="store_true", help="re-run sql/arrival_features.sql")
    args = ap.parse_args(argv)
    if args.rebuild:
        for s in SITES:
            build_arrivals(s, rebuild=True)
    if args.step in ("pool", "all"):
        for s in SITES:
            run_pool(s)
    if args.step in ("decompose", "all") and not run_decompose(args.draws, args.max_seconds):
        return 3  # bootstrap draws left: run again
    return 0


if __name__ == "__main__":
    sys.exit(main())
