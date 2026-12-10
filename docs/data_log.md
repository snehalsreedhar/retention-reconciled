# Data log

Everything needed to rebuild the exact data this project used. Fill in as you go.

## Dump release

| Field | Value |
| --- | --- |
| Release | `stackexchange_YYYYMMDD` (community release; must match `config.DUMP_ID`) |
| Content up to | YYYY-MM-DD |
| Source | archive.org item / torrent (say which) |
| Downloaded on | |
| Watermark status of this release | check the community list on the day you download |

## Checksums

Paste from `data/raw/<DUMP_ID>/checksums.json`, and note whether each matches the
community hash list.

| File | sha256 | Bytes | Matches community list? |
| --- | --- | --- | --- |
| | | | |

## Conversion results

From each site's `data/parquet/<site>/_conversion_log.json`.

| Site | posts_slim rows | posts_text rows (questions since 2020) | users rows | Watermark rows removed | Null-owner posts | Tag format |
| --- | --- | --- | --- | --- | --- | --- |
| stackoverflow | | | | | | |
| ru_stackoverflow | | | | | | |
| math | | | | | | |
| mathoverflow | | | | | | |

## Known limitations of the data

- **Deleted posts are absent.** The dump contains only posts that survived to the snapshot.
  Newcomers' questions are deleted more often than veterans' (closed, low-score and
  roomba-deleted questions skew new), so newcomer counts and retention are measured on a
  survivor sample. Also: a veteran whose early posts were all deleted looks like a newcomer.
- **Deleted accounts** appear as posts with a NULL owner. They can't be linked to a user and
  drop out of the newcomer table.
- **Watermarks.** Fabricated rows were inserted into some 2025 releases; see
  `src/retention/watermarks.py` for what is filtered and why.

## Deviations from the Notion plan

- Plan said "Posts and Users, 2020 onward". Kept slim post rows (ids, type, owner, date) for
  **all years** and full text only from 2020, because classifying someone as a newcomer in
  2021 requires knowing they never posted before 2020.
