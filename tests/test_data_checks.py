"""Checks on the real converted parquet. Skipped until `python -m retention.convert` has run."""

import pytest

from retention import config
from retention.checks import run_checks

# Share of rows allowed to fail each check. Zero unless there's a documented reason.
TOLERANCE = {
    # The dump is a snapshot taken over time; a handful of answers can outlive their question.
    "answer_parent_is_question": 1e-4,
    "post_owner_in_users": 1e-4,
}

SITE_DIRS = (
    sorted(p for p in config.PARQUET_DIR.iterdir() if (p / "posts_slim.parquet").exists())
    if config.PARQUET_DIR.exists()
    else []
)


@pytest.mark.data
@pytest.mark.skipif(not SITE_DIRS, reason="no converted parquet yet")
@pytest.mark.parametrize("site_dir", SITE_DIRS, ids=lambda p: p.name)
def test_data_checks(site_dir):
    failures = []
    for name, (bad, total) in run_checks(site_dir).items():
        share = bad / total if total else 0.0
        if share > TOLERANCE.get(name, 0.0):
            failures.append(f"{name}: {bad:,} of {total:,} ({share:.4%})")
    assert not failures, "\n".join(failures)


NEWCOMER_DIRS = [p for p in SITE_DIRS if (p / "newcomers.parquet").exists()]


@pytest.mark.data
@pytest.mark.skipif(not NEWCOMER_DIRS, reason="newcomer table not built yet")
@pytest.mark.parametrize("site_dir", NEWCOMER_DIRS, ids=lambda p: p.name)
def test_newcomer_table(site_dir):
    """Completed windows only, one row per definition x user, arrivals inside the data."""
    import duckdb

    path = (site_dir / "newcomers.parquet").as_posix()
    bad = duckdb.sql(
        f"""
        SELECT
          COUNT(*) FILTER (WHERE NOT complete_365d AND any_post_365d IS NOT NULL)  AS partial_year,
          COUNT(*) FILTER (WHERE NOT complete_90d  AND any_post_90d  IS NOT NULL)  AS partial_90d,
          COUNT(*) FILTER (WHERE complete_365d AND any_post_365d IS NULL)          AS missing_outcome,
          COUNT(*) - COUNT(DISTINCT (newcomer_def, user_id))                       AS duplicates,
          COUNT(*) FILTER (WHERE arrived_at < TIMESTAMP '{config.ARRIVALS_FROM}')  AS too_early,
          COUNT(*) FILTER (WHERE newcomer_def = 'first_question'
                             AND first_q_id IS DISTINCT FROM arrival_post_id)      AS wrong_arrival_post,
          COUNT(*) FILTER (WHERE newcomer_def = 'first_question' AND n_tags IS NULL
                             AND arrived_at >= TIMESTAMP '{config.TEXT_SINCE}') AS missing_features
        FROM '{path}'
        """
    ).fetchall()[0]
    names = [
        "partial_year",
        "partial_90d",
        "missing_outcome",
        "duplicates",
        "too_early",
        "wrong_arrival_post",
        "missing_features",
    ]
    failures = {n: v for n, v in zip(names, bad) if v}
    assert not failures, failures
