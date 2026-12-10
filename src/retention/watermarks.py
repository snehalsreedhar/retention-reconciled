"""Filter fabricated rows ("watermarks") that Stack Exchange inserted into some dumps.

Known pattern (community list:
https://github.com/LunarWatcher/se-data-dump-transformer/blob/master/docs/meta/Known%20watermarks.md):

* v1, seen in the 2025-06-30 dumps: two fake rows per site in Posts.xml, a question with
  Id 1000000001 and an answer with Id 1000000010, both owned by user -1 and dated 2025-06-01.

The list is community-maintained and later dumps are not confirmed clean, so on top of the
exact v1 ids we flag any id at or above 1e9 as suspect. No real site is anywhere near a
billion posts or users, so this guard costs nothing and catches a re-run of the same trick
with different ids. Every removal is counted by reason and written to the conversion log.
"""

from __future__ import annotations

KNOWN_FAKE_POST_IDS = frozenset({1_000_000_001, 1_000_000_010})
SUSPECT_ID_FLOOR = 1_000_000_000


def post_watermark_reason(post_id: int) -> str | None:
    """Return why a post row is fake, or None if it looks genuine."""
    if post_id in KNOWN_FAKE_POST_IDS:
        return "v1_known_id"
    if post_id >= SUSPECT_ID_FLOOR:
        return "suspect_id_ge_1e9"
    return None


def user_watermark_reason(user_id: int) -> str | None:
    """No user-table watermarks are documented; keep the same guard for safety."""
    if user_id >= SUSPECT_ID_FLOOR:
        return "suspect_id_ge_1e9"
    return None
