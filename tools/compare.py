r"""Before/after check for a matcher change: map every test song with the old and the new matcher and print what moved.

    backend\.venv\Scripts\python tools\compare.py --layout E:\MyShow\xlights_rgbeffects.xml [--before HEAD] [--songs tools\songs.txt]

--before: a git revision (default HEAD) whose backend/seqmapper/matcher.py is "before"; the working copy is "after".
--songs: one package path per line (default tools/songs.txt, git-ignored: personal paths).
Effects, lit props and every changed row per song. A change should only ever move what it was meant to move.
"""
from __future__ import annotations

import argparse
import importlib.util
import io
import contextlib
import os
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def load(path: Path, name: str):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--layout", required=True)
    ap.add_argument("--before", default="HEAD")
    ap.add_argument("--songs", default=str(ROOT / "tools" / "songs.txt"))
    ap.add_argument("--rows", type=int, default=26, help="changed rows shown per song")
    a = ap.parse_args()
    old = subprocess.run(["git", "show", f"{a.before}:backend/seqmapper/matcher.py"], cwd=ROOT,
                         capture_output=True, text=True, encoding="utf-8", check=True).stdout
    with tempfile.TemporaryDirectory() as tmp:
        (Path(tmp) / "matcher_before.py").write_text(old, encoding="utf-8")
        before = load(Path(tmp) / "matcher_before.py", "matcher_before")
    after = load(ROOT / "backend" / "seqmapper" / "matcher.py", "matcher_after")
    songs = [s.strip() for s in Path(a.songs).read_text(encoding="utf-8").splitlines() if s.strip() and not s.startswith("#")]
    for z in songs:
        with tempfile.TemporaryDirectory() as d:
            try:
                with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
                    x, lay = before.unpack(z, d)
                    (pa, ca, _), (pb, cb, _) = [m.make_plan(x, lay, a.layout, {}) for m in (before, after)]
            except (SystemExit, Exception) as e:
                print("==", os.path.basename(z), "skipped:", e)
                continue
        A = {r["target"]: r["source"] for r in pa.rows}
        B = {r["target"]: r["source"] for r in pb.rows}
        f = lambda c: "%d/%d lit %d" % (c["effects_mapped"], c["effects"], c["props_lit"])
        print("==", os.path.basename(z)[:50], f(ca), "->", f(cb), "| now dark:", sorted(set(cb["dark"]) - set(ca["dark"])))
        moved = [(t, A.get(t), B.get(t)) for t in dict.fromkeys(list(A) + list(B)) if A.get(t) != B.get(t)]
        for t, x1, x2 in moved[:a.rows]:
            print("    %s: %s -> %s" % (t, x1, x2))
        if len(moved) > a.rows:
            print("    + %d more" % (len(moved) - a.rows))


if __name__ == "__main__":
    main()
