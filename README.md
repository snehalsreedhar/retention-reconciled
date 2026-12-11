# Retention, Reconciled

Published work agrees that Stack Overflow's newcomer retention fell sharply after ChatGPT, but
every published figure is a raw before/after difference. This project asks how much of that
drop survives reasonable counterfactuals (the slide that began before ChatGPT, and the fall on
comparison sites), and how much of it is a different kind of newcomer arriving versus
newcomers behaving differently.

> Work in progress. Headline, memo and metric contract will go here at the end of stage 4.

## Repo layout

```
src/retention/   download, convert, watermark filter, data checks
sql/             all analysis SQL (DuckDB)
tests/           unit tests on a tiny fixture dump + checks on the real parquet
notebooks/       thin notebooks that call src/ and sql/
reports/figures/ figures used in this README
docs/            data log, pre-registered grid (stage 2), memo and metric contract (stage 4)
data/            not in git: raw .7z archives and converted parquet
```

## Reproduce

Needs Python 3.11+ and the 7-Zip command line (`7z`, or `7zz` from `brew install sevenzip`, on PATH, or set `SEVENZIP` to its full path).

```bash
pip install -e ".[dev]"
python -m retention.download      # archives + sha256 into data/raw/<dump>/
python -m retention.convert       # streams .7z -> data/parquet/<site>/
python -m retention.checks        # prints every data check
python -m retention.newcomers     # stage 1: data/parquet/<site>/newcomers.parquet (arrivals from 2018)
python -m retention.figures stage1
python -m retention.curve         # stage 2 (only after the grid-v1 tag): reports/stage2/
pytest -q                         # unit tests, then data checks
```

The dump release and site list live in `src/retention/config.py`. Exact files, checksums and
row counts are in [`docs/data_log.md`](docs/data_log.md).

## Data

Stack Exchange data dump (community release), `Posts` and `Users` only, for Stack Overflow
plus three candidate comparison sites (Russian Stack Overflow, Mathematics, MathOverflow).
Spanish, Portuguese and Japanese Stack Overflow are excluded on purpose: they had full ChatGPT
access, so they can't serve as controls.

Per site, the conversion produces:

| Table | Rows | Columns | Why |
| --- | --- | --- | --- |
| `posts_slim` | every question and answer, all years | Id, PostTypeId, ParentId, OwnerUserId, CreationDate | Who posted what, when: newcomer status and retention outcomes |
| `posts_text` | questions since 2020 | Id, OwnerUserId, CreationDate, Title, Tags, Body | Raw material for arrival features |
| `users` | every account | Id, CreationDate | The account-creation newcomer definition |

**Data caveats.** Deleted posts are missing from the dump, and newcomers' posts are deleted
more often than veterans', so newcomer metrics are computed on survivors. Fabricated
"watermark" rows inserted into some 2025 releases are removed and counted.

## Findings

### Stage 0: Data

The data come from the 2026-03-31 community release of the Stack Exchange data dump
(archive.org item `stackexchange_20260331`); all four archives match archive.org's MD5s.
Converting `Posts` and `Users` gives 60.2M Stack Overflow questions and answers (all years)
and 31.0M users, against 0.98M posts and 0.56M users for Russian Stack Overflow, 3.93M and
1.59M for Mathematics, and 0.37M and 0.50M for MathOverflow. No watermark rows turned up on
any site, and every site uses the older `<a><b>` tag format. The data checks needed almost no
tolerance: every answer points to a question in the dump, and only 3 of 64M owned posts
(1 on Stack Overflow, 2 on Mathematics) point to an owner missing from `Users`. What the dump
cannot show matters more: 1.7–4.5% of posts have no owner because the account was deleted, and
deleted posts are absent altogether, a share that keeps rising (Pospisil 2026 reports 33.5% of
2017 Stack Overflow questions deleted against 52.9% of 2026 questions). One deviation from the
plan: post ids, types, owners and dates are kept for every year, not just from 2020, because
deciding who is a newcomer needs each user's full history.

### Stage 1: The newcomer table

![Raw newcomer retention by arrival month](reports/figures/stage1_raw_retention_by_cohort.png)

`sql/newcomers.sql` builds one row per site x newcomer definition x user, for arrivals from
2020 onward: arrival date, first-question features fixed at the moment of posting, and
retention outcomes (any post / question / answer within 90 and 365 days). An outcome is NULL
unless its whole follow-up window lies inside the dump.

On Stack Overflow the table holds 1.47M first-question newcomers, 1.93M first-post newcomers
and 19.6M new accounts arriving since January 2020. Under the main definition (first question,
any post within a year), 43.8% of newcomers who arrived before ChatGPT's release came back,
against 30.9% of those arriving from December 2022 to March 2025. The monthly rate fell from
about 47% in early 2020 to about 23% in early 2025, but it was already sliding before ChatGPT
(to about 40% by late 2022). Stack Overflow moved with Russian Stack Overflow and Mathematics
until late 2022 and has sat below both since mid-2023; Russian Stack Overflow itself declined
steadily through 2020–22, which matters if it is used as a control. The newcomer pool also
shrank about eightfold, from 31.6k new askers in January 2020 to 3.8k in March 2025, so who
arrives has changed as much as whether they stay (stage 3). The definition matters too: by
account creation the rate falls from 13.7% to 3.7%, and on the comparison sites most new
accounts never post at all, which is why that definition is left out of the stage 2 grid.
These are raw rates, not effects.

