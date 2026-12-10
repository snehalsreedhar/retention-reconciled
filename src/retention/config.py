"""Single source of truth for which dump, which sites, and which date windows.

Change DUMP_ID here (and only here) when you switch dump releases.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
RAW_DIR = ROOT / "data" / "raw"
PARQUET_DIR = ROOT / "data" / "parquet"

# Community release of the dump (archive.org item name). Pick the latest release listed at
# https://meta.stackexchange.com/questions/224873 and record it in docs/data_log.md.
DUMP_ID = "stackexchange_20260331"
DUMP_DATE = "2026-03-31"  # last day of content in that dump
ARCHIVE_BASE_URL = f"https://archive.org/download/{DUMP_ID}"

# Full text (Title, Tags, Body) is kept only for questions posted on or after this date.
# Slim post rows (ids, types, owners, dates) are kept for ALL years, because deciding whether
# someone is a newcomer in 2021 requires knowing they never posted in 2015.
TEXT_SINCE = "2020-01-01"

# Earliest plausible CreationDate on any site (Stack Overflow's public launch).
NETWORK_EPOCH = "2008-07-31"


@dataclass(frozen=True)
class Site:
    key: str  # short name used for folders and in SQL
    host: str  # site host as it appears in dump file names
    split_archives: bool  # Stack Overflow ships one .7z per table; other sites ship one .7z

    def archive_for(self, table: str) -> str:
        """Archive file holding `table` ("Posts" or "Users")."""
        return f"{self.host}-{table}.7z" if self.split_archives else f"{self.host}.7z"

    def archives(self) -> list[str]:
        return sorted({self.archive_for(t) for t in ("Posts", "Users")})


# Treated site plus candidate comparison sites for the stage 2 grid.
# Spanish, Portuguese and Japanese Stack Overflow are deliberately absent: they had full
# ChatGPT access, so they can never be controls. Adding a site later is one line here.
SITES: dict[str, Site] = {
    s.key: s
    for s in [
        Site("stackoverflow", "stackoverflow.com", split_archives=True),
        Site("ru_stackoverflow", "ru.stackoverflow.com", split_archives=False),
        Site("math", "math.stackexchange.com", split_archives=False),
        Site("mathoverflow", "mathoverflow.net", split_archives=False),
    ]
}
