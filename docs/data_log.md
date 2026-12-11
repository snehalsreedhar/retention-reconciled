# Data log

Everything needed to rebuild the exact data this project used. Fill in as you go.

## Dump release

| Field | Value |
| --- | --- |
| Release | `stackexchange_20260331` (community release; must match `config.DUMP_ID`) |
| Content up to | 2026-03-31 |
| Source | archive.org item `stackexchange_20260331` (math: direct download; other sites: torrent of the same item) |
| Downloaded on | 2026-12-11 |
| Watermark status of this release | Not listed as affected by the community list (only 2025-06-30 documented); converter found 0 watermark rows in math |

## Checksums

Paste from `data/raw/<DUMP_ID>/checksums.json`, and note whether each matches the
community hash list.

| File | md5 | sha256 | Bytes | Matches archive.org md5? |
| --- | --- | --- | --- | --- |
| math.stackexchange.com.7z | 5f6705da8dd005633a164a212fde772a | 9beb24b5cfc4a12d2e433894dfac8157f618d72fdaf475bdbd38982365d02b4a | 3,943,157,482 | Yes |
| stackoverflow.com.7z | | | | |
| ru.stackoverflow.com.7z | | | | |
| mathoverflow.net.7z | | | | |

## Conversion results

From each site's `data/parquet/<site>/_conversion_log.json`.

| Site | posts_slim rows | posts_text rows (questions since 2020) | users rows | Watermark rows removed | Null-owner posts | Tag format |
| --- | --- | --- | --- | --- | --- | --- |
| stackoverflow | | | | | | |
| ru_stackoverflow | | | | | | |
| math | 3,927,901 | 543,327 | 1,585,886 | 0 | 175,891 (4.5%) | angle `<a><b>` |
| mathoverflow | | | | | | |

## Known limitations of the data

- **Deleted posts are absent.** The dump contains only posts that survived to the snapshot.
  Newcomers' questions are deleted more often than veterans' (closed, low-score and
  roomba-deleted questions skew new), so newcomer counts and retention are measured on a
  survivor sample. Also: a veteran whose early posts were all deleted looks like a newcomer.
- **Deleted accounts** appear as posts with a NULL owner (4.5% of math posts). They can't be
  linked to a user and drop out of the newcomer table. Newcomers delete accounts more often
  than veterans, so this is a second survivorship bias alongside deleted posts.
- **Watermarks.** Fabricated rows were inserted into some 2025 releases; see
  `src/retention/watermarks.py` for what is filtered and why.

## Deviations from the Notion plan

- Plan said "Posts and Users, 2020 onward". Kept slim post rows (ids, type, owner, date) for
  **all years** and full text only from 2020, because classifying someone as a newcomer in
  2021 requires knowing they never posted before 2020.
