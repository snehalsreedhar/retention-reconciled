"""Unit tests on a tiny hand-made dump. These run without the real data."""

import json
from collections import Counter
from pathlib import Path

import duckdb
import pytest

from retention.checks import run_checks
from retention.convert import convert_posts, convert_users, parse_tags
from retention.watermarks import post_watermark_reason

FIX = Path(__file__).parent / "fixtures"


@pytest.fixture(scope="module")
def site_dir(tmp_path_factory) -> Path:
    out = tmp_path_factory.mktemp("site")
    with (FIX / "Posts.xml").open("rb") as f:
        posts_log = convert_posts(f, out, text_since="2020-01-01")
    with (FIX / "Users.xml").open("rb") as f:
        users_log = convert_users(f, out)
    out.joinpath("_conversion_log.json").write_text(
        json.dumps({"dump_date": "2025-12-31", "posts": posts_log, "users": users_log})
    )
    return out


def q(site_dir: Path, sql: str):
    return duckdb.sql(sql.replace("{d}", site_dir.as_posix())).fetchall()


def test_parse_tags_both_formats():
    seen = Counter()
    assert parse_tags("<python><pandas>", seen) == ["python", "pandas"]
    assert parse_tags("|sql|duckdb|", seen) == ["sql", "duckdb"]
    assert parse_tags(None, seen) == []
    assert seen == {"angle": 1, "pipe": 1}


def test_watermark_rules():
    assert post_watermark_reason(1_000_000_001) == "v1_known_id"
    assert post_watermark_reason(1_000_000_010) == "v1_known_id"
    assert post_watermark_reason(1_234_567_890) == "suspect_id_ge_1e9"
    assert post_watermark_reason(79_000_000) is None


def test_watermarks_removed_and_logged(site_dir):
    log = json.loads((site_dir / "_conversion_log.json").read_text())
    assert log["posts"]["watermark_rows_removed"] == {"v1_known_id": 2}
    assert log["posts"]["skipped_post_types"] == {"5": 1}
    ids = {r[0] for r in q(site_dir, "SELECT Id FROM '{d}/posts_slim.parquet'")}
    assert ids == {1, 2, 3, 4, 5}


def test_slim_keeps_all_years_text_keeps_recent_questions(site_dir):
    text = q(site_dir, "SELECT Id, Tags FROM '{d}/posts_text.parquet' ORDER BY Id")
    assert text == [(3, ["sql", "duckdb"]), (5, ["r"])]  # 2015 question excluded from text


def test_null_owner_and_timestamps(site_dir):
    rows = q(
        site_dir, "SELECT Id, OwnerUserId, CreationDate FROM '{d}/posts_slim.parquet' ORDER BY Id"
    )
    assert rows[4][1] is None  # deleted user -> NULL owner, not dropped
    assert str(rows[2][2]) == "2021-06-15 08:30:00"  # timestamp without fractional seconds


def test_sql_checks_pass_on_fixture(site_dir):
    results = run_checks(site_dir)
    assert set(results) == {
        "answer_parent_is_question",
        "questions_have_no_parent",
        "post_dates_in_window",
        "user_dates_in_window",
        "post_ids_unique",
        "user_ids_unique",
        "text_matches_slim_questions",
        "no_watermark_ids",
        "post_owner_in_users",
    }
    failing = {k: v for k, v in results.items() if v[0] != 0}
    assert not failing, failing


def test_sql_checks_catch_a_bad_date(site_dir):
    # Pretend the dump ended in 2020: the 2021-2022 posts and the 2021/2023 users fall outside.
    results = run_checks(site_dir, dump_date="2020-12-31")
    assert results["post_dates_in_window"][0] == 3
    assert results["user_dates_in_window"][0] == 2
