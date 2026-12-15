"""HTTP API used by the browser UI. Local-only: it reads and writes paths on this machine."""
from __future__ import annotations

from pathlib import Path

from fastapi import APIRouter, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel

from . import __version__
from .automap import suggest
from .config import find_xlights
from .remap import normalize_mapping
from .session import Session, SessionStore
from .xmap import read_xmap, write_xmap

router = APIRouter(prefix="/api")
store = SessionStore()


class ShowIn(BaseModel):
    show_dir: str


class PathIn(BaseModel):
    path: str


class MappingIn(BaseModel):
    mapping: dict[str, str | list[str]]


def _session(sid: str) -> Session:
    s = store.get(sid)
    if s is None:
        raise HTTPException(404, "No such session")
    return s


def _summary(s: Session) -> dict:
    seq = s.sequence
    job = s.render
    return {
        "id": s.id,
        "showDir": str(s.layout.show_dir),
        "targets": [
            {"name": t.name, "kind": t.kind, "isGroup": t.is_group, "members": t.members, "submodels": t.submodels}
            for t in s.layout.targets.values()
        ],
        "sequence": None if seq is None else {
            "file": str(s.package.source),
            "frameMs": seq.frame_ms,
            "durationS": seq.duration_s,
            "media": seq.media_file,
            "timingTracks": seq.timing_tracks,
            "sources": [{"name": x.name, "layers": x.layers, "effects": x.effects, "subRows": x.sub_rows} for x in seq.sources],
        },
        "mapping": s.mapping,
        "render": {
            "state": job.state,
            "error": job.error,
            "ok": job.result.ok if job.result else None,
            "seconds": round(job.result.seconds, 1) if job.result else None,
            "fseq": str(job.result.fseq) if job.result and job.result.fseq else None,
            "logTail": job.result.log[-4000:] if job.result else "",
        },
    }


@router.get("/health")
def health() -> dict:
    xl = find_xlights()
    return {"version": __version__, "xlights": str(xl) if xl else None}


@router.post("/sessions")
def create_session(body: ShowIn) -> dict:
    try:
        return _summary(store.create(body.show_dir))
    except FileNotFoundError as e:
        raise HTTPException(400, str(e))


@router.get("/sessions/{sid}")
def get_session(sid: str) -> dict:
    return _summary(_session(sid))


@router.post("/sessions/{sid}/sequence")
def load_sequence(sid: str, body: PathIn) -> dict:
    s = _session(sid)
    try:
        s.load_sequence(body.path)
    except (FileNotFoundError, ValueError) as e:
        raise HTTPException(400, str(e))
    return _summary(s)


@router.post("/sessions/{sid}/automap")
def automap(sid: str) -> dict:
    s = _session(sid)
    if s.sequence is None:
        raise HTTPException(400, "Load a sequence first")
    suggested = suggest(s.layout, s.sequence)
    s.mapping = {**suggested, **s.mapping}       # never overwrite what the user already chose
    return _summary(s)


@router.put("/sessions/{sid}/mapping")
def set_mapping(sid: str, body: MappingIn) -> dict:
    s = _session(sid)
    mapping = normalize_mapping(body.mapping)
    unknown = [t for t in mapping if t not in s.layout.targets]
    if unknown:
        raise HTTPException(400, f"Not in your layout: {unknown}")
    s.mapping = mapping
    return _summary(s)


@router.post("/sessions/{sid}/xmap/load")
def load_xmap(sid: str, body: PathIn) -> dict:
    s = _session(sid)
    try:
        loaded = read_xmap(body.path)
    except (OSError, ValueError) as e:
        raise HTTPException(400, str(e))
    known = {x.name for x in s.sequence.sources} if s.sequence else set()
    s.mapping.update({t: [x for x in v if x in known] for t, v in loaded.items() if t in s.layout.targets})
    s.mapping = {t: v for t, v in s.mapping.items() if v}
    return _summary(s)


@router.get("/sessions/{sid}/xmap")
def download_xmap(sid: str) -> FileResponse:
    s = _session(sid)
    path = s.dir / "mapping.xmap"
    write_xmap(s.mapping, path)
    return FileResponse(path, filename="mapping.xmap")


@router.post("/sessions/{sid}/render")
def render(sid: str) -> dict:
    s = _session(sid)
    try:
        s.start_render()
    except RuntimeError as e:
        raise HTTPException(400, str(e))
    return _summary(s)


@router.get("/sessions/{sid}/download/{kind}")
def download(sid: str, kind: str) -> FileResponse:
    s = _session(sid)
    job = s.render
    path: Path | None = None
    if kind == "fseq" and job.result and job.result.fseq:
        path = job.result.fseq
    elif kind == "xsq" and job.xsq:
        path = job.xsq
    if path is None or not path.is_file():
        raise HTTPException(404, "Nothing rendered yet")
    return FileResponse(path, filename=path.name)
