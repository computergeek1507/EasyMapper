"""Where things live: the xLights executable and seqmapper's working folder."""
from __future__ import annotations

import os
import shutil
import sys
from pathlib import Path

LAYOUT_FILE = "xlights_rgbeffects.xml"
NETWORKS_FILE = "xlights_networks.xml"


def find_xlights() -> Path | None:
    """The installed xLights binary, or None. SEQMAPPER_XLIGHTS overrides the search."""
    env = os.environ.get("SEQMAPPER_XLIGHTS")
    if env:
        return Path(env) if Path(env).is_file() else None
    candidates: list[Path] = []
    if sys.platform == "win32":
        for root in (os.environ.get("ProgramFiles"), os.environ.get("ProgramFiles(x86)")):
            if root:
                candidates.append(Path(root) / "xLights" / "xLights.exe")
    elif sys.platform == "darwin":
        candidates.append(Path("/Applications/xLights.app/Contents/MacOS/xLights"))
    else:
        found = shutil.which("xLights")
        if found:
            candidates.append(Path(found))
        candidates.append(Path("/usr/bin/xLights"))
    return next((c for c in candidates if c.is_file()), None)


def work_dir() -> Path:
    """Per-user scratch area for extracted packages and renders. SEQMAPPER_WORK overrides it."""
    env = os.environ.get("SEQMAPPER_WORK")
    if env:
        base = Path(env)
    elif sys.platform == "win32":
        base = Path(os.environ.get("LOCALAPPDATA", Path.home())) / "seqmapper"
    elif sys.platform == "darwin":
        base = Path.home() / "Library" / "Application Support" / "seqmapper"
    else:
        base = Path(os.environ.get("XDG_DATA_HOME", Path.home() / ".local" / "share")) / "seqmapper"
    base.mkdir(parents=True, exist_ok=True)
    return base


def dev_defaults() -> dict:
    """Prefilled paths for testing: backend/dev_defaults.json (git-ignored) or SEQMAPPER_DEFAULTS."""
    import json

    path = Path(os.environ.get("SEQMAPPER_DEFAULTS") or Path(__file__).resolve().parents[1] / "dev_defaults.json")
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
