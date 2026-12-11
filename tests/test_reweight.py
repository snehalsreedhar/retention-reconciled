"""DFL reweighting and the decomposition, on synthetic data where the answer is known."""

from __future__ import annotations

import numpy as np
import pytest

from retention import reweight


def make(n=60_000, shift=1.0, behaviour=-0.10, seed=0):
    """x ~ N(0,1) pre and N(shift,1) post; retention depends on x; post retention also drops
    by `behaviour` at every x."""
    rng = np.random.default_rng(seed)
    x0 = rng.normal(0, 1, n)
    x1 = rng.normal(shift, 1, n)
    g = rng.integers(0, 2, 2 * n)  # an irrelevant binary feature

    def p(x):
        return 1 / (1 + np.exp(-(-0.3 + 0.8 * x)))

    y0 = rng.random(n) < p(x0)
    y1 = rng.random(n) < np.clip(p(x1) + behaviour, 0, 1)
    X0 = np.column_stack([x0, g[:n]])
    X1 = np.column_stack([x1, g[n:]])
    # what post retention would have been at the pre mix with post behaviour (truth)
    cf_true = np.mean(np.clip(p(x0) + behaviour, 0, 1))
    return X0, y0.astype(float), X1, y1.astype(float), cf_true


def test_recovers_counterfactual():
    X0, y0, X1, y1, cf_true = make()
    W = reweight.dfl_weights(X1, X0, trim_q=None)
    d = reweight.decompose(y0, y1, W.w)
    assert d["counterfactual"] == pytest.approx(cf_true, abs=0.01)
    assert d["composition"] + d["unexplained"] == pytest.approx(d["raw"])


def test_no_behaviour_change_means_no_unexplained_part():
    X0, y0, X1, y1, _ = make(behaviour=0.0)
    d = reweight.decompose(y0, y1, reweight.dfl_weights(X1, X0, trim_q=None).w)
    assert abs(d["unexplained"]) < 0.01
    assert d["share_composition"] == pytest.approx(1.0, abs=0.1)


def test_no_mix_change_means_no_composition_part():
    X0, y0, X1, y1, _ = make(shift=0.0)
    d = reweight.decompose(y0, y1, reweight.dfl_weights(X1, X0, trim_q=None).w)
    assert abs(d["composition"]) < 0.01


def test_weights_balance_the_features():
    X0, _, X1, _, _ = make()
    W = reweight.dfl_weights(X1, X0, trim_q=None)
    assert np.abs(reweight.balance(X1, np.ones(len(X1)), X0)).max() > 0.5
    assert np.abs(reweight.balance(X1, W.w, X0)).max() < 0.02


def test_reverse_reference_also_recovers_composition():
    X0, y0, X1, y1, _ = make(behaviour=0.0)
    W = reweight.dfl_weights(X0, X1, trim_q=None)  # pre reweighted to the post mix
    d = reweight.decompose(y0, y1, W.w, reweighted="pre")
    assert abs(d["unexplained"]) < 0.01


def test_frequency_weights_equal_copying_rows():
    X0, y0, X1, y1, _ = make(n=5_000)
    f1 = np.r_[np.full(2_500, 2.0), np.zeros(2_500)]
    a = reweight.dfl_weights(X1, X0, f_target=f1, trim_q=None)
    d_a = reweight.decompose(y0, y1, a.w, f_post=f1)
    X1c, y1c = np.vstack([X1[:2_500]] * 2), np.r_[y1[:2_500], y1[:2_500]]
    b = reweight.dfl_weights(X1c, X0, trim_q=None)
    d_b = reweight.decompose(y0, y1c, b.w)
    assert d_a["counterfactual"] == pytest.approx(d_b["counterfactual"], abs=1e-4)


def test_trimming_caps_weights():
    X0, _, X1, _, _ = make(shift=2.0)
    W = reweight.dfl_weights(X1, X0, trim_q=0.99)
    assert W.n_trimmed > 0 and 0 < W.share_weight_trimmed < 1
    assert reweight.wmean(W.w) == pytest.approx(1.0)


def test_oaxaca_groups_sum_to_total():
    X0, y0, X1, y1, _ = make(behaviour=0.0)
    o = reweight.oaxaca(X0, y0, X1, y1, ["topic", "noise"])
    assert o["topic"] + o["noise"] == pytest.approx(o["total"])
    assert abs(o["noise"]) < 0.005
    assert o["topic"] == pytest.approx(y1.mean() - y0.mean(), abs=0.03)
