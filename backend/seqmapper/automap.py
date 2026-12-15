"""Suggest a mapping by name. Deliberately simple; smarter matching comes later."""
from __future__ import annotations

import re

from .layout import Layout
from .remap import Mapping
from .sequence import SequenceInfo

_NOISE = re.compile(r"\b(group|grp|all)\b")


def _key(name: str) -> str:
    return re.sub(r"[^a-z0-9]", "", name.lower())


def _loose(name: str) -> str:
    return _key(_NOISE.sub(" ", name.lower()))


def suggest(layout: Layout, seq: SequenceInfo, hints: Mapping | None = None) -> Mapping:
    """Exact name, then case/punctuation-insensitive, then ignoring 'group'/'all' words."""
    sources = [s.name for s in seq.sources]
    source_set = set(sources)
    by_key: dict[str, str] = {}
    by_loose: dict[str, str] = {}
    for s in sources:
        by_key.setdefault(_key(s), s)
        by_loose.setdefault(_loose(s), s)

    out: Mapping = {}
    for target in layout.targets:
        if hints and target in hints:
            picked = [s for s in hints[target] if s in source_set]
            if picked:
                out[target] = picked
                continue
        if target in source_set:
            out[target] = [target]
        elif (s := by_key.get(_key(target))):
            out[target] = [s]
        elif (lk := _loose(target)) and (s := by_loose.get(lk)):
            out[target] = [s]
    return out
