# ruff: noqa: DTZ001  (dump timestamps are naive UTC by design)
"""Unit tests for sql/newcomers.sql on a hand-built site where every answer is known."""

from datetime import datetime as dt
from pathlib import Path
from types import SimpleNamespace

import duckdb
import pandas as pd
import pyarrow as pa
import pyarrow.parquet as pq
import pytest

from retention.convert import SLIM_SCHEMA, TEXT_SCHEMA, USERS_SCHEMA
from retention.newcomers import build_site, connect

DUMP_END = "2023-01-01"  # data runs to 2022-12-31

# Id, PostTypeId, ParentId, OwnerUserId, CreationDate
POSTS = [
    (1, 1, None, 1, dt(2015, 1, 1)),  # user 1: veteran (first question 2015)
    (11, 1, None, 1, dt(2021, 4, 1)),  #   ...asks again in 2021: still not a newcomer
    (20, 1, None, 2, dt(2021, 1, 10)),  # user 2: first question
    (21, 2, 20, 2, dt(2021, 3, 1)),  #   ...answers 50 days later
    (30, 1, None, 3, dt(2021, 2, 1)),  # user 3: first question
    (31, 1, None, 3, dt(2021, 12, 1)),  #   ...asks again ~10 months later
    (40, 1, None, 4, dt(2022, 6, 1)),  # user 4: first question, year not complete
    (50, 2, 1, 5, dt(2020, 5, 1)),  # user 5: answers first...
    (51, 1, None, 5, dt(2020, 6, 1)),  #   ...then asks a month later
    (70, 1, None, 7, dt(2021, 7, 1, 10)),  # user 7: two questions, same timestamp
    (71, 1, None, 7, dt(2021, 7, 1, 10)),
    (80, 1, None, None, dt(2021, 8, 1)),  # deleted account: ignored
]
TEXT_IDS = {11, 20, 30, 31, 40, 51, 70, 71}
USERS = [
    (1, dt(2014, 6, 1)),
    (2, dt(2021, 1, 10)),
    (3, dt(2021, 2, 1)),
    (4, dt(2022, 5, 1)),
    (5, dt(2020, 4, 1)),
    (6, dt(2021, 5, 5)),  # user 6: account only, never posts
    (7, dt(2021, 7, 1)),
]


def write(path: Path, schema: pa.Schema, rows: list[tuple]) -> None:
    cols = list(zip(*rows)) if rows else [[] for _ in schema]
    pq.write_table(
        pa.Table.from_arrays([pa.array(c, f.type) for c, f in zip(cols, schema)], schema=schema),
        path,
    )


@pytest.fixture(scope="module")
def table(tmp_path_factory) -> dict:
    site = tmp_path_factory.mktemp("site")
    write(site / "posts_slim.parquet", SLIM_SCHEMA, POSTS)
    text = [
        (
            i,
            o,
            d,
            "a title",
            ["python", "pandas"] if i == 20 else ["r"],
            "<p>see</p><pre><code>x</code></pre>" if i == 20 else "<p>hi</p>",
        )
        for i, _, _, o, d in POSTS
        if i in TEXT_IDS
    ]
    write(site / "posts_text.parquet", TEXT_SCHEMA, text)
    write(site / "users.parquet", USERS_SCHEMA, USERS)
    build_site(site, connect(), arrivals_from="2020-01-01", dump_end=DUMP_END)
    rel = duckdb.sql(f"SELECT * FROM '{site / 'newcomers.parquet'}'")
    rows = [SimpleNamespace(**dict(zip(rel.columns, t))) for t in rel.fetchall()]
    return {(r.newcomer_def, r.user_id): r for r in rows}, rows


def test_veterans_and_deleted_accounts_are_not_newcomers(table):
    rows, all_rows = table
    assert not any(uid == 1 for d, uid in rows if d != "account_created")
    assert all(r.user_id is not None for r in all_rows)


def test_who_is_a_newcomer_under_each_definition(table):
    rows, _ = table
    users = lambda d: sorted(u for dd, u in rows if dd == d)
    assert users("first_question") == [2, 3, 4, 5, 7]
    assert users("first_post") == [2, 3, 4, 5, 7]
    assert users("account_created") == [2, 3, 4, 5, 6, 7]  # user 1's account predates 2020


def test_answer_within_90_days(table):
    r = table[0][("first_question", 2)]
    assert (r.any_post_90d, r.answer_90d, r.question_90d) == (True, True, False)
    assert (r.any_post_365d, r.answer_365d, r.n_posts_365d) == (True, True, 1)


def test_return_after_90_days_counts_only_for_the_year(table):
    r = table[0][("first_question", 3)]
    assert (r.any_post_90d, r.any_post_365d, r.question_365d) == (False, True, True)


def test_incomplete_window_is_null_not_false(table):
    r = table[0][("first_question", 4)]
    assert r.complete_90d and not r.complete_365d
    assert r.any_post_90d is False
    assert r.any_post_365d is None


def test_definitions_change_the_arrival(table):
    rows, _ = table
    fq, fp = rows[("first_question", 5)], rows[("first_post", 5)]
    assert fq.arrived_at == dt(2020, 6, 1) and fq.first_post_was_answer
    assert fp.arrived_at == dt(2020, 5, 1) and fp.question_90d  # asked within 90 days of answering


def test_arrival_post_excluded_and_ties_broken_by_id(table):
    r = table[0][("first_question", 7)]
    assert r.arrival_post_id == 70
    assert r.any_post_90d and r.n_posts_365d == 1  # post 71 counts, post 70 doesn't


def test_account_only_user_never_active(table):
    r = table[0][("account_created", 6)]
    assert r.any_post_365d is False
    assert r.first_q_id is None


def test_arrival_features_come_from_first_question(table):
    r = table[0][("first_question", 2)]
    assert (r.n_tags, r.first_tag, r.has_code, r.has_code_block) == (2, "python", True, True)


def test_no_outcome_without_full_window(table):
    _, all_rows = table
    for r in all_rows:
        if not r.complete_365d:
            assert (r.any_post_365d, r.question_365d, r.answer_365d) == (None, None, None)
        if not r.complete_90d:
            assert (r.any_post_90d, r.question_90d, r.answer_90d) == (None, None, None)
    keys = [(r.newcomer_def, r.user_id) for r in all_rows]
    assert len(keys) == len(set(keys))


def test_cohort_panel_counts_and_question_first_definition(table, tmp_path_factory):
    """sql/cohort_panel.sql on the fixture: counts per month, and user 5 (answered before
    asking) is not a question-first newcomer."""
    from retention import config

    _, all_rows = table
    site_dir = next(
        p
        for p in tmp_path_factory.getbasetemp().glob("site*")
        if (p / "newcomers.parquet").exists()
    )
    con = duckdb.connect()
    con.execute(f"SET VARIABLE newcomers_glob = '{(site_dir / 'newcomers.parquet').as_posix()}'")
    panel = con.execute((config.ROOT / "sql" / "cohort_panel.sql").read_text()).fetchdf()

    fp = panel[(panel.newcomer_def == "first_post") & (panel.outcome == "any_post_365d")]
    qf = panel[
        (panel.newcomer_def == "first_post_question_first") & (panel.outcome == "any_post_365d")
    ]
    assert fp.newcomers.sum() == sum(1 for r in all_rows if r.newcomer_def == "first_post")
    assert qf.newcomers.sum() == sum(
        1 for r in all_rows if r.newcomer_def == "first_post" and not r.first_post_was_answer
    )
    assert (panel.n_complete <= panel.newcomers).all()
    assert (panel.retained <= panel.n_complete).all()
    # user 4 arrived 2022-06 and has no complete year: counted as a newcomer, not complete
    jun = panel[
        (panel.newcomer_def == "first_question")
        & (panel.outcome == "any_post_365d")
        & (pd.to_datetime(panel.cohort_month) == "2022-06-01")
    ]
    assert jun.newcomers.sum() == 1 and jun.n_complete.sum() == 0
