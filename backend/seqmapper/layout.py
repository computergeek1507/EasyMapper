"""Read the user's layout (xlights_rgbeffects.xml): models, groups and submodels."""
from __future__ import annotations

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


def load_layout(show_dir: str | Path) -> Layout:
    show_dir = Path(show_dir)
    path = show_dir / LAYOUT_FILE
    if not path.is_file():
        raise FileNotFoundError(f"No {LAYOUT_FILE} in {show_dir}")
    root = ET.parse(path).getroot()
    targets: dict[str, Target] = {}
    models = root.find("models")
    if models is not None:
        for m in models.findall("model"):
            name = m.get("name")
            if not name:
                continue
            subs = [s.get("name") for s in m.findall("subModel") if s.get("name")]
            targets[name] = Target(name, m.get("DisplayAs", ""), submodels=subs)
    groups = root.find("modelGroups")
    if groups is not None:
        for g in groups.findall("modelGroup"):
            name = g.get("name")
            if not name:
                continue
            members = [x for x in (g.get("models") or "").split(",") if x]
            targets[name] = Target(name, "ModelGroup", is_group=True, members=members)
    return Layout(show_dir, targets)
