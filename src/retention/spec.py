"""Stage 2: one specification in, one effect out.

Everything here follows docs/grid.md. If this file and the grid disagree, the grid wins and
the difference is logged under its Deviations.

The input is the cohort panel (sql/cohort_panel.sql): one row per site x newcomer definition x
arrival month x outcome, with counts. A specification picks a definition, an outcome, a
counterfactual and a cohort window; it becomes one monthly series and one small regression.

Estimators (y is Stack Overflow's monthly retention rate, or its gap to the comparison pool):
    did         y = a + d*post                                   level change in the gap
    own_trend   y = a + b*t + d*post + g*post*(t - mean post t)  Stack Overflow vs its own trend
    did_trend   same as own_trend, on the gap
In the trend models the post-period has its own line, so a and b are fitted on pre-period
months only and d is the average post-period gap to the extrapolated pre-trend.
Standard errors: Newey-West (Bartlett kernel, HAC_LAGS lags) with an n/(n-k) correction.
"""

from __future__ import annotations

import math
from itertools import product

import numpy as np
import pandas as pd

# --- fixed rules (docs/grid.md section 2) ---------------------------------------------------

CHATGPT_RELEASE = pd.Timestamp("2022-11-30")
POST_START = pd.Timestamp("2022-12-01")
COVID_MONTHS = pd.period_range("2020-03", "2020-06", freq="M")
TREATED = "stackoverflow"
POOL = ("math", "mathoverflow")
RU = "ru_stackoverflow"
HAC_LAGS = 6
WINDOW_DAYS = {
    "any_post_90d": 90,
    "question_90d": 90,
    "answer_90d": 90,
    "any_post_365d": 365,
    "question_365d": 365,
    "answer_365d": 365,
}

# --- the grid (docs/grid.md section 3) ------------------------------------------------------

SPEC_GRID: dict[str, list[str]] = {
    "newcomer_def": ["first_question", "first_post"],
    "outcome": ["any_post_90d", "any_post_365d", "question_365d"],
    "counterfactual": ["own_trend", "did", "did_trend"],
    "pre_start": ["2018-01", "2020-07"],
    "post_end": ["2024-05", "last_complete"],
}
PRIMARY = {
    "newcomer_def": "first_question",
    "outcome": "any_post_365d",
    "counterfactual": "did",
    "pre_start": "2018-01",
    "post_end": "2024-05",
}


def grid() -> list[dict[str, str]]:
    """Every specification, in a fixed order."""
    return [dict(zip(SPEC_GRID, values)) for values in product(*SPEC_GRID.values())]


# --- panel -> monthly series ----------------------------------------------------------------


def prepare_panel(panel: pd.DataFrame) -> pd.DataFrame:
    """Typed copy of the cohort panel with a monthly period column."""
    p = panel.copy()
    p["month"] = pd.to_datetime(p["cohort_month"]).dt.to_period("M")
    for c in ("newcomers", "n_complete", "retained"):
        p[c] = p[c].astype("int64")
    return p


def clean_pre_end(outcome: str) -> pd.Period:
    """Last arrival month whose whole follow-up window ends by the ChatGPT release."""
    days = WINDOW_DAYS[outcome]
    m = POST_START.to_period("M")
    while (m.to_timestamp(how="end").normalize() + pd.Timedelta(days=days)) > CHATGPT_RELEASE:
        m -= 1
    return m


def site_rate(
    panel: pd.DataFrame, sites: tuple[str, ...] | str, newcomer_def: str, outcome: str
) -> pd.DataFrame:
    """Pooled monthly retention rate over `sites`, only for months complete on every site.

    Returns columns rate, n (newcomers with a complete window), indexed by month.
    """
    sites = (sites,) if isinstance(sites, str) else tuple(sites)
    d = panel[
        panel.site.isin(sites) & (panel.newcomer_def == newcomer_def) & (panel.outcome == outcome)
    ]
    full = d[d.n_complete == d.newcomers]
    g = full.groupby("month").agg(n=("n_complete", "sum"), retained=("retained", "sum"))
    present = full.groupby("month").site.nunique()
    g = g[(present.reindex(g.index) == len(sites)) & (g.n > 0)]
    return pd.DataFrame({"rate": g.retained / g.n, "n": g.n}).sort_index()


def spec_frame(panel: pd.DataFrame, spec: dict) -> pd.DataFrame:
    """The monthly series one specification is estimated on.

    Columns: y, so_rate, post (0/1), t (months since December 2022). Index: month.
    """
    so = site_rate(panel, TREATED, spec["newcomer_def"], spec["outcome"])
    if spec["counterfactual"] == "own_trend":
        df = pd.DataFrame({"y": so.rate, "so_rate": so.rate})
    else:
        pool = site_rate(panel, POOL, spec["newcomer_def"], spec["outcome"])
        df = pd.DataFrame({"so_rate": so.rate, "pool_rate": pool.rate}).dropna()
        df["y"] = df.so_rate - df.pool_rate

    pre_start = pd.Period(spec["pre_start"], "M")
    pre_end = clean_pre_end(spec["outcome"])
    post_start = POST_START.to_period("M")
    last = df.index.max()
    post_end = last if spec["post_end"] == "last_complete" else pd.Period(spec["post_end"], "M")
    post_end = min(post_end, last)

    m = df.index
    pre = (m >= pre_start) & (m <= pre_end) & ~m.isin(COVID_MONTHS)
    post = (m >= post_start) & (m <= post_end)
    df = df[pre | post].copy()
    df["post"] = (df.index >= post_start).astype(float)
    df["t"] = np.array([(p - post_start).n for p in df.index], dtype=float)
    return df


def design(df: pd.DataFrame, counterfactual: str) -> tuple[np.ndarray, list[str]]:
    """Design matrix; the effect is always the column named 'post'."""
    one = np.ones(len(df))
    post = df["post"].to_numpy()
    if counterfactual == "did":
        return np.column_stack([one, post]), ["const", "post"]
    t = df["t"].to_numpy()
    t_bar = t[post == 1].mean() if (post == 1).any() else 0.0
    return (
        np.column_stack([one, t, post, post * (t - t_bar)]),
        ["const", "trend", "post", "post_slope"],
    )


# --- estimation -----------------------------------------------------------------------------


def ols_hac(X: np.ndarray, y: np.ndarray, lags: int = HAC_LAGS) -> tuple[np.ndarray, np.ndarray]:
    """OLS coefficients and Newey-West covariance (Bartlett weights, n/(n-k) correction)."""
    n, k = X.shape
    beta, *_ = np.linalg.lstsq(X, y, rcond=None)
    u = X * (y - X @ beta)[:, None]  # scores
    S = u.T @ u
    for lag in range(1, min(lags, n - 1) + 1):
        w = 1 - lag / (lags + 1)
        G = u[lag:].T @ u[:-lag]
        S += w * (G + G.T)
    bread = np.linalg.pinv(X.T @ X)
    cov = bread @ S @ bread * (n / max(n - k, 1))
    return beta, cov


def _p_two_sided(z: float) -> float:
    return math.erfc(abs(z) / math.sqrt(2)) if np.isfinite(z) else float("nan")


def estimate(df: pd.DataFrame, counterfactual: str) -> dict:
    """Effect (in percentage points) and inference for one prepared frame."""
    n_pre, n_post = int((df.post == 0).sum()), int((df.post == 1).sum())
    X, names = design(df, counterfactual)
    if n_pre < 3 or n_post < 3 or len(df) <= X.shape[1] + 1:
        return {"effect": np.nan, "se": np.nan, "n_pre": n_pre, "n_post": n_post}
    beta, cov = ols_hac(X, df["y"].to_numpy())
    j = names.index("post")
    eff, se = beta[j], math.sqrt(max(cov[j, j], 0.0))
    z = eff / se if se > 0 else np.nan
    so_post = df.loc[df.post == 1, "so_rate"].mean()
    return {
        "effect": 100 * eff,
        "se": 100 * se,
        "ci_low": 100 * (eff - 1.96 * se),
        "ci_high": 100 * (eff + 1.96 * se),
        "z": z,
        "p": _p_two_sided(z),
        # relative to what Stack Overflow's rate would have been without the effect
        "effect_rel": eff / (so_post - eff) if so_post - eff > 0 else np.nan,
        "so_pre_rate": 100 * df.loc[df.post == 0, "so_rate"].mean(),
        "so_post_rate": 100 * so_post,
        "n_pre": n_pre,
        "n_post": n_post,
        "first_pre": str(df.index.min()),
        "last_post": str(df.index.max()),
    }


def run_spec(spec: dict, panel: pd.DataFrame) -> dict:
    """One specification in, effect and interval out (percentage points)."""
    return estimate(spec_frame(panel, spec), spec["counterfactual"])


# --- reference points (docs/grid.md section 5) ----------------------------------------------


def raw_before_after(
    panel: pd.DataFrame,
    newcomer_def: str,
    outcome: str,
    pre: tuple[str, str],
    post: tuple[str, str],
) -> dict:
    """Stack Overflow's pooled retention after minus before: no counterfactual."""
    s = site_rate(panel, TREATED, newcomer_def, outcome)
    out = {}
    for name, (a, b) in {"pre": pre, "post": post}.items():
        w = s[(s.index >= pd.Period(a, "M")) & (s.index <= pd.Period(b, "M"))]
        n = w.n.sum()
        out[name] = (
            float((w.rate * w.n).sum() / n),
            int(n),
            str(w.index.min()),
            str(w.index.max()),
        )
    (p0, n0, f0, _), (p1, n1, _, l1) = out["pre"], out["post"]
    eff = p1 - p0
    se = math.sqrt(p0 * (1 - p0) / n0 + p1 * (1 - p1) / n1)
    return {
        "effect": 100 * eff,
        "se": 100 * se,
        "ci_low": 100 * (eff - 1.96 * se),
        "ci_high": 100 * (eff + 1.96 * se),
        "effect_rel": eff / p0,
        "so_pre_rate": 100 * p0,
        "so_post_rate": 100 * p1,
        "n_pre": n0,
        "n_post": n1,
        "first_pre": f0,
        "last_post": l1,
    }


def ru_control(panel: pd.DataFrame) -> dict:
    """Reference point U: gap to Russian Stack Overflow, both periods after Russia's shock."""
    so = site_rate(panel, TREATED, "first_question", "any_post_90d")
    ru = site_rate(panel, RU, "first_question", "any_post_90d")
    df = pd.DataFrame({"so_rate": so.rate, "ru_rate": ru.rate}).dropna()
    df["y"] = df.so_rate - df.ru_rate
    m = df.index
    pre = (m >= pd.Period("2022-03", "M")) & (m <= pd.Period("2022-08", "M"))
    post = (m >= POST_START.to_period("M")) & (m <= pd.Period("2024-05", "M"))
    df = df[pre | post].copy()
    df["post"] = (df.index >= POST_START.to_period("M")).astype(float)
    df["t"] = 0.0
    return estimate(df, "did")


def reference_points(panel: pd.DataFrame) -> dict[str, dict]:
    last = str(site_rate(panel, TREATED, "first_post", "any_post_365d").index.max())
    return {
        "P": {
            "label": "Pospisil design: before/after, 2019-21 vs 2023+",
            **raw_before_after(
                panel,
                "first_post_question_first",
                "any_post_365d",
                ("2019-01", "2021-12"),
                ("2023-01", last),
            ),
        },
        "R": {
            "label": "Research Square design on Stack Overflow: 2018-22 vs 2023+",
            **raw_before_after(
                panel, "first_post", "any_post_365d", ("2018-01", "2022-12"), ("2023-01", last)
            ),
        },
        "U": {"label": "Russian Stack Overflow control, 90 days", **ru_control(panel)},
    }


# --- event study ----------------------------------------------------------------------------


def event_study(panel: pd.DataFrame, spec: dict) -> pd.DataFrame:
    """Quarterly coefficients relative to the last clean pre-period quarter.

    Includes the partly treated transition cohorts (marked), which the estimate excludes.
    For the trend counterfactuals, y is first detrended with a line fitted on clean
    pre-period months only.
    """
    so = site_rate(panel, TREATED, spec["newcomer_def"], spec["outcome"])
    if spec["counterfactual"] == "own_trend":
        df = pd.DataFrame({"y": so.rate})
    else:
        pool = site_rate(panel, POOL, spec["newcomer_def"], spec["outcome"])
        df = pd.DataFrame({"y": so.rate - pool.rate}).dropna()

    post_start = POST_START.to_period("M")
    pre_end = clean_pre_end(spec["outcome"])
    last = df.index.max()
    post_end = last if spec["post_end"] == "last_complete" else pd.Period(spec["post_end"], "M")
    m = df.index
    keep = (m >= pd.Period(spec["pre_start"], "M")) & (m <= min(post_end, last))
    df = df[keep & ~m.isin(COVID_MONTHS)].copy()
    df["t"] = np.array([(p - post_start).n for p in df.index], dtype=float)
    clean_pre = df.index <= pre_end

    if spec["counterfactual"] != "did":
        X = np.column_stack([np.ones(clean_pre.sum()), df.t[clean_pre]])
        b, *_ = np.linalg.lstsq(X, df.y[clean_pre].to_numpy(), rcond=None)
        df["y"] = df.y - (b[0] + b[1] * df.t)

    # Event quarters are 3-month bins counted from December 2022 (bin 0 = Dec 2022 to Feb 2023),
    # so no bin mixes clean pre-period, transition and post-period cohorts.
    df["k"] = np.floor(df.t / 3).astype(int)
    ref = math.floor((pre_end - post_start).n / 3)
    others = [k for k in sorted(df.k.unique()) if k != ref]
    X = np.column_stack([np.ones(len(df))] + [(df.k == k).to_numpy(float) for k in others])
    beta, cov = ols_hac(X, df.y.to_numpy())
    se = np.sqrt(np.clip(np.diag(cov), 0, None))
    rows = [{"k": ref, "coef": 0.0, "ci_low": 0.0, "ci_high": 0.0}]
    for i, k in enumerate(others, start=1):
        rows.append(
            {
                "k": k,
                "coef": 100 * beta[i],
                "ci_low": 100 * (beta[i] - 1.96 * se[i]),
                "ci_high": 100 * (beta[i] + 1.96 * se[i]),
            }
        )
    out = pd.DataFrame(rows).sort_values("k").reset_index(drop=True)
    out["bin_start"] = [str(post_start + 3 * k) for k in out.k]
    out["period"] = np.where(out.k <= ref, "pre", np.where(out.k < 0, "transition", "post"))
    out["counterfactual"] = spec["counterfactual"]
    return out
