"""Score the matcher over a folder of vendor packages.

  python -m seqmapper.scorecard <show folder> <folder of .zip/.xsqz>

Two numbers matter together: the share of vendor effects placed, and how many of your props got a
mapping of their own. "own layout" maps each package onto its vendor's layout and should be near 100%.
"""
from __future__ import annotations

import sys
import tempfile
from pathlib import Path

from . import matcher
from .config import LAYOUT_FILE
from .package import PACKAGE_SUFFIXES


def main() -> None:
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    sys.stdout.reconfigure(errors="replace")
    show, folder = Path(sys.argv[1]) / LAYOUT_FILE, Path(sys.argv[2])
    print(f"{'package':<60} {'effects':>8} {'placed':>7} {'props':>9} {'low':>5} {'own layout':>11}")
    for pkg in sorted(p for p in folder.iterdir() if p.suffix.lower() in PACKAGE_SUFFIXES):
        with tempfile.TemporaryDirectory() as tmp:
            try:
                xsq, vendor = matcher.unpack(str(pkg), tmp)
            except SystemExit as e:
                print(f"{pkg.stem[:60]:<60} skipped: {str(e)[:70]}")
                continue
            plan, cov, _ = matcher.make_plan(xsq, vendor, str(show))
            own, total, _ = matcher.make_plan(xsq, vendor, vendor)
        good = sum(r["effects"] for r in own.rows if r["target"] == r["source"])
        low = sum(r["confidence"] == "low" for r in plan.rows)
        print(f"{pkg.stem[:60]:<60} {cov['effects']:>8} {100 * cov['effects_mapped'] / max(1, cov['effects']):>6.0f}% "
              f"{cov['props_lit']:>4}/{cov['props']:<4} {low:>5} {100 * good / max(1, total['effects']):>10.0f}%")


if __name__ == "__main__":
    main()
