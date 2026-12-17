"""Rewrite a vendor .xsq so its effects sit on the user's model names.

Effects reference the shared <EffectDB> and <ColorPalettes> tables by index, so effect
layers can be copied under a new name without touching those tables.

Names are a model or group ("Arch-1"), one of its submodels ("Arch-1/Outline") or its
strands ("Arch-1/Strand"), on both sides of the mapping.
"""
from __future__ import annotations

import copy
from dataclasses import dataclass, field
from pathlib import Path

from lxml import etree as ET

from .matcher import PARSER, carry_faces, fit_render_style, fix_faces

# target name -> one source row name, or several to merge
Mapping = dict[str, list[str]]

STRAND = "Strand"


@dataclass
class RemapResult:
    targets: int
    dropped_sources: list[str]
    warnings: list[str] = field(default_factory=list)
    faces_changed: int = 0


def normalize_mapping(raw: dict[str, str | list[str]]) -> Mapping:
    out: Mapping = {}
    for target, src in raw.items():
        sources = [src] if isinstance(src, str) else list(src)
        sources = [s for s in sources if s]
        if sources:
            out[target] = sources
    return out


def split_name(name: str, known) -> tuple[str, str]:
    """("Arch-1", "Outline") for "Arch-1/Outline"; a name that exists as written is never split."""
    if name in known:
        return name, ""
    base, _, part = name.partition("/")
    return base, part


def part_name(layer) -> str:
    return layer.get("name") or layer.tag


def _retag(layer, part: str, index: int):
    """A copy of one effect layer, as a model layer (part == "") or as a layer of that submodel/strand."""
    if part == STRAND and layer.tag == STRAND:
        new = copy.deepcopy(layer)                  # keeps effects on single nodes
        return new
    new = ET.Element("EffectLayer" if not part else STRAND if part == STRAND else "SubModelEffectLayer")
    if part == STRAND:
        new.set("index", "0")
    if part and index:
        new.set("layer", str(index))
    if part and part != STRAND:
        new.set("name", part)
    new.extend(copy.deepcopy(e) for e in layer if e.tag == "Effect")
    return new


def apply_mapping(
    xsq_in: str | Path,
    mapping: Mapping,
    xsq_out: str | Path,
    submodels: dict[str, list[str]] | None = None,
    faces_layout=None,
    spread: set[str] | None = None,
    vendor: tuple[Path, Path] | None = None,
) -> RemapResult:
    """Write the mapped sequence.

    `submodels` (model or group -> its submodel names) lets a whole-prop mapping carry over the
    vendor's submodel effects only where the target has a submodel of that name; without it they
    are all copied. As soon as a target has submodel rows of its own, only those are used.
    `spread` names the groups driven by a single vendor prop: each prop then draws the full effect.
    `faces_layout` (matcher.Layout) switches singing props to a face they really have;
    with `vendor` (its layout file, its media folder) the picture faces it lacks are stored in the sequence.
    """
    tree = ET.parse(str(xsq_in), PARSER)
    root = tree.getroot()
    effects = root.find("ElementEffects")
    display = root.find("DisplayElements")
    if effects is None or display is None:
        raise ValueError("Not an xLights sequence: missing ElementEffects/DisplayElements")

    src_rows = {e.get("name"): e for e in effects if e.get("type") == "model"}
    src_disp = {e.get("name"): e for e in display if e.get("type") == "model"}

    def layers_of(source: str) -> list:
        base, part = split_name(source, src_rows)
        row = src_rows.get(base)
        if row is None:
            return []
        return [c for c in row if (c.tag == "EffectLayer" if not part else c.tag != "EffectLayer" and part_name(c) == part)]

    missing = sorted({s for srcs in mapping.values() for s in srcs if not layers_of(s)})
    if missing:
        raise KeyError(f"Sources not in sequence: {missing}")

    # Rows keep the order of the mapping: xLights draws lower rows over higher ones.
    known = set(submodels or ())
    rows: dict[str, dict[str, list[str]]] = {}
    for target, sources in mapping.items():
        base, part = split_name(target, known)
        rows.setdefault(base, {})[part] = sources

    used = {split_name(s, src_rows)[0] for v in mapping.values() for s in v}
    result = RemapResult(len(mapping), sorted(set(src_rows) - used))

    def build_row(target: str, parts: dict[str, list[str]]):
        row = ET.Element("Element", type="model", name=target)
        wanted: dict[str, list] = {p: [l for s in srcs for l in layers_of(s)] for p, srcs in parts.items()}
        if set(parts) == {""}:
            allowed = None if submodels is None else submodels.get(target, [])
            for s in parts[""]:
                base, part = split_name(s, src_rows)
                for c in src_rows[base] if not part else ():
                    n = part_name(c)
                    if c.tag != "EffectLayer" and (allowed is None or n in allowed or n == STRAND and allowed):
                        wanted.setdefault(n, []).append(c)
                    elif c.tag != "EffectLayer":
                        note = f"{target}: no submodel '{n}' for the effects of '{base}'"
                        if note not in result.warnings:
                            result.warnings.append(note)
        # Where submodels overlap the last one wins, so keep the layout's order (strands after them).
        order = {"": -1, **{n: i for i, n in enumerate((submodels or {}).get(target, []))}}
        for part in sorted(wanted, key=lambda p: order.get(p, len(order))):
            row.extend(_retag(l, part, i) for i, l in enumerate(wanted[part]))
        if row.find("EffectLayer") is None:
            row.insert(0, ET.Element("EffectLayer"))
        return row

    def build_disp(target: str, parts: dict[str, list[str]]):
        first = next(iter(parts.values()))[0]
        tmpl = src_disp.get(split_name(first, src_rows)[0])
        node = ET.Element("Element", dict(tmpl.attrib) if tmpl is not None else {"collapsed": "0", "type": "model", "visible": "1"})
        node.set("name", target)
        return node

    for parent, build in ((effects, build_row), (display, build_disp)):
        kept = [e for e in parent if e.get("type") != "model"]   # timing tracks stay as they are
        parent[:] = kept + [build(t, p) for t, p in rows.items()]
    if faces_layout is not None and root.find("EffectDB") is not None:
        result.faces_changed = fix_faces(root, faces_layout)
        if vendor is not None:
            short = carry_faces(root, faces_layout, str(vendor[0]), str(vendor[1]))[1]
            result.warnings += [f"Pictures of the singing face '{n}' are not in the package" for n in short]
    if spread is not None and root.find("EffectDB") is not None:
        fit_render_style(root, spread, set(faces_layout.props) if faces_layout is not None else ())
    tree.write(str(xsq_out), encoding="UTF-8", xml_declaration=True)
    return result
