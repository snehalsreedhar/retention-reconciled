"""Figures for the README.

    python -m retention.figures stage1

Each figure is saved as a PNG in reports/figures/ next to a CSV of the numbers behind it.
"""

from __future__ import annotations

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


if __name__ == "__main__":
    {"stage1": stage1}[sys.argv[1] if len(sys.argv) > 1 else "stage1"]()
