# Data log

Everything needed to rebuild the exact data this project used. Fill in as you go.

## Dump release

| Field | Value |
| --- | --- |
| Release | `stackexchange_20260331` (community release; must match `config.DUMP_ID`) |
| Content up to | 2026-03-31 |
| Source | archive.org item `stackexchange_20260331` (math: direct download; other three sites: the item's torrent). All md5s match archive.org |
| Downloaded on | 2026-12-11 |
| Watermark status of this release | Not listed as affected by the community list (only 2025-06-30 documented); converter found 0 watermark rows on all four sites |

## Checksums

Paste from `data/raw/<DUMP_ID>/checksums.json`, and note whether each matches the
community hash list.

| File | md5 | sha256 | Bytes | Matches archive.org md5? |
| --- | --- | --- | --- | --- |
| math.stackexchange.com.7z | 5f6705da8dd005633a164a212fde772a | 9beb24b5cfc4a12d2e433894dfac8157f618d72fdaf475bdbd38982365d02b4a | 3,943,157,482 | Yes |
| stackoverflow.com.7z | a6bf3d30f31e67702c2b7b3e4af549f8 | 24039105cd621f8a6c6d6f14ca453df88a5928119a7767b9cd62253c9002692a | 68,937,227,091 | Yes |
| ru.stackoverflow.com.7z | 11ed0b4b4f1a25b47811a9abdcc1cc54 | 11b2672105f067c54e14bd01bfcaa1f4051bbe1358c696e7ca22ba7107ad0524 | 1,111,018,136 | Yes |
| mathoverflow.net.7z | 9ffb7139d964711c0fe1da71eb0a705e | dafec372bc8252ac5abb3fb7842abfdd561c30550fea932d99f1c229aaf7c3c9 | 562,099,162 | Yes |

## Conversion results

From each site's `data/parquet/<site>/_conversion_log.json`.

| Site | posts_slim rows | posts_text rows (questions since 2020) | users rows | Watermark rows removed | Null-owner posts | Tag format |
| --- | --- | --- | --- | --- | --- | --- |
| stackoverflow | 60,234,589 | 6,042,033 | 31,031,671 | 0 | 1,038,229 (1.7%) | angle `<a><b>` |
| ru_stackoverflow | 982,419 | 186,363 | 563,948 | 0 | 29,947 (3.0%) | angle `<a><b>` |
| math | 3,927,901 | 543,327 | 1,585,886 | 0 | 175,891 (4.5%) | angle `<a><b>` |
| mathoverflow | 365,878 | 58,539 | 504,793 | 0 | 8,444 (2.3%) | angle `<a><b>` |

## Known limitations of the data

- **Deleted posts are absent.** The dump contains only posts that survived to the snapshot.
  Newcomers' questions are deleted more often than veterans' (closed, low-score and
  roomba-deleted questions skew new), so newcomer counts and retention are measured on a
  survivor sample. Also: a veteran whose early posts were all deleted looks like a newcomer.
- **Deleted accounts** appear as posts with a NULL owner (1.7% on Stack Overflow, 4.5% on math). They can't be
  linked to a user and drop out of the newcomer table. Newcomers delete accounts more often
  than veterans, so this is a second survivorship bias alongside deleted posts.
- **Watermarks.** Fabricated rows were inserted into some 2025 releases; see
  `src/retention/watermarks.py` for what is filtered and why.

## Deviations from the Notion plan

- Plan said "Posts and Users, 2020 onward". Kept slim post rows (ids, type, owner, date) for
  **all years** and full text only from 2020, because classifying someone as a newcomer in
  2021 requires knowing they never posted before 2020.
