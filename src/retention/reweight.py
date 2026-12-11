"""Stage 3: DiNardo-Fortin-Lemieux (1996) reweighting and the decomposition it gives.

Pure functions on arrays, so they can be tested on synthetic data where the answer is known.

Reweighting: stack target and reference rows, fit a logit for P(target | x), and give each
target row the weight

    w(x) = P(ref | x) / P(target | x) * n_target / n_ref

so the reweighted target rows have the reference rows' feature mix. With an intercept and
little penalty, a logit's first-order conditions make the reweighted means of every feature
in the model match the reference means; balance() checks how close they get.

Decomposition of the change in retention, pre (0) to post (1):

    Ybar1 - Ybar0 = [Ybar1 - Ybar1(x0)] + [Ybar1(x0) - Ybar0]
                     composition          unexplained

where Ybar1(x0) is post-period retention reweighted to the pre-period mix. The reverse
reference, Ybar0(x1), values the composition change at pre-period retention instead (the
index-number problem); both are reported.

Frequency weights (f_*) let the month-cluster bootstrap reuse the same rows: a month drawn
twice gets f = 2 instead of being copied.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
from sklearn.linear_model import LogisticRegression


@dataclass
class Weights:
    w: np.ndarray  # one per target row, capped at `cap`; weighted mean 1 over target rows
    p_target: np.ndarray  # P(target | x) for target rows
    p_ref: np.ndarray  # P(target | x) for reference rows
    cap: float  # weights above this were set to it (inf if no trimming)
    n_trimmed: int  # target rows whose weight was capped
    share_weight_trimmed: float  # share of total weight removed by the cap
    coef: np.ndarray  # logit coefficients on standardized features, for warm starts
    intercept: float


def _ones(f, n):
    return np.ones(n) if f is None else np.asarray(f, dtype=float)


def wmean(y: np.ndarray, f: np.ndarray | None = None) -> float:
    f = _ones(f, len(y))
    return float(np.sum(f * y) / np.sum(f))


def standardize(X: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Column means and sds (sd 1 for constant columns), to scale features for the logit."""
    mu = X.mean(axis=0)
    sd = X.std(axis=0)
    sd[sd == 0] = 1.0
    return mu, sd


def dfl_weights(
    X_target: np.ndarray,
    X_ref: np.ndarray,
    C: float = 1.0,
    trim_q: float | None = 0.999,
    f_target: np.ndarray | None = None,
    f_ref: np.ndarray | None = None,
    scale: tuple[np.ndarray, np.ndarray] | None = None,
    init: tuple[np.ndarray, float] | None = None,
    max_iter: int = 500,
) -> Weights:
    """Weights that give target rows the reference rows' feature mix.

    C: inverse L2 penalty on standardized features (sklearn convention).
    trim_q: cap weights at this quantile of target-row weights (None: no cap).
    scale: (mean, sd) to standardize with; computed from the stacked rows if None.
    init: (coef, intercept) to warm-start from, e.g. the full-sample fit in a bootstrap.
    """
    nt, nr = len(X_target), len(X_ref)
    ft, fr = _ones(f_target, nt), _ones(f_ref, nr)
    X = np.vstack([X_target, X_ref])
    mu, sd = scale if scale is not None else standardize(X)
    Z = (X - mu) / sd
    y = np.r_[np.ones(nt), np.zeros(nr)]
    sw = np.r_[ft, fr]
    keep = sw > 0
    model = LogisticRegression(C=C, max_iter=max_iter, warm_start=init is not None)
    if init is not None:
        model.coef_ = np.asarray(init[0], dtype=float).reshape(1, -1).copy()
        model.intercept_ = np.array([init[1]], dtype=float)
        model.classes_ = np.array([0.0, 1.0])
    model.fit(Z[keep], y[keep], sample_weight=sw[keep])
    p = model.predict_proba(Z)[:, 1]
    p = np.clip(p, 1e-12, 1 - 1e-12)
    pt, pr = p[:nt], p[nt:]
    w = (1 - pt) / pt * (ft.sum() / fr.sum())
    raw_total = np.sum(ft * w)
    cap, n_trim = np.inf, 0
    if trim_q is not None:
        cap = float(np.quantile(w[ft > 0], trim_q))
        n_trim = int(np.sum((w > cap) & (ft > 0)))
        w = np.minimum(w, cap)
    trimmed_share = 1 - np.sum(ft * w) / raw_total
    w = w / wmean(w, ft)
    return Weights(
        w,
        pt,
        pr,
        cap,
        n_trim,
        float(trimmed_share),
        model.coef_.ravel().copy(),
        float(model.intercept_[0]),
    )


def decompose(
    y_pre: np.ndarray,
    y_post: np.ndarray,
    w: np.ndarray,
    reweighted: str = "post",
    f_pre: np.ndarray | None = None,
    f_post: np.ndarray | None = None,
) -> dict[str, float]:
    """Split Ybar1 - Ybar0 into composition and unexplained parts (in rate units).

    reweighted="post": w is on post rows (post reweighted to the pre mix), the primary.
    reweighted="pre":  w is on pre rows (pre reweighted to the post mix), the reverse.
    """
    fp0, fp1 = _ones(f_pre, len(y_pre)), _ones(f_post, len(y_post))
    m0, m1 = wmean(y_pre, fp0), wmean(y_post, fp1)
    if reweighted == "post":
        cf = wmean(y_post, w * fp1)
        comp, unexpl = m1 - cf, cf - m0
    elif reweighted == "pre":
        cf = wmean(y_pre, w * fp0)
        comp, unexpl = cf - m0, m1 - cf
    else:
        raise ValueError(reweighted)
    raw = m1 - m0
    return {
        "pre": m0,
        "post": m1,
        "counterfactual": cf,
        "raw": raw,
        "composition": comp,
        "unexplained": unexpl,
        "share_composition": comp / raw if raw != 0 else np.nan,
    }


def balance(
    X_target: np.ndarray, w: np.ndarray, X_ref: np.ndarray, f_target=None, f_ref=None
) -> np.ndarray:
    """Standardized mean difference, target minus reference, per column, after weighting."""
    ft, fr = _ones(f_target, len(X_target)), _ones(f_ref, len(X_ref))
    mt = np.average(X_target, axis=0, weights=w * ft)
    mr = np.average(X_ref, axis=0, weights=fr)
    sd = np.sqrt((X_target.var(axis=0) + X_ref.var(axis=0)) / 2)
    sd[sd == 0] = np.nan
    return (mt - mr) / sd


def oaxaca(
    X_pre: np.ndarray,
    y_pre: np.ndarray,
    X_post: np.ndarray,
    y_post: np.ndarray,
    groups: list[str],
    coefficients: str = "pre",
) -> dict[str, float]:
    """Linear (Oaxaca-Blinder) composition effect by feature group: beta . (xbar1 - xbar0).

    A linear-probability cross-check on the reweighting, and the only way to say which
    features carry the composition effect. Coefficients from the pre-period (the analogue of
    reweighting pre to the post mix) or the post-period. Group totals don't depend on which
    level of a categorical is the baseline, so collinear one-hot blocks are fine (min-norm
    least squares).
    """
    Xc, yc = (X_pre, y_pre) if coefficients == "pre" else (X_post, y_post)
    A = np.column_stack([np.ones(len(Xc)), Xc])
    beta, *_ = np.linalg.lstsq(A, yc, rcond=None)
    dx = X_post.mean(axis=0) - X_pre.mean(axis=0)
    contrib = beta[1:] * dx
    out = {g: float(contrib[[gi == g for gi in groups]].sum()) for g in dict.fromkeys(groups)}
    out["total"] = float(contrib.sum())
    return out
