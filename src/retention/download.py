"""Download the dump archives this project needs and record their checksums.

    python -m retention.download                # all sites in config.SITES
    python -m retention.download --sites math   # one site

Resumes partial downloads. The Stack Overflow archive is the big one (~69 GB for the 2026-03-31 release);
if archive.org is slow, use the torrent for the same release instead and drop the files into
data/raw/<DUMP_ID>/ - this script will skip anything already complete and still hash it.

Compare the printed md5 values against archive.org's listing for the release
(https://archive.org/metadata/<DUMP_ID>), or the sha256 values against the community list:
https://github.com/LunarWatcher/se-data-dump-transformer/blob/master/docs/meta/Hashes.md
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
import urllib.error
import urllib.request
from pathlib import Path

from retention import config

CHUNK = 8 * 1024 * 1024


def remote_size(url: str) -> int | None:
    req = urllib.request.Request(url, method="HEAD")
    try:
        with urllib.request.urlopen(req, timeout=60) as resp:
            n = resp.headers.get("Content-Length")
            return int(n) if n else None
    except urllib.error.HTTPError as e:
        if e.code == 404:
            raise FileNotFoundError(
                f"{url} not found. Check the file names in the archive.org item for "
                f"{config.DUMP_ID}; naming occasionally changes between releases."
            ) from e
        raise


def download(url: str, dest: Path) -> None:
    total = remote_size(url)
    have = dest.stat().st_size if dest.exists() else 0
    if total is not None and have == total:
        print(f"  already complete: {dest.name}")
        return
    headers = {"Range": f"bytes={have}-"} if have else {}
    req = urllib.request.Request(url, headers=headers)
    with urllib.request.urlopen(req, timeout=60) as resp, dest.open("ab" if have else "wb") as f:
        done = have
        while chunk := resp.read(CHUNK):
            f.write(chunk)
            done += len(chunk)
            if total:
                print(f"\r  {dest.name}: {done / 1e9:.2f} / {total / 1e9:.2f} GB", end="")
    print()


def hashes(path: Path) -> dict[str, str]:
    """sha256 for the record; md5 to compare against archive.org's own file listing."""
    sha, md5 = hashlib.sha256(), hashlib.md5()
    with path.open("rb") as f:
        while chunk := f.read(CHUNK):
            sha.update(chunk)
            md5.update(chunk)
    return {"sha256": sha.hexdigest(), "md5": md5.hexdigest()}


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawTextHelpFormatter)
    ap.add_argument("--sites", nargs="+", default=list(config.SITES), choices=list(config.SITES))
    ap.add_argument("--no-download", action="store_true", help="only hash files already present")
    args = ap.parse_args(argv)

    out_dir = config.RAW_DIR / config.DUMP_ID
    out_dir.mkdir(parents=True, exist_ok=True)
    checksum_file = out_dir / "checksums.json"
    sums = json.loads(checksum_file.read_text()) if checksum_file.exists() else {}

    for key in args.sites:
        for name in config.SITES[key].archives():
            dest = out_dir / name
            if not args.no_download:
                print(f"{name}")
                download(f"{config.ARCHIVE_BASE_URL}/{name}", dest)
            if dest.exists():
                sums[name] = {**hashes(dest), "bytes": dest.stat().st_size}
                print(f"  md5 {sums[name]['md5']}  sha256 {sums[name]['sha256']}")

    checksum_file.write_text(json.dumps(sums, indent=2, sort_keys=True))
    print(f"\nChecksums written to {checksum_file}. Copy them into docs/data_log.md.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
