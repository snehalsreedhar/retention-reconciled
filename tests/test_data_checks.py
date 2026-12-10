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
