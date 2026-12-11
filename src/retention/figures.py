"""Figures for the README.

    python -m retention.figures stage1
    python -m retention.figures headline   # README's first figure; needs stages 2 and 3

Each figure is saved as a PNG in reports/figures/ next to a CSV of the numbers behind it.
"""

from __future__ import annotations

import json
import sys

import duckdb
import matplotlib.dates as mdates
import matplotlib.pyplot as plt

from retention import config

FIG_DIR = config.ROOT / "reports" / "figures"
CHATGPT_RELEASE = "2022-11-30"

# Categorical slots in fixed order; a site keeps its color in every figure.
SITE_STYLE = {
    "stackoverflow": ("Stack Overflow", "#257de0"),
    "ru_stackoverflow": ("Russian Stack Overflow", "#f47230"),
    "math": ("Mathematics", "#00b894"),
    "mathoverflow": ("MathOverflow", "#f2a600"),
}
TEXT, TEXT_2, GRID = "#191919", "#666666", "#e6e6e6"


def raw_retention(newcomer_def: str = "first_question", outcome: str = "any_post_365d"):
    con = duckdb.connect()
    con.execute(
        f"SET VARIABLE newcomers_glob = '{(config.PARQUET_DIR / '*' / 'newcomers.parquet').as_posix()}'"
    )
    con.execute(f"SET VARIABLE newcomer_def = '{newcomer_def}'")
    con.execute(f"SET VARIABLE outcome = '{outcome}'")
    sql = (config.ROOT / "sql" / "raw_retention_by_cohort.sql").read_text()
    return con.execute(sql).fetchdf()


def stage1(newcomer_def: str = "first_question", outcome: str = "any_post_365d") -> None:
    df = raw_retention(newcomer_def, outcome)
    FIG_DIR.mkdir(parents=True, exist_ok=True)
    stem = FIG_DIR / "stage1_raw_retention_by_cohort"
    df.to_csv(stem.with_suffix(".csv"), index=False)

    fig, ax = plt.subplots(figsize=(10, 5.2), dpi=150)
    for site, (label, color) in SITE_STYLE.items():
        d = df[df.site == site]
        if d.empty:
            continue
        ax.plot(d.cohort_month, d.retention_rate * 100, color=color, lw=2, label=label)
        last = d.iloc[-1]
        ax.annotate(
            f" {label}",
            (last.cohort_month, last.retention_rate * 100),
            color=TEXT,
            fontsize=9,
            va="center",
        )

    release = mdates.datestr2num(CHATGPT_RELEASE)
    ax.axvline(release, color=TEXT_2, lw=1, ls=(0, (4, 3)))
    ax.text(
        release,
        1.0,
        " ChatGPT released",
        transform=ax.get_xaxis_transform(),
        color=TEXT_2,
        fontsize=9,
        va="top",
    )

    ax.set_ylim(bottom=0)
    ax.set_ylabel(f"% of newcomers retained ({outcome})", color=TEXT_2)
    ax.yaxis.grid(True, color=GRID, lw=0.8)
    ax.set_axisbelow(True)
    ax.xaxis.set_major_locator(mdates.YearLocator())
    ax.xaxis.set_major_formatter(mdates.DateFormatter("%Y"))
    for side in ("top", "right", "left"):
        ax.spines[side].set_visible(False)
    ax.spines["bottom"].set_color(GRID)
    ax.tick_params(colors=TEXT_2, length=0)
    ax.legend(frameon=False, loc="lower left", fontsize=9)
    ax.set_title(
        f"Raw newcomer retention by arrival month ({newcomer_def.replace('_', ' ')})",
        loc="left",
        color=TEXT,
        fontsize=12,
    )
    fig.text(
        0.01,
        0.01,
        f"Outcome: {outcome}. Only cohorts whose follow-up window is complete. "
        "Raw rates, not effects.",
        color=TEXT_2,
        fontsize=8,
    )
    fig.subplots_adjust(right=0.82, bottom=0.12)
    fig.savefig(stem.with_suffix(".png"))
    print(f"wrote {stem.with_suffix('.png')} and .csv")


def headline(stem=None) -> None:
    """One picture of the project: published raw drops, the counterfactual-adjusted effect,
    and the part explained by who arrived. Reads reports/stage2 and reports/stage3."""
    import pandas as pd

    stem = stem or FIG_DIR / "headline"
    s2 = json.loads((config.ROOT / "reports" / "stage2" / "summary.json").read_text())
    dec = pd.read_csv(config.ROOT / "reports" / "stage3" / "decomposition.csv")
    d = dec[
        (dec.period == "post")
        & (dec.outcome == "any_post_365d")
        & (dec.reference == "post_to_pre")
        & (dec.trim == "p99.9")
    ].iloc[0]
    ref, prim = s2["reference_points_pp"], s2["primary"]
    lo, hi = s2["effect_range_pp"]
    grey, blue, orange = "#8c8c8c", "#257de0", "#f47230"

    def pp(v: float) -> str:
        return f"{v:+.1f}".replace("-", "\u2212")

    rows = [  # label, point, low, high, color, value text, kind
        (
            "Pospisil design (raw before/after)",
            ref["P"]["effect"],
            *ref["P"]["ci"],
            grey,
            pp(ref["P"]["effect"]),
            "raw",
        ),
        (
            "Research Square design (raw before/after)",
            ref["R"]["effect"],
            *ref["R"]["ci"],
            grey,
            pp(ref["R"]["effect"]),
            "raw",
        ),
        (
            "All 72 specifications vs counterfactuals",
            s2["median_effect_pp"],
            lo,
            hi,
            blue,
            f"median {pp(s2['median_effect_pp'])}",
            "range",
        ),
        (
            "Primary specification (95% CI)",
            prim["effect"],
            prim["ci_low"],
            prim["ci_high"],
            blue,
            f"{pp(prim['effect'])}  ({pp(100 * prim['effect_rel'])[:-2]}%)",
            "ci",
        ),
        (
            "Composition: explained by who arrived",
            100 * d.composition,
            100 * d.composition_lo,
            100 * d.composition_hi,
            orange,
            f"{pp(100 * d.composition)} of {pp(100 * d.raw)}",
            "ci",
        ),
    ]
    pd.DataFrame([r[:4] for r in rows], columns=["row", "effect_pp", "low_pp", "high_pp"]).to_csv(
        stem.with_suffix(".csv"), index=False
    )

    fig, ax = plt.subplots(figsize=(10, 4), dpi=150)
    y = list(range(len(rows)))[::-1]
    for yi, (label, pt, a, b, color, text, kind) in zip(y, rows):
        if kind == "range":
            ax.hlines(yi, a, b, color=color, lw=8, alpha=0.25, capstyle="round")
            ax.text(a, yi - 0.38, pp(a), ha="center", va="center", fontsize=8, color=TEXT_2)
            ax.text(b, yi - 0.38, pp(b), ha="center", va="center", fontsize=8, color=TEXT_2)
        else:
            ax.hlines(yi, a, b, color=color, lw=1.8)
        ax.scatter([pt], [yi], s=80, color=color, zorder=3, edgecolor="white", linewidth=2)
        right = kind != "raw"
        x = (b if kind == "range" else max(pt, b)) + 0.5 if right else min(pt, a) - 0.5
        ax.text(x, yi, text, ha="left" if right else "right", va="center", fontsize=9.5, color=TEXT)
    ax.axvline(0, color=TEXT_2, lw=0.8)
    ax.set_yticks(y, [r[0] for r in rows], fontsize=9.5)
    ax.set_xlim(-20, 4)
    ax.set_ylim(-0.7, len(rows) - 0.4)
    ax.set_xlabel("Change in newcomer retention (percentage points)", color=TEXT_2)
    ax.xaxis.grid(True, color=GRID, lw=0.8)
    ax.set_axisbelow(True)
    for side in ("top", "right", "left"):
        ax.spines[side].set_visible(False)
    ax.spines["bottom"].set_color(GRID)
    ax.tick_params(axis="x", colors=TEXT_2, length=0)
    ax.tick_params(axis="y", labelcolor=TEXT, length=0)
    fig.text(
        0.01,
        0.95,
        "Raw drop \u2248 15 points  \u00b7  real effect \u2248 10  \u00b7  "
        "due to who arrived \u2248 0",
        color=TEXT,
        fontsize=12.5,
        va="top",
    )
    fig.text(
        0.01,
        0.885,
        "Stack Overflow newcomer retention after ChatGPT: published designs, "
        "counterfactual-adjusted estimates and the composition share, all on the same data",
        color=TEXT_2,
        fontsize=8.5,
        va="top",
    )
    fig.text(
        0.01,
        0.015,
        "First-question newcomers. Raw rows and primary: return within 365 days. The 72-spec range "
        "also includes 90-day outcomes. Composition: share of the raw Dec 2022\u2013May 2024 drop.",
        color=TEXT_2,
        fontsize=7.5,
    )
    fig.subplots_adjust(left=0.31, right=0.97, top=0.8, bottom=0.2)
    fig.savefig(stem.with_suffix(".png"))
    plt.close(fig)
    print(f"wrote {stem.with_suffix('.png')} and .csv")


if __name__ == "__main__":
    {"stage1": stage1, "headline": headline}[sys.argv[1] if len(sys.argv) > 1 else "stage1"]()
