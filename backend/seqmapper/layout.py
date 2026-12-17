"""Read an xLights layout (xlights_rgbeffects.xml): models, groups, sizes, positions, aliases.

Handles both the 2026 attribute names (NodesPerString, NumArches, CustomModelCompressed, ...)
and the older parm1/parm2/CustomModel form that vendor packages often still carry.
"""
from __future__ import annotations

import re
import xml.etree.ElementTree as ET
from dataclasses import dataclass, field
from pathlib import Path

from .config import LAYOUT_FILE


@dataclass
class Target:
    name: str
    kind: str                      # DisplayAs for a model, "ModelGroup" for a group
    is_group: bool = False
    members: list[str] = field(default_factory=list)
    submodels: list[str] = field(default_factory=list)
    aliases: list[str] = field(default_factory=list)
    nodes: int = 0                 # groups: sum over leaf models
    x: float = 0.0                 # world position (groups: centroid of leaves)
    y: float = 0.0
    x2: float | None = None        # line-like models: end offset
    y2: float | None = None
    category: str = "other"
    active: bool = True
    start: str = ""               # StartChannel as written; equal values = shadow models
    leaves: list[str] = field(default_factory=list)   # groups: every model reached, nested groups expanded


@dataclass
class Layout:
    show_dir: Path
    targets: dict[str, Target]

    @property
    def models(self) -> list[Target]:
        return [t for t in self.targets.values() if not t.is_group]

    @property
    def groups(self) -> list[Target]:
        return [t for t in self.targets.values() if t.is_group]

    def knows(self, name: str) -> bool:
        """A model, a group, or "Model/Submodel" ("Model/Strand" for its first strand)."""
        if name in self.targets:
            return True
        base, _, part = name.partition("/")
        t = self.targets.get(base)
        return t is not None and not t.is_group and (part in t.submodels or part == "Strand")

    def submodel_names(self) -> dict[str, list[str]]:
        """In layout order, which is also the order xLights draws them in."""
        return {t.name: list(t.submodels) for t in self.targets.values()}

    def leaves_of(self, name: str) -> list[str]:
        t = self.targets.get(name) or self.targets.get(name.partition("/")[0])   # "Model/Submodel" reaches its model
        if t is None:
            return []
        return t.leaves if t.is_group else [t.name]


def _num(v: str | None, default: float = 0.0) -> float:
    try:
        return float(v) if v not in (None, "") else default
    except ValueError:
        return default


def _int(m: ET.Element, *names: str, default: int = 0) -> int:
    for n in names:
        v = m.get(n)
        if v not in (None, ""):
            try:
                return int(float(v))
            except ValueError:
                pass
    return default


def _custom_nodes(m: ET.Element) -> int:
    comp = m.get("CustomModelCompressed")
    if comp:
        return len({e.split(",")[0] for e in comp.split(";") if e.strip()})
    data = m.get("CustomModel")
    if data:
        return len({c for c in re.split(r"[,;|]", data) if c.strip()})
    return 0


def node_count(m: ET.Element) -> int:
    t = m.get("DisplayAs", "")
    if t == "Custom":
        return _custom_nodes(m)
    if t == "Arches":
        return _int(m, "NumArches", "parm1", default=1) * _int(m, "NodesPerArch", "parm2")
    if t == "Window Frame":
        top, bottom, side = _int(m, "TopNodes", "parm1"), _int(m, "BottomNodes", "parm3"), _int(m, "SideNodes", "parm2")
        return top + bottom + 2 * side
    if t == "Cube":
        return _int(m, "CubeWidth", "parm1", default=1) * _int(m, "CubeHeight", "parm2", default=1) * _int(m, "CubeDepth", "parm3", default=1)
    if t.startswith("Dmx"):
        return _int(m, "DmxChannelCount", "parm1", default=1)
    strings = _int(m, "NumStrings", "parm1", default=1)
    per = _int(m, "NodesPerString", "parm2")
    return strings * per


# Keyword → category, checked against the model name (and DisplayAs for Custom/line types).
_NAME_RULES: list[tuple[str, str]] = [
    (r"mega ?(tree)?.*(star|topper)|topper", "megastar"),
    (r"mega ?tree|megatree|super ?tree", "megatree"),
    (r"singing|\bsing\b|\bface|mouth", "face"),
    (r"flood|par ?can|wash", "flood"),
    (r"cane", "cane"),
    (r"flake|snow ?flake", "snowflake"),
    (r"spinner|showstopper|starburst|burst", "spinner"),
    (r"icicle", "icicle"),
    (r"arch", "arch"),
    (r"matrix|panel|tune ?to|p5|p10|virtual", "matrix"),
    (r"star", "star"),
    (r"tree", "tree"),
    (r"window|door|frame", "window"),
    (r"pole|stake|pixie|stick", "pole"),
    (r"sphere|ball|globe", "sphere"),
    (r"wreath|circle|ring", "wreath"),
    (r"present|gift|box", "present"),
    (r"eave|roof|outline|line|vertical|horizontal|gutter|rail|driveway|path|fence", "line"),
]

_TYPE_RULES = {
    "Arches": "arch", "Candy Canes": "cane", "Icicles": "icicle", "Star": "star",
    "Matrix": "matrix", "Horiz Matrix": "matrix", "Vert Matrix": "matrix",
    "Spinner": "spinner", "Sphere": "sphere", "Wreath": "wreath", "Circle": "wreath",
    "Window Frame": "window", "Cube": "cube", "Image": "image",
}


def classify(display_as: str, name: str, nodes: int) -> str:
    n = name.lower()
    if display_as.startswith("Dmx"):
        return "dmx"
    by_type = _TYPE_RULES.get(display_as)
    if display_as.startswith("Tree"):
        by_type = "tree"
    if by_type == "tree" and (nodes >= 1000 or re.search(r"mega|super", n)):
        return "megatree"
    if by_type == "star" and re.search(r"mega|topper|super", n):
        return "megastar"
    if by_type and by_type not in ("matrix",):
        return by_type
    if display_as in ("Single Line", "Poly Line"):
        # Lines are lines whatever they are called ("Matrix Top-1" outlines a matrix).
        if nodes <= 4 or re.search(r"flood|par ?can|wash", n):
            return "flood"
        return "icicle" if "icicle" in n else "line"
    for pattern, cat in _NAME_RULES:
        if re.search(pattern, n):
            if cat == "flood" or (cat == "line" and by_type is None):
                return cat
            if by_type == "matrix" and cat not in ("face", "pole", "matrix", "window"):
                return "matrix"
            return cat
    if by_type:
        return by_type
    if display_as in ("Single Line", "Poly Line"):
        return "flood" if nodes <= 4 else "line"
    return "other"


def _group_category(cats: list[str]) -> str:
    if not cats:
        return "other"
    counts: dict[str, int] = {}
    for c in cats:
        c = "line" if c == "window" else c          # window outlines are lines for grouping
        counts[c] = counts.get(c, 0) + 1
    best = max(counts, key=lambda c: counts[c])
    return best if counts[best] / len(cats) >= 0.6 else "mixed"


def load_layout_file(path: str | Path, show_dir: Path | None = None) -> Layout:
    path = Path(path)
    root = ET.parse(path).getroot()
    targets: dict[str, Target] = {}
    models = root.find("models")
    for m in models.findall("model") if models is not None else []:
        name = m.get("name")
        if not name:
            continue
        nodes = node_count(m)
        kind = m.get("DisplayAs", "")
        aliases = [a.get("name", "").lower() for a in m.findall("Aliases/alias") if a.get("name")]
        x2 = m.get("X2")
        y2 = m.get("Y2")
        targets[name] = Target(
            name, kind,
            submodels=[s.get("name") for s in m.findall("subModel") if s.get("name")],
            aliases=aliases, nodes=nodes,
            x=_num(m.get("WorldPosX")), y=_num(m.get("WorldPosY")),
            x2=_num(x2) if x2 is not None else None, y2=_num(y2) if y2 is not None else None,
            category=classify(kind, name, nodes),
            start=m.get("StartChannel", ""),
            active=m.get("Active") != "0",
        )
    groups = root.find("modelGroups")
    raw_groups: dict[str, ET.Element] = {}
    for g in groups.findall("modelGroup") if groups is not None else []:
        name = g.get("name")
        if name:
            raw_groups[name] = g
            targets[name] = Target(
                name, "ModelGroup", is_group=True,
                members=[x for x in (g.get("models") or "").split(",") if x],
                aliases=[a.get("name", "").lower() for a in g.findall("Aliases/alias") if a.get("name")],
            )

    def expand(name: str, seen: set[str]) -> list[str]:
        t = targets.get(name)
        if t is None:
            base = name.split("/")[0]          # "Model/SubModel" members count as their model
            return [base] if base in targets and not targets[base].is_group else []
        if not t.is_group:
            return [name]
        if name in seen:
            return []
        seen.add(name)
        out: list[str] = []
        for member in t.members:
            for leaf in expand(member, seen):
                if leaf not in out:
                    out.append(leaf)
        return out

    for t in list(targets.values()):
        if not t.is_group:
            continue
        t.leaves = expand(t.name, set())
        leaf_models = [targets[n] for n in t.leaves]
        t.nodes = sum(m.nodes for m in leaf_models)
        if leaf_models:
            t.x = sum(m.x for m in leaf_models) / len(leaf_models)
            t.y = sum(m.y for m in leaf_models) / len(leaf_models)
        t.category = _group_category([m.category for m in leaf_models])
    return Layout(show_dir or path.parent, targets)


def load_layout(show_dir: str | Path) -> Layout:
    show_dir = Path(show_dir)
    path = show_dir / LAYOUT_FILE
    if not path.is_file():
        raise FileNotFoundError(f"No {LAYOUT_FILE} in {show_dir}")
    return load_layout_file(path, show_dir)
