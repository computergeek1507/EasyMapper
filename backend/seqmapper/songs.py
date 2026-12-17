"""Your changes to one song's mapping, kept in show_mapping.json in your show folder so they come back next time.

    {"voices": {...},                                   <- settings for every song (read by the matcher)
     "songs": {"SS A-Christmas-Twist.zip": {
         "ignore_sources": ["03.10.0Mod INVERTED MEGA TREE"],
         "targets": {"AA Mega Tree": ["03.3.0Mod MEGA TREE 16 x 50"], "Arches-1-Left": []}}}}

"targets" holds only what differs from the automatic mapping; [] means "leave this prop empty".
A song is known by its file name, so the same package opened from another folder finds its changes.
"""
from __future__ import annotations

import json
import os
from pathlib import Path

FILE = "show_mapping.json"


def _read(show_dir: Path) -> dict:
    f = Path(show_dir) / FILE
    if not f.is_file():
        return {}
    with open(f, encoding="utf-8") as h:
        return json.load(h)


def load(show_dir: Path, song: str) -> dict:
    entry = _read(show_dir).get("songs", {}).get(song, {})
    return {"ignore_sources": list(entry.get("ignore_sources", [])), "targets": dict(entry.get("targets", {}))}


def save(show_dir: Path, song: str, ignore: list[str], targets: dict[str, list[str]]) -> None:
    data = _read(show_dir)
    songs = data.setdefault("songs", {})
    if ignore or targets:
        songs[song] = {"ignore_sources": sorted(ignore), "targets": {t: targets[t] for t in sorted(targets)}}
    else:
        songs.pop(song, None)
    if not songs:
        data.pop("songs")
    f = Path(show_dir) / FILE
    tmp = f.with_suffix(".tmp")
    with open(tmp, "w", encoding="utf-8", newline="\n") as h:
        json.dump(data, h, indent=2, ensure_ascii=False)
        h.write("\n")
    os.replace(tmp, f)                          # never leave a half-written file behind
