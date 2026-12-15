"""xLights Import dialog mapping files (.xmap): column 1 is the layout model, column 4 the source."""
from __future__ import annotations

from pathlib import Path

from .remap import Mapping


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
        if strand or node or not source:
            continue                      # submodel/strand/node rows: not handled yet
        out.setdefault(model, []).append(source)
    return out


def write_xmap(mapping: Mapping, path: str | Path) -> None:
    rows = [(t, s) for t, sources in mapping.items() for s in sources]
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write(f"false\n{len(mapping)}\n")
        f.writelines(f"{t}\n" for t in mapping)
        f.writelines(f"{t}\t\t\t{s}\twhite\n" for t, s in rows)
