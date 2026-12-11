"""Check that a rerun reproduces the committed numbers.

    python -m retention.verify            # compare reports/ with the last commit
    python -m retention.verify --ref v1.0 # ...or with any other git ref

Every CSV and JSON file under reports/ is compared with its committed version: text must
match exactly, numbers to a relative tolerance of 1e-8. A tolerance is needed because
floating-point sums differ in the last digits across machines (a Mac and Linux run of
stage 2 differ by about 1e-14). Figures are not compared: PNG bytes depend on the platform's
fonts and libraries, and they are drawn from the numbers checked here.
"""

from __future__ import annotations

import argparse
import io
import json
import math
import subprocess
import sys

import numpy as np
import pandas as pd

from retention import config

RTOL, ATOL = 1e-8, 1e-12


def _git(*args: str) -> str:
    return subprocess.run(
        ["git", *args], cwd=config.ROOT, capture_output=True, text=True, check=True
    ).stdout


def _same_json(a, b) -> bool:
    if isinstance(a, dict) and isinstance(b, dict):
        return a.keys() == b.keys() and all(_same_json(a[k], b[k]) for k in a)
    if isinstance(a, list) and isinstance(b, list):
        return len(a) == len(b) and all(_same_json(x, y) for x, y in zip(a, b))
    if isinstance(a, (int, float)) and isinstance(b, (int, float)):
        if math.isnan(a) or math.isnan(b):
            return math.isnan(a) and math.isnan(b)
        return math.isclose(a, b, rel_tol=RTOL, abs_tol=ATOL)
    return a == b


def _same_csv(new: pd.DataFrame, old: pd.DataFrame) -> bool:
    if list(new.columns) != list(old.columns) or len(new) != len(old):
        return False
    for c in new.columns:
        a, b = new[c], old[c]
        if pd.api.types.is_numeric_dtype(a) and pd.api.types.is_numeric_dtype(b):
            if not np.allclose(
                a.astype(float), b.astype(float), rtol=RTOL, atol=ATOL, equal_nan=True
            ):
                return False
        elif not a.astype(str).equals(b.astype(str)):
            return False
    return True


def verify(ref: str = "HEAD") -> list[str]:
    """Paths under reports/ whose numbers differ from `ref`."""
    files = [
        f
        for f in _git("ls-tree", "-r", "--name-only", ref, "reports").split()
        if f.endswith((".csv", ".json"))
    ]
    bad = []
    for f in files:
        path = config.ROOT / f
        old = _git("show", f"{ref}:{f}")
        if not path.exists():
            bad.append(f"{f} (missing)")
            continue
        if f.endswith(".json"):
            ok = _same_json(json.loads(path.read_text()), json.loads(old))
        else:
            ok = _same_csv(pd.read_csv(path), pd.read_csv(io.StringIO(old)))
        print(f"{'ok  ' if ok else 'DIFF'} {f}")
        if not ok:
            bad.append(f)
    return bad


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawTextHelpFormatter)
    ap.add_argument("--ref", default="HEAD", help="git ref to compare with (default HEAD)")
    args = ap.parse_args(argv)
    bad = verify(args.ref)
    print(
        f"\n{'All numbers reproduce.' if not bad else f'{len(bad)} file(s) differ: ' + ', '.join(bad)}"
    )
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
