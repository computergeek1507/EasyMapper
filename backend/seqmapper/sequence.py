"""Read a vendor .xsq: which model rows carry effects, timing tracks, media."""
from __future__ import annotations

import xml.etree.ElementTree as ET
from dataclasses import dataclass, field
from pathlib import Path


@dataclass
class SourceElement:
    name: str
    layers: int
    effects: int                   # includes submodel / strand / node effects
    sub_rows: list[str] = field(default_factory=list)


@dataclass
class SequenceInfo:
    path: Path
    media_file: str
    frame_ms: int
    duration_s: float
    sources: list[SourceElement]
    timing_tracks: list[str]


def _frame_ms(text: str | None) -> int:
    digits = "".join(ch for ch in (text or "") if ch.isdigit())
    return int(digits) if digits else 50


def load_sequence(xsq: str | Path) -> SequenceInfo:
    xsq = Path(xsq)
    root = ET.parse(xsq).getroot()
    head = root.find("head")
    media = head.findtext("mediaFile", "") if head is not None else ""
    frame_ms = _frame_ms(head.findtext("sequenceTiming") if head is not None else None)
    try:
        duration = float(head.findtext("sequenceDuration", "0")) if head is not None else 0.0
    except ValueError:
        duration = 0.0

    sources: list[SourceElement] = []
    timing: list[str] = []
    effects_root = root.find("ElementEffects")
    for el in effects_root if effects_root is not None else []:
        name = el.get("name", "")
        if el.get("type") == "timing":
            timing.append(name)
            continue
        if el.get("type") != "model":
            continue
        count = sum(1 for _ in el.iter("Effect"))
        if count == 0:
            continue
        subs = [c.get("name", "") for c in el if c.tag == "SubModelEffectLayer" and c.get("name")]
        sources.append(SourceElement(name, len(el.findall("EffectLayer")), count, subs))
    return SequenceInfo(xsq, media, frame_ms, duration, sources, timing)
