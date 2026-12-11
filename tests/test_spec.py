"""Stage 2 estimators on synthetic panels where the true effect is known."""

from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from retention import curve, spec

MONTHS = pd.period_range("2018-01", "2025-12", freq="M")
SITES = ("stackoverflow", "math", "mathoverflow", "ru_stackoverflow")
DEFS = ("first_question", "first_post", "first_post_question_first")
OUTCOMES = ("any_post_90d", "any_post_365d", "question_365d")
LAST_COMPLETE = {90: pd.Period("2025-12", "M"), 365: pd.Period("2025-03", "M")}


def make_panel(
    effect: float = -0.08,
    so_extra_slope: float = 0.0,
    noise: float = 0.0,
    seed: int = 0,
    n: int = 2000,
) -> pd.DataFrame:
    """Rates: 0.40 + common slope; Stack Overflow gets `effect` from December 2022 arrivals
    on, plus an extra pre-existing slope of its own if asked."""
    rng = np.random.default_rng(seed)
    t = np.array([(m - pd.Period("2022-12", "M")).n for m in MONTHS], dtype=float)
    post = (t >= 0).astype(float)
    rows = []
    for site in SITES:
        for d in DEFS:
            for o in OUTCOMES:
                rate = 0.40 - 0.001 * t
                if site == "stackoverflow":
                    rate = rate + so_extra_slope * t + effect * post
                rate = np.clip(rate + noise * rng.standard_normal(len(t)), 0.01, 0.99)
                complete = MONTHS <= LAST_COMPLETE[spec.WINDOW_DAYS[o]]
                for m, r, c in zip(MONTHS, rate, complete):
                    rows.append(
                        {
                            "site": site,
                            "newcomer_def": d,
                            "cohort_month": m.to_timestamp(),
                            "outcome": o,
                            "newcomers": n,
                            "n_complete": n if c else 0,
                            "retained": round(r * n) if c else 0,
                        }
                    )
    return spec.prepare_panel(pd.DataFrame(rows))


def test_grid_is_the_preregistered_size():
    g = spec.grid()
    assert len(g) == 72 == len({tuple(s.values()) for s in g})
    assert spec.PRIMARY in g


def test_clean_pre_period_boundary():
    assert spec.clean_pre_end("any_post_365d") == pd.Period("2021-11", "M")
    assert spec.clean_pre_end("any_post_90d") == pd.Period("2022-08", "M")


def test_frame_drops_covid_and_partly_treated_cohorts():
    df = spec.spec_frame(make_panel(), {**spec.PRIMARY, "post_end": "last_complete"})
    months = set(df.index)
    assert not months & set(spec.COVID_MONTHS)
    assert pd.Period("2021-11", "M") in months and pd.Period("2021-12", "M") not in months
    assert pd.Period("2022-11", "M") not in months and pd.Period("2022-12", "M") in months
    assert df.index.max() == pd.Period("2025-03", "M")
    assert df[df.post == 1].index.min() == pd.Period("2022-12", "M")


@pytest.mark.parametrize("cf", ["did", "did_trend", "own_trend"])
def test_recovers_known_effect(cf):
    r = spec.run_spec({**spec.PRIMARY, "counterfactual": cf}, make_panel(effect=-0.08))
    assert r["effect"] == pytest.approx(-8.0, abs=0.1)


def test_pre_existing_slide_biases_did_but_not_trend_models():
    panel = make_panel(effect=-0.05, so_extra_slope=-0.002)
    est = {
        cf: spec.run_spec({**spec.PRIMARY, "counterfactual": cf}, panel)["effect"]
        for cf in ("did", "did_trend", "own_trend")
    }
    assert est["did_trend"] == pytest.approx(-5.0, abs=0.1)
    assert est["own_trend"] == pytest.approx(-5.0, abs=0.1)
    assert est["did"] < -8  # level-only DiD reads the old slide as effect


def test_hac_matches_statsmodels():
    sm = pytest.importorskip("statsmodels.api")
    rng = np.random.default_rng(1)
    X = np.column_stack([np.ones(60), rng.normal(size=60), (np.arange(60) > 30).astype(float)])
    e = np.convolve(rng.normal(size=63), np.ones(4) / 2, mode="valid")[:60]
    y = X @ np.array([0.4, 0.1, -0.05]) + e
    beta, cov = spec.ols_hac(X, y, lags=6)
    ref = sm.OLS(y, X).fit(cov_type="HAC", cov_kwds={"maxlags": 6, "use_correction": True})
    assert np.allclose(beta, ref.params)
    assert np.allclose(cov, ref.cov_params(), rtol=1e-6)


def test_reference_point_is_a_raw_difference():
    r = spec.raw_before_after(
        make_panel(effect=-0.08),
        "first_post_question_first",
        "any_post_365d",
        ("2019-01", "2021-12"),
        ("2023-01", "2025-03"),
    )
    # 0.40 - 0.001 t, averaged over each window, plus the effect after
    t_pre = np.arange(-47, -11).mean()
    t_post = np.arange(1, 28).mean()
    expected = 100 * ((0.40 - 0.001 * t_post - 0.08) - (0.40 - 0.001 * t_pre))
    assert r["effect"] == pytest.approx(expected, abs=0.1)


def test_event_study_is_flat_before_and_at_the_effect_after():
    es = spec.event_study(make_panel(effect=-0.08), spec.PRIMARY)
    assert es.loc[es.period == "pre", "coef"].abs().max() < 0.1
    assert es.loc[es.period == "post", "coef"].mean() == pytest.approx(-8.0, abs=0.1)


def test_joint_test_rejects_a_real_effect_and_not_a_null_one():
    noisy = {"noise": 0.01, "n": 5000}
    real = make_panel(effect=-0.05, seed=3, **noisy)
    c = curve.run_curve(real)
    assert curve.joint_test(real, c, draws=80)["p_values_one_sided"]["median_effect"] < 0.05

    null = make_panel(effect=0.0, seed=4, **noisy)
    c0 = curve.run_curve(null)
    p0 = curve.joint_test(null, c0, draws=80)["p_values_one_sided"]
    assert p0["median_effect"] > 0.05


def test_choice_importance_shares_add_up():
    c = curve.run_curve(make_panel(effect=-0.05, so_extra_slope=-0.002, noise=0.005, seed=5))
    imp = curve.choice_importance(c)
    main = imp.drop_duplicates("choice").variance_share.sum()
    assert main + imp.attrs["interactions_share"] == pytest.approx(1.0)
    # the pre-existing slide makes the counterfactual the choice that matters most
    top = imp.drop_duplicates("choice").sort_values("variance_share").choice.iloc[-1]
    assert top == "counterfactual"


def test_cached_curve_is_identical_and_cache_follows_the_panel(tmp_path):
    panel = make_panel(effect=-0.05, noise=0.005, seed=6)
    fresh = curve.run_curve(panel)
    first = curve.run_curve(panel, cache=tmp_path)  # writes one JSON per specification
    again = curve.run_curve(panel, cache=tmp_path)  # reads them back
    assert len(list((tmp_path / "specs").glob("*.json"))) == len(spec.grid())
    pd.testing.assert_frame_equal(first, fresh)
    pd.testing.assert_frame_equal(again, fresh)

    raw = make_panel(seed=6).reset_index(drop=True)
    raw["month"] = raw["month"].astype(str)  # fingerprint() sees the raw CSV-like panel
    other = raw.assign(retained=raw.retained + 1)
    assert curve.fingerprint(raw) == curve.fingerprint(raw.copy())
    assert curve.fingerprint(raw) != curve.fingerprint(other)
