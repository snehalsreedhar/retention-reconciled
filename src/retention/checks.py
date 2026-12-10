"""Run sql/data_checks.sql against one site's parquet folder."""

from __future__ import annotations

import json
from pathlib import Path

import duckdb

from retention import config

CHECKS_SQL = config.ROOT / "sql" / "data_checks.sql"


def run_checks(site_dir: Path, dump_date: str | None = None) -> dict[str, tuple[int, int]]:
    """Return {check_name: (n_bad, n_total)} for one site."""
    log_path = site_dir / "_conversion_log.json"
    log = json.loads(log_path.read_text()) if log_path.exists() else {}
    dump_date = dump_date or log.get("dump_date", config.DUMP_DATE)
    text_since = log.get("posts", {}).get("text_since", config.TEXT_SINCE)

    con = duckdb.connect()
    for table in ("posts_slim", "posts_text", "users"):
        con.execute(
            f"CREATE VIEW {table} AS SELECT * FROM read_parquet('{(site_dir / table).as_posix()}.parquet')"
        )
    con.execute(f"SET VARIABLE dump_date = '{dump_date}'")
    con.execute(f"SET VARIABLE text_since = '{text_since}'")
    con.execute(f"SET VARIABLE network_epoch = '{config.NETWORK_EPOCH}'")
    rows = con.execute(CHECKS_SQL.read_text()).fetchall()
    return {name: (int(bad), int(total)) for name, bad, total in rows}


if __name__ == "__main__":
    for site_dir in sorted(p for p in config.PARQUET_DIR.iterdir() if p.is_dir()):
        print(site_dir.name)
        for name, (bad, total) in run_checks(site_dir).items():
            print(f"  {name:<30} {bad:>10,} bad of {total:>12,}")
