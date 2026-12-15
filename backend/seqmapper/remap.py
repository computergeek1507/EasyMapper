"""Rewrite a vendor .xsq so its effects sit on the user's model names.

Effects reference the shared <EffectDB> and <ColorPalettes> tables by index, so
whole <Element> rows can be copied under a new name without touching those tables.
"""
from __future__ import annotations

import copy
import xml.etree.ElementTree as ET
from dataclasses import dataclass, field
from pathlib import Path

# target model/group name -> one source row name, or several to merge
Mapping = dict[str, list[str]]


@dataclass
class RemapResult:
    targets: int
    dropped_sources: list[str]
    warnings: list[str] = field(default_factory=list)


def normalize_mapping(raw: dict[str, str | list[str]]) -> Mapping:
    out: Mapping = {}
    for target, src in raw.items():
        sources = [src] if isinstance(src, str) else list(src)
        sources = [s for s in sources if s]
        if sources:
            out[target] = sources
    return out


def apply_mapping(xsq_in: str | Path, mapping: Mapping, xsq_out: str | Path) -> RemapResult:
    tree = ET.parse(xsq_in)
    root = tree.getroot()
    effects = root.find("ElementEffects")
    display = root.find("DisplayElements")
    if effects is None or display is None:
        raise ValueError("Not an xLights sequence: missing ElementEffects/DisplayElements")

    src_rows = {e.get("name"): e for e in effects if e.get("type") == "model"}
    src_disp = {e.get("name"): e for e in display if e.get("type") == "model"}
    missing = sorted({s for srcs in mapping.values() for s in srcs if s not in src_rows})
    if missing:
        raise KeyError(f"Sources not in sequence: {missing}")

    result = RemapResult(len(mapping), sorted(set(src_rows) - {s for v in mapping.values() for s in v}))

    def rebuild(parent: ET.Element, build) -> None:
        kept = [e for e in parent if e.get("type") != "model"]   # timing tracks stay as they are
        for e in list(parent):
            parent.remove(e)
        parent.extend(kept)
        for target, sources in mapping.items():
            parent.append(build(target, sources))

    def build_row(target: str, sources: list[str]) -> ET.Element:
        row = copy.deepcopy(src_rows[sources[0]])
        row.set("name", target)
        for extra in sources[1:]:
            other = src_rows[extra]
            layers = [copy.deepcopy(l) for l in other.findall("EffectLayer")]
            # New layers go after the existing model-level layers.
            insert_at = len(row.findall("EffectLayer"))
            for i, layer in enumerate(layers):
                row.insert(insert_at + i, layer)
            if any(c.tag != "EffectLayer" for c in other):
                result.warnings.append(f"{target}: submodel/strand effects of '{extra}' not merged")
        return row

    def build_disp(target: str, sources: list[str]) -> ET.Element:
        tmpl = src_disp.get(sources[0])
        node = copy.deepcopy(tmpl) if tmpl is not None else ET.Element("Element", {"collapsed": "0", "type": "model", "visible": "1"})
        node.set("name", target)
        return node

    rebuild(effects, build_row)
    rebuild(display, build_disp)
    tree.write(xsq_out, encoding="UTF-8", xml_declaration=True)
    return result
