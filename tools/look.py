r"""Every vendor row of one package and where it lands on a layout: the quickest way to review a song.

    backend\.venv\Scripts\python tools\look.py <package> --layout E:\MyShow\xlights_rgbeffects.xml
"""
from __future__ import annotations

import argparse
import collections
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))
from seqmapper import matcher as m  # noqa: E402

ap = argparse.ArgumentParser()
ap.add_argument("package")
ap.add_argument("--layout", required=True)
a = ap.parse_args()
with tempfile.TemporaryDirectory() as d:
    x, lay = m.unpack(a.package, d)
    pl, c, _ = m.make_plan(x, lay, a.layout, {})
v = pl.v
print("effects %d/%d  props lit %d/%d" % (c["effects_mapped"], c["effects"], c["props_lit"], c["props"]))
by = collections.defaultdict(list)
for r in pl.rows:
    by[r["source"]].append("%s[%s]" % (r["target"], r["confidence"][0]))
for n, u in sorted(pl.uses.items(), key=lambda k: k[1].row):
    kind = dict(v.mix(n)) if n in v.leaf else v.props[n.split("/")[0]].family if n.split("/")[0] in v.props else "?"
    print("%-42s n=%-4d %-30s -> %s" % (n[:42], u.n, str(kind)[:30], ", ".join(by.get(n, ["-"]))[:240]))
print("DARK", c["dark"])
for n in pl.notes:
    print("*", n[:230])
