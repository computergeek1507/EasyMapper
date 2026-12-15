"""One mapping job: a user layout + one vendor sequence + the mapping between them."""
from __future__ import annotations

import shutil
import threading
import uuid
from dataclasses import dataclass, field
from pathlib import Path

from .config import find_xlights, work_dir
from .layout import Layout, load_layout
from .package import Package, open_package
from .remap import Mapping, apply_mapping
from .render import RenderResult, Stage, run_headless, stage_show
from .sequence import SequenceInfo, load_sequence


@dataclass
class RenderJob:
    state: str = "idle"           # idle | running | done | failed
    result: RenderResult | None = None
    error: str = ""
    xsq: Path | None = None


@dataclass
class Session:
    id: str
    dir: Path
    layout: Layout
    package: Package | None = None
    sequence: SequenceInfo | None = None
    mapping: Mapping = field(default_factory=dict)
    render: RenderJob = field(default_factory=RenderJob)
    _stage: Stage | None = None

    def load_sequence(self, path: str | Path) -> None:
        pkg_dir = self.dir / "package"
        if pkg_dir.exists():
            shutil.rmtree(pkg_dir)
        self.package = open_package(path, pkg_dir)
        self.sequence = load_sequence(self.package.xsq)
        self.mapping = {}
        self._stage = None
        self.render = RenderJob()

    def start_render(self) -> None:
        if self.package is None:
            raise RuntimeError("Load a sequence first")
        if not self.mapping:
            raise RuntimeError("Nothing is mapped")
        if self.render.state == "running":
            raise RuntimeError("A render is already running")
        xlights = find_xlights()
        if xlights is None:
            raise RuntimeError("xLights not found; set SEQMAPPER_XLIGHTS to its executable")
        self.render = RenderJob(state="running")
        threading.Thread(target=self._render, args=(xlights,), daemon=True).start()

    def _render(self, xlights: Path) -> None:
        job = self.render
        try:
            if self._stage is None:
                self._stage = stage_show(self.layout.show_dir, self.package, self.dir / "stage")
            xsq = self._stage.xsq_dir / f"{self.package.xsq.stem}_mapped.xsq"
            apply_mapping(self.package.xsq, self.mapping, xsq)
            job.xsq = xsq
            job.result = run_headless(xlights, self._stage, xsq, self.dir / "out")
            job.state = "done" if job.result.ok else "failed"
        except Exception as e:     # surfaced to the UI as the job's error
            job.error = str(e)
            job.state = "failed"


class SessionStore:
    def __init__(self) -> None:
        self._sessions: dict[str, Session] = {}

    def create(self, show_dir: str) -> Session:
        layout = load_layout(show_dir)
        sid = uuid.uuid4().hex[:12]
        d = work_dir() / "sessions" / sid
        d.mkdir(parents=True, exist_ok=True)
        s = Session(sid, d, layout)
        self._sessions[sid] = s
        return s

    def get(self, sid: str) -> Session | None:
        return self._sessions.get(sid)
