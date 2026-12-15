"""Open a vendor sequence: a bare .xsq, or a packaged .xsqz / .zip."""
from __future__ import annotations

import zipfile
from dataclasses import dataclass
from pathlib import Path

from .config import LAYOUT_FILE

PACKAGE_SUFFIXES = {".xsqz", ".zip"}


@dataclass
class Package:
    source: Path         # what the user picked
    root: Path           # folder treated as the vendor's show folder (media resolves from here)
    xsq: Path            # the sequence inside it
    extracted: bool      # True when root is our own extracted copy we may write into
    vendor_layout: Path | None


def _safe_extract(zf: zipfile.ZipFile, dest: Path) -> None:
    dest = dest.resolve()
    for info in zf.infolist():
        target = (dest / info.filename).resolve()
        if not target.is_relative_to(dest):
            raise ValueError(f"Unsafe path in package: {info.filename}")
    zf.extractall(dest)


def _pick_xsq(candidates: list[Path]) -> Path:
    if not candidates:
        raise ValueError("No .xsq sequence found in the package")
    # Packages occasionally carry backups; the real sequence is the largest one.
    return max(candidates, key=lambda p: p.stat().st_size)


def open_package(path: str | Path, dest: Path) -> Package:
    path = Path(path)
    if not path.is_file():
        raise FileNotFoundError(path)
    suffix = path.suffix.lower()
    if suffix == ".xsq":
        return Package(path, path.parent, path, False, None)
    if suffix not in PACKAGE_SUFFIXES:
        raise ValueError(f"Unsupported file type: {path.suffix}")

    dest.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(path) as zf:
        _safe_extract(zf, dest)
    xsq = _pick_xsq([p for p in dest.rglob("*.xsq") if "backup" not in p.parts[-2].lower()] or list(dest.rglob("*.xsq")))

    # The vendor's show folder is the nearest ancestor of the sequence holding a layout file.
    root = xsq.parent
    for folder in [xsq.parent, *xsq.parents]:
        if (folder / LAYOUT_FILE).is_file():
            root = folder
            break
        if folder == dest:
            break
    layout = root / LAYOUT_FILE
    return Package(path, root, xsq, True, layout if layout.is_file() else None)
