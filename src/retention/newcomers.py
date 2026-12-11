"""Build the newcomer table for each site from sql/newcomers.sql.

    python -m retention.newcomers                    # all converted sites
    python -m retention.newcomers --sites math       # one site

Writes data/parquet/<site>/newcomers.parquet: one row per newcomer definition x user, with
arrival features and retention outcomes (NULL where the follow-up window is incomplete).
"""

from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

import duckdb

from retention import config

SQL = config.ROOT / "sql" / "newcomers.sql"


def dump_end_for(site_dir: Path) -> str:
    """Exclusive end of the data: the day after the dump date recorded at conversion."""
    log = json.loads((site_dir / "_conversion_log.json").read_text())
    return str(
        duckdb.sql(f"SELECT (DATE '{log['dump_date']}' + INTERVAL 1 DAY)::DATE").fetchall()[0][0]
    )


def connect(memory_limit: str | None = None) -> duckdb.DuckDBPyConnection:
    con = duckdb.connect()
    tmp = config.ROOT / "data" / "tmp"
    tmp.mkdir(parents=True, exist_ok=True)
    con.execute(f"SET temp_directory = '{tmp.as_posix()}'")  # spill to disk on big sites
    con.execute("SET preserve_insertion_order = false")
    if memory_limit:
        con.execute(f"SET memory_limit = '{memory_limit}'")
    return con


def build_site(
    site_dir: Path,
    con: duckdb.DuckDBPyConnection,
    arrivals_from: str = config.ARRIVALS_FROM,
    dump_end: str | None = None,
) -> dict:
    out = site_dir / "newcomers.parquet"
    variables = {
        "slim_path": (site_dir / "posts_slim.parquet").as_posix(),
        "text_path": (site_dir / "posts_text.parquet").as_posix(),
        "users_path": (site_dir / "users.parquet").as_posix(),
        "arrivals_from": arrivals_from,
        "dump_end": dump_end or dump_end_for(site_dir),
    }
    for k, v in variables.items():
        con.execute(f"SET VARIABLE {k} = '{v}'")
    t0 = time.time()
    query = SQL.read_text().strip().rstrip(";")
    con.execute(f"COPY ({query}) TO '{out.as_posix()}' (FORMAT parquet, COMPRESSION zstd)")
    summary = con.execute(
        f"""
        SELECT newcomer_def,
               COUNT(*)                         AS newcomers,
               COUNT(*) FILTER (complete_365d)  AS with_full_year,
               ROUND(AVG(any_post_365d::INT), 4) AS any_post_365d_rate
        FROM '{out.as_posix()}'
        GROUP BY 1 ORDER BY 1
        """
    ).fetchall()
    result = {
        "site": site_dir.name,
        "seconds": round(time.time() - t0),
        "by_definition": {
            d: {"newcomers": n, "with_full_year": c, "any_post_365d_rate": r}
            for d, n, c, r in summary
        },
    }
    print(json.dumps(result, indent=2))
    return result


def main(argv: list[str] | None = None) -> int:
    sites = sorted(
        p.name for p in config.PARQUET_DIR.iterdir() if (p / "posts_slim.parquet").exists()
    )
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawTextHelpFormatter)
    ap.add_argument("--sites", nargs="+", default=sites, choices=sites)
    ap.add_argument(
        "--arrivals-from",
        default=config.ARRIVALS_FROM,
        help=f"first arrival date kept (default {config.ARRIVALS_FROM})",
    )
    ap.add_argument("--memory-limit", help="e.g. 6GB; DuckDB spills to data/tmp beyond it")
    args = ap.parse_args(argv)
    con = connect(args.memory_limit)
    for site in args.sites:
        print(f"[{site}] newcomers")
        build_site(config.PARQUET_DIR / site, con, arrivals_from=args.arrivals_from)
    return 0


if __name__ == "__main__":
    sys.exit(main())
