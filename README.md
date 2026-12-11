# Retention, Reconciled

Published studies disagree about what ChatGPT did to Stack Overflow's newcomers. This project
asks which analysis choices drive the disagreement, and how much of the drop is a different
kind of newcomer arriving versus newcomers behaving differently.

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
python -m retention.newcomers     # stage 1: data/parquet/<site>/newcomers.parquet
python -m retention.figures stage1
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

_One paragraph, written the day the stage finishes: dump release used, rows per site,
watermark rows removed, any check that needed a tolerance and why, and anything surprising._

### Stage 1: The newcomer table

![Raw newcomer retention by arrival month](reports/figures/stage1_raw_retention_by_cohort.png)

`sql/newcomers.sql` builds one row per site x newcomer definition x user, for arrivals from
2020 onward: arrival date, first-question features fixed at the moment of posting, and
retention outcomes (any post / question / answer within 90 and 365 days). An outcome is NULL
unless its whole follow-up window lies inside the dump.

_One paragraph, written the day the stage finishes._

