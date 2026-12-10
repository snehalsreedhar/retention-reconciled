"""Stream Posts.xml and Users.xml into parquet, one folder per site.

    python -m retention.convert                       # all sites in config.SITES
    python -m retention.convert --sites math          # one site (do this first: it's small)

Reads straight out of the .7z with `7z e -so`, so the ~100 GB uncompressed Stack Overflow
Posts.xml never touches disk. Needs the 7-Zip command line (`7z`) on PATH, or set the
SEVENZIP environment variable to its full path (on Windows, usually
C:\\Program Files\\7-Zip\\7z.exe). If you already extracted the XML, put it at
data/raw/<DUMP_ID>/<host>/Posts.xml and that file is used instead.

Output per site, in data/parquet/<site>/:

    posts_slim.parquet   every question and answer, all years:
                         Id, PostTypeId, ParentId, OwnerUserId, CreationDate
    posts_text.parquet   questions from TEXT_SINCE onward, with arrival-feature raw material:
                         Id, OwnerUserId, CreationDate, Title, Tags (list), Body
    users.parquet        Id, CreationDate
    _conversion_log.json row counts, watermark removals, tag format, date range
"""

from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
import time
from collections import Counter
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path
from typing import IO

import pyarrow as pa
import pyarrow.parquet as pq
from lxml import etree

from retention import config
from retention.watermarks import post_watermark_reason, user_watermark_reason

BATCH = 500_000
TS = pa.timestamp("ms")

SLIM_SCHEMA = pa.schema(
    [
        ("Id", pa.int64()),
        ("PostTypeId", pa.int8()),
        ("ParentId", pa.int64()),
        ("OwnerUserId", pa.int64()),
        ("CreationDate", TS),
    ]
)
TEXT_SCHEMA = pa.schema(
    [
        ("Id", pa.int64()),
        ("OwnerUserId", pa.int64()),
        ("CreationDate", TS),
        ("Title", pa.string()),
        ("Tags", pa.list_(pa.string())),
        ("Body", pa.string()),
    ]
)
USERS_SCHEMA = pa.schema([("Id", pa.int64()), ("CreationDate", TS)])

KEEP_POST_TYPES = {1, 2}  # 1 = question, 2 = answer; wikis, excerpts etc. are out of scope


# --------------------------------------------------------------------------- parsing helpers


def parse_tags(raw: str | None, formats: Counter) -> list[str]:
    """Tags changed format between dump releases: '<a><b>' in older ones, '|a|b|' in newer."""
    if not raw:
        return []
    if raw.startswith("|"):
        formats["pipe"] += 1
        return [t for t in raw.split("|") if t]
    if raw.startswith("<"):
        formats["angle"] += 1
        return raw[1:-1].split("><")
    raise ValueError(f"Unrecognised Tags format: {raw[:50]!r}")


def _int(v: str | None) -> int | None:
    return int(v) if v not in (None, "") else None


def iter_rows(stream: IO[bytes]) -> Iterator[dict[str, str]]:
    """Yield the attributes of each <row>, freeing memory as we go."""
    for _, elem in etree.iterparse(stream, events=("end",), tag="row", huge_tree=True):
        yield dict(elem.attrib)
        elem.clear()
        while elem.getprevious() is not None:
            del elem.getparent()[0]


class BatchWriter:
    """Buffer rows column-wise and write parquet row groups; rename into place on close."""

    def __init__(self, path: Path, schema: pa.Schema, batch: int = BATCH):
        self.path, self.schema, self.batch = path, schema, batch
        self.tmp = path.with_suffix(".parquet.tmp")
        self.writer = pq.ParquetWriter(self.tmp, schema, compression="zstd")
        self.cols: dict[str, list] = {f.name: [] for f in schema}
        self.n = 0

    def add(self, **row) -> None:
        for k, buf in self.cols.items():
            buf.append(row[k])
        self.n += 1
        if len(self.cols["Id"]) >= self.batch:
            self.flush()

    def flush(self) -> None:
        if not self.cols["Id"]:
            return
        arrays = []
        for field in self.schema:
            values = self.cols[field.name]
            if pa.types.is_timestamp(field.type):
                arrays.append(pa.array(values, pa.string()).cast(field.type))
            else:
                arrays.append(pa.array(values, field.type))
        self.writer.write_table(pa.Table.from_arrays(arrays, schema=self.schema))
        self.cols = {k: [] for k in self.cols}

    def close(self) -> None:
        self.flush()
        self.writer.close()
        os.replace(self.tmp, self.path)


# --------------------------------------------------------------------------- converters


def convert_posts(stream: IO[bytes], out_dir: Path, text_since: str = config.TEXT_SINCE) -> dict:
    out_dir.mkdir(parents=True, exist_ok=True)
    slim = BatchWriter(out_dir / "posts_slim.parquet", SLIM_SCHEMA)
    text = BatchWriter(out_dir / "posts_text.parquet", TEXT_SCHEMA)
    removed, skipped_types, tag_formats = Counter(), Counter(), Counter()
    rows_read = null_owner = 0
    min_date, max_date = "9999", "0000"

    for a in iter_rows(stream):
        rows_read += 1
        post_id = int(a["Id"])
        if reason := post_watermark_reason(post_id):
            removed[reason] += 1
            continue
        ptype = int(a["PostTypeId"])
        if ptype not in KEEP_POST_TYPES:
            skipped_types[ptype] += 1
            continue

        created = a["CreationDate"]
        owner = _int(a.get("OwnerUserId"))
        null_owner += owner is None
        min_date, max_date = min(min_date, created), max(max_date, created)

        slim.add(
            Id=post_id,
            PostTypeId=ptype,
            ParentId=_int(a.get("ParentId")),
            OwnerUserId=owner,
            CreationDate=created,
        )
        # ISO strings compare correctly as text, so no datetime parsing in the hot loop.
        if ptype == 1 and created >= text_since:
            text.add(
                Id=post_id,
                OwnerUserId=owner,
                CreationDate=created,
                Title=a.get("Title"),
                Tags=parse_tags(a.get("Tags"), tag_formats),
                Body=a.get("Body"),
            )
        if rows_read % 1_000_000 == 0:
            print(f"\r    posts read: {rows_read / 1e6:.0f}M", end="", flush=True)

    slim.close()
    text.close()
    print()
    return {
        "rows_read": rows_read,
        "posts_slim_rows": slim.n,
        "posts_text_rows": text.n,
        "text_since": text_since,
        "watermark_rows_removed": dict(removed),
        "skipped_post_types": {str(k): v for k, v in sorted(skipped_types.items())},
        "null_owner_rows": null_owner,
        "tag_formats_seen": dict(tag_formats),
        "min_creation_date": min_date,
        "max_creation_date": max_date,
    }


def convert_users(stream: IO[bytes], out_dir: Path) -> dict:
    out_dir.mkdir(parents=True, exist_ok=True)
    users = BatchWriter(out_dir / "users.parquet", USERS_SCHEMA)
    removed = Counter()
    rows_read = 0
    for a in iter_rows(stream):
        rows_read += 1
        user_id = int(a["Id"])
        if reason := user_watermark_reason(user_id):
            removed[reason] += 1
            continue
        users.add(Id=user_id, CreationDate=a["CreationDate"])
    users.close()
    return {"rows_read": rows_read, "users_rows": users.n, "watermark_rows_removed": dict(removed)}


# --------------------------------------------------------------------------- sources


def sevenzip() -> str:
    exe = os.environ.get("SEVENZIP") or next(
        (p for p in map(shutil.which, ("7z", "7zz", "7za")) if p), None
    )
    if not exe:
        sys.exit("7-Zip command line not found: install it or set SEVENZIP to 7z's full path.")
    return exe


@contextmanager
def open_table(site: config.Site, table: str, raw_dir: Path) -> Iterator[IO[bytes]]:
    """Open <table>.xml for a site, from an extracted file if present, else from the .7z."""
    extracted = raw_dir / site.host / f"{table}.xml"
    if extracted.exists():
        with extracted.open("rb") as f:
            yield f
        return
    archive = raw_dir / site.archive_for(table)
    if not archive.exists():
        sys.exit(f"Missing {archive}. Run `python -m retention.download` first.")
    proc = subprocess.Popen(
        [sevenzip(), "e", "-so", str(archive), f"{table}.xml"],
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
    )
    try:
        yield proc.stdout
    finally:
        proc.stdout.close()
        if proc.wait() not in (0, None):
            err = proc.stderr.read().decode(errors="replace").strip()
            raise RuntimeError(
                f"7z failed extracting {table}.xml from {archive} "
                f"(often an incomplete download; re-run retention.download): {err}"
            )


def convert_site(site: config.Site, raw_dir: Path, out_root: Path) -> dict:
    out_dir = out_root / site.key
    log = {"site": site.host, "dump_id": config.DUMP_ID, "dump_date": config.DUMP_DATE}
    t0 = time.time()
    print(f"[{site.key}] Posts")
    with open_table(site, "Posts", raw_dir) as stream:
        log["posts"] = convert_posts(stream, out_dir)
    print(f"[{site.key}] Users")
    with open_table(site, "Users", raw_dir) as stream:
        log["users"] = convert_users(stream, out_dir)
    log["seconds"] = round(time.time() - t0)
    (out_dir / "_conversion_log.json").write_text(json.dumps(log, indent=2))
    print(json.dumps(log, indent=2))
    return log


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawTextHelpFormatter)
    ap.add_argument("--sites", nargs="+", default=list(config.SITES), choices=list(config.SITES))
    args = ap.parse_args(argv)
    raw_dir = config.RAW_DIR / config.DUMP_ID
    for key in args.sites:
        convert_site(config.SITES[key], raw_dir, config.PARQUET_DIR)
    return 0


if __name__ == "__main__":
    sys.exit(main())
