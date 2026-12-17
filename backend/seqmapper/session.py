"""One mapping job: a user layout + one vendor sequence + the mapping between them."""
from __future__ import annotations

import shutil
import threading
import uuid
from dataclasses import dataclass, field
from pathlib import Path

from . import matcher
from .automap import Choice, automap, shadow_models
from .config import LAYOUT_FILE, find_xlights, work_dir
from .layout import Layout, load_layout, load_layout_file
from .package import Package, open_package
from .remap import Mapping, apply_mapping
from .render import VENDOR_LAYOUT_COPY, RenderResult, Stage, lit_models, run_headless, stage_show
from .sequence import SequenceInfo, load_sequence


@dataclass
class RenderJob:
    state: str = "idle"           # idle | running | checking | done | failed
    result: RenderResult | None = None
    error: str = ""
    xsq: Path | None = None
    lit: dict[str, float] | None = None   # model -> fraction of its channels lit; None = not checked


@dataclass
class Session:
    id: str
    dir: Path
    layout: Layout
    package: Package | None = None
    sequence: SequenceInfo | None = None
    vendor: Layout | None = None
    mapping: Mapping = field(default_factory=dict)
    choices: dict[str, list[Choice]] = field(default_factory=dict)
    notes: list[str] = field(default_factory=list)
    straight_movers: bool = False
    ignore: list[str] = field(default_factory=list)      # vendor rows to leave out
    render: RenderJob = field(default_factory=RenderJob)
    _stage: Stage | None = None
    _dark_fseq: Path | None = None

    @property
    def shadows(self) -> set[str]:
        return shadow_models(self.layout)

    def load_sequence(self, path: str | Path) -> None:
        pkg_dir = self.dir / "package"
        if pkg_dir.exists():
            shutil.rmtree(pkg_dir)
        self.package = open_package(path, pkg_dir)
        self.sequence = load_sequence(self.package.xsq)
        self.vendor = load_layout_file(self.package.vendor_layout) if self.package.vendor_layout else None
        self.mapping, self.choices, self.notes, self.ignore = {}, {}, [], []
        self._stage = None
        self._dark_fseq = None
        self.render = RenderJob()

    def run_automap(self, hints: Mapping | None = None) -> None:
        # Targets the user touched by hand are kept; earlier suggestions are worked out again.
        auto = {(t, c.source) for t, cs in self.choices.items() for c in cs}
        manual = {t: v for t, v in self.mapping.items() if any((t, s) not in auto for s in v)}
        if self.vendor is not None:
            mapping, choices = self._match(hints)
        else:                                       # a bare .xsq: names are all there is to go by
            result = automap(self.layout, self.sequence, None, hints)
            mapping, choices, self.notes = result.mapping, result.choices, []
        kept = {t: cs for t, cs in self.choices.items() if t in manual}
        self.choices = {**{t: cs for t, cs in choices.items() if t not in manual}, **kept}
        self.mapping = {**mapping, **manual}

    def _match(self, hints: Mapping | None) -> tuple[Mapping, dict[str, list[Choice]]]:
        """Full matching (matcher.py): both layouts, what the vendor sequenced, submodels and singers."""
        vendor_file = self.package.vendor_layout
        if not vendor_file.is_file():               # staging for a render moved it aside
            vendor_file = vendor_file.with_name(VENDOR_LAYOUT_COPY)
        options = {"ignore_sources": self.ignore, "rows": {t: v[0] for t, v in (hints or {}).items() if v}}
        if self.straight_movers:
            options["movers"] = "straight"
        plan, _, _ = matcher.make_plan(str(self.package.xsq), str(vendor_file), str(self.layout.show_dir / LAYOUT_FILE), options)
        place = {n: i for i, n in enumerate(matcher.draw_order(plan.rows, plan.t))}
        mapping: Mapping = {}
        choices: dict[str, list[Choice]] = {}
        for r in sorted(plan.rows, key=lambda r: (place[matcher.base(r["target"], plan.t)], r["target"])):
            mapping.setdefault(r["target"], []).append(r["source"])
            choices.setdefault(r["target"], []).append(Choice(r["source"], r["confidence"], r["why"], 0.0))
        self.notes = list(dict.fromkeys(plan.notes))
        return mapping, choices

    def set_mapping(self, mapping: Mapping) -> None:
        self.mapping = mapping
        self.choices = {t: [c for c in cs if c.source in mapping.get(t, [])] for t, cs in self.choices.items()}
        self.choices = {t: cs for t, cs in self.choices.items() if cs}

    def spread(self) -> set[str]:
        """Groups of the user fed by a single vendor model (xLights calls this "Convert Render Style")."""
        def single(source: str) -> bool:
            t = self.vendor.targets.get(source) or self.vendor.targets.get(source.rpartition("/")[0])
            return t is not None and not t.is_group
        if self.vendor is None:
            return set()
        return {t for t, v in self.mapping.items() if t in self.layout.targets and self.layout.targets[t].is_group
                and all(single(s) for s in v)}

    def reaching(self) -> dict[str, list[str]]:
        """User model -> mapped targets (itself or groups) that reach it."""
        out: dict[str, list[str]] = {m.name: [] for m in self.layout.models}
        for target in self.mapping:
            for leaf in self.layout.leaves_of(target):
                if leaf in out:
                    out[leaf].append(target)
        return out

    def _vendor_files(self) -> tuple[Path, Path] | None:
        pkg = self.package
        if pkg is None or pkg.vendor_layout is None:
            return None
        moved = pkg.root / VENDOR_LAYOUT_COPY       # staging puts the user's layout in its place
        return (moved if moved.is_file() else pkg.vendor_layout), pkg.root

    def start_render(self) -> None:
        if self.package is None:
            raise RuntimeError("Load a sequence first")
        if not self.mapping:
            raise RuntimeError("Nothing is mapped")
        if self.render.state in ("running", "checking"):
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
            faces = matcher.Layout(str(self.layout.show_dir / LAYOUT_FILE))
            mapping = {t: self.mapping[t] for t in matcher.settle(self.mapping, faces)}
            apply_mapping(self.package.xsq, mapping, xsq, self.layout.submodel_names(), faces, self.spread(),
                          self._vendor_files())
            job.xsq = xsq
            job.result = run_headless(xlights, self._stage, xsq, self.dir / "out")
            if not job.result.ok:
                job.state = "failed"
                return
            job.state = "checking"
            if self._dark_fseq is None:
                dark_xsq = self._stage.xsq_dir / f"{self.package.xsq.stem}_dark.xsq"
                apply_mapping(self.package.xsq, {}, dark_xsq)
                dark = run_headless(xlights, self._stage, dark_xsq, self.dir / "dark")
                self._dark_fseq = dark.fseq if dark.ok else None
            if self._dark_fseq is not None:
                job.lit = lit_models(xlights, self._stage.show_dir, self._dark_fseq, job.result.fseq)
            job.state = "done"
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
