"""xLights Import dialog mapping files (.xmap).

Columns: layout model, strand or submodel, node, source, colour. Names here are "Model" or
"Model/Submodel"; the first strand is "Model/Strand" for us and "Strand 1" for xLights.
"""
from __future__ import annotations

import re
from pathlib import Path

from .remap import Mapping


def _ours(name: str) -> str:
    return re.sub(r"/Strand 1$", "/Strand", name)


def _xlights(name: str) -> str:
    return re.sub(r"/Strand$", "/Strand 1", name)


def read_xmap(path: str | Path) -> Mapping:
    lines = Path(path).read_text(encoding="utf-8-sig").splitlines()
    if not lines:
        return {}
    if lines[0].lstrip().startswith("{"):
        raise ValueError("JSON-format .xmap files are not supported yet")
    try:
        count = int(lines[1].strip())
    except (IndexError, ValueError):
        raise ValueError("Not an .xmap file") from None
    out: Mapping = {}
    for line in lines[2 + count:]:
        cols = line.split("\t")
        if len(cols) < 4:
            continue
        model, strand, node, source = cols[0], cols[1], cols[2], cols[3]
        if node or not source:
            continue                      # rows for a single node: not handled yet
        out.setdefault(_ours(f"{model}/{strand}") if strand else model, []).append(_ours(source))
    return out


def write_xmap(mapping: Mapping, path: str | Path) -> None:
    rows = [(*_xlights(t).partition("/")[::2], _xlights(s)) for t, sources in mapping.items() for s in sources]
    models = list(dict.fromkeys(r[0] for r in rows))
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write(f"false\n{len(models)}\n")
        f.writelines(f"{m}\n" for m in models)
        f.writelines(f"{m}\t{part}\t\t{s}\twhite\n" for m, part, s in rows)
