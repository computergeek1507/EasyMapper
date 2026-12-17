"""Suggest a mapping from vendor rows to the user's models and groups.

Order of evidence, strongest first:
  1. hints (a loaded .xmap) and the user's model aliases (xLights' own record of past mappings)
  2. identical names
  3. prop category (arch, tree, mega tree, matrix, ...) from both layouts, then name tokens,
     size and position

Phases:
  1. hints, aliases, identical names
  2. vendor groups -> user groups; a category group is only taken if it reaches models
     nothing has reached yet, whole-show groups pair one to one
  3. vendor model families (the vendor group a model belongs to, e.g. "Trees" = Tree 1-3)
     are spread left to right over the user's best-matching family (e.g. Group - Flat Trees);
     models without a family get the best single match of their category
  4. user models nothing reaches get the closest remaining match, low confidence
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field

from .layout import Layout, Target, classify
from .remap import Mapping
from .sequence import SequenceInfo

HIGH, MEDIUM, LOW = "high", "medium", "low"

_COMPATIBLE = [
    {"line", "icicle", "window"},
    {"tree", "megatree"},
    {"star", "megastar"},
    {"snowflake", "spinner", "star"},
    {"pole", "matrix"},
    {"wreath", "spinner"},
]
_SKIP_CATEGORIES = {"image", "dmx"}

_SYNONYMS = {
    "floodlight": "flood", "floodlights": "flood", "floods": "flood", "wash": "flood",
    "candy": "cane", "canes": "cane", "candycane": "cane",
    "flake": "snowflake", "flakes": "snowflake", "snowflakes": "snowflake",
    "arches": "arch", "megatree": "mega", "topper": "star",
    "everything": "all", "whole": "all", "entire": "all",
    "horizontals": "horizontal", "verticals": "vertical", "lines": "line",
    "matrices": "matrix", "matrixes": "matrix",
}
_NOISE = {"group", "grp", "the", "of", "and", "model", "models", "props", "prop"}
_NEGATION = re.compile(r"\b(no|not|without|minus|except|excl)\b", re.I)


def _key(name: str) -> str:
    return re.sub(r"[^a-z0-9]", "", name.lower())


def _tokens(name: str) -> tuple[set[str], set[str]]:
    """(words, numbers) with camelCase split, synonyms and simple plurals folded.

    Words after a negation ("No Icicles", "Minus Mega") are dropped: they name what the
    group leaves out.
    """
    name = _NEGATION.split(name, maxsplit=1)[0]
    name = re.sub(r"([a-z])([A-Z])", r"\1 \2", name)
    parts = re.findall(r"[a-z]+|\d+", name.lower())
    words, numbers = set(), set()
    for p in parts:
        if p.isdigit():
            numbers.add(str(int(p)))
            continue
        p = _SYNONYMS.get(p, p)
        if len(p) > 3 and p.endswith("s") and not p.endswith("ss"):
            p = p[:-1]
        p = _SYNONYMS.get(p, p)
        if p not in _NOISE:
            words.add(p)
    return words, numbers


def _jaccard(a: set[str], b: set[str]) -> float:
    return len(a & b) / len(a | b) if a and b else 0.0


@dataclass
class Prop:
    """One side of a candidate pair, with positions normalised to 0..1 within its own layout."""
    name: str
    is_group: bool
    category: str
    nodes: int
    nx: float
    ny: float
    share: float                   # fraction of the layout's models this reaches
    words: set[str]
    numbers: set[str]


@dataclass
class Choice:
    source: str
    confidence: str
    reason: str
    score: float


@dataclass
class AutoMapResult:
    mapping: Mapping
    choices: dict[str, list[Choice]]
    unused_sources: list[str]
    uncovered: list[str]           # user models no mapping reaches
    covered: dict[str, list[str]] = field(default_factory=dict)   # user model -> mapped targets reaching it
    shadows: list[str] = field(default_factory=list)


def _normaliser(layout: Layout):
    models = [m for m in layout.models if m.category not in _SKIP_CATEGORIES]
    xs = sorted(m.x for m in models) or [0.0]
    ys = sorted(m.y for m in models) or [0.0]

    def pct(vals: list[float], q: float) -> float:
        return vals[min(len(vals) - 1, max(0, int(q * (len(vals) - 1))))]

    x0, x1 = pct(xs, 0.02), pct(xs, 0.98)
    y0, y1 = pct(ys, 0.02), pct(ys, 0.98)

    def norm(x: float, y: float) -> tuple[float, float]:
        nx = (x - x0) / (x1 - x0) if x1 > x0 else 0.5
        ny = (y - y0) / (y1 - y0) if y1 > y0 else 0.5
        return min(1.0, max(0.0, nx)), min(1.0, max(0.0, ny))

    return norm, max(1, len(models))


def _prop(t: Target | None, name: str, norm, total: int, layout: Layout | None) -> Prop:
    words, numbers = _tokens(name)
    if t is None:
        guess_group = bool(re.search(r"\b(group|all|everything)\b", name.lower())) or name.endswith("s")
        return Prop(name, guess_group, classify("", name, 0), 0, 0.5, 0.5, 0.0, words, numbers)
    nx, ny = norm(t.x, t.y)
    leaves = len(layout.leaves_of(t.name)) if layout else 1
    return Prop(name, t.is_group, t.category, t.nodes, nx, ny, leaves / total, words, numbers)


def _compatible(a: str, b: str) -> bool:
    return a == b or any(a in s and b in s for s in _COMPATIBLE)


def _category_score(a: str, b: str) -> float:
    if a == b:
        return 0.15 if a in ("mixed", "other") else 0.45
    if _compatible(a, b):
        return 0.2
    if "other" in (a, b) or "mixed" in (a, b):
        return 0.0
    return -0.4


def score(s: Prop, t: Prop) -> float:
    v = _category_score(s.category, t.category)
    v += 0.3 * _jaccard(s.words, t.words)
    if not s.is_group and not t.is_group and s.numbers and s.numbers == t.numbers:
        v += 0.05
    v += 0.1 if s.is_group == t.is_group else -0.15
    if s.is_group and t.is_group:
        v += 0.15 * (1 - abs(s.share - t.share))
    elif s.nodes and t.nodes:
        v += 0.1 * min(s.nodes, t.nodes) / max(s.nodes, t.nodes)
    dist = ((s.nx - t.nx) ** 2 + (s.ny - t.ny) ** 2) ** 0.5
    v += 0.1 * (1 - min(1.0, dist * 2))
    return v


def shadow_models(layout: Layout) -> set[str]:
    """Models to leave alone: inactive ones, and those on another model's channels ('@Model:1' with the same size,
    or the same start)."""
    out: set[str] = {m.name for m in layout.models if not m.active}
    seen: dict[tuple[str, int], str] = {}
    for m in layout.models:
        start = m.start.strip()
        if not start or not m.active:
            continue
        ref = re.fullmatch(r"@(.+):1", start)
        if ref and ref.group(1) in layout.targets and layout.targets[ref.group(1)].nodes == m.nodes:
            out.add(m.name)
            continue
        k = (start, m.nodes)
        if k in seen:
            out.add(m.name)
        else:
            seen[k] = m.name
    return out


def _spread(sources: list[str], targets: list[str]) -> list[tuple[str, str]]:
    """Pair targets with sources in order, spreading the shorter list evenly over the longer."""
    if not sources or not targets:
        return []
    if len(targets) == 1:
        return [(targets[0], sources[len(sources) // 2])]
    return [(t, sources[round(i * (len(sources) - 1) / (len(targets) - 1))]) for i, t in enumerate(targets)]


def automap(
    layout: Layout,
    seq: SequenceInfo,
    vendor: Layout | None = None,
    hints: Mapping | None = None,
) -> AutoMapResult:
    unorm, utotal = _normaliser(layout)
    vnorm, vtotal = _normaliser(vendor) if vendor else ((lambda x, y: (0.5, 0.5)), 1)

    sources = [s.name for s in seq.sources]
    sprops = {s: _prop(vendor.targets.get(s) if vendor else None, s, vnorm, vtotal, vendor) for s in sources}
    shadows = shadow_models(layout)
    targets = {
        n: t for n, t in layout.targets.items()
        if t.category not in _SKIP_CATEGORIES and n not in shadows and (not t.is_group or t.leaves)
    }
    tprops = {n: _prop(t, n, unorm, utotal, layout) for n, t in targets.items()}

    mapping: Mapping = {}
    choices: dict[str, list[Choice]] = {}
    reached: set[str] = set()          # user models reached by a category group or a direct mapping

    def take(target: str, source: str, conf: str, reason: str, sc: float) -> None:
        mapping.setdefault(target, [])
        if source in mapping[target]:
            return
        mapping[target].append(source)
        choices.setdefault(target, []).append(Choice(source, conf, reason, round(sc, 3)))
        t = layout.targets[target]
        if not t.is_group:
            reached.add(target)
        elif tprops.get(target) is None or tprops[target].category != "mixed":
            reached.update(t.leaves)

    # 1. Hints and aliases, then identical names.
    source_by_lower = {s.lower(): s for s in sources}
    source_by_key = {_key(s): s for s in sources}
    for name, t in layout.targets.items():
        if hints and name in hints:
            for s in hints[name]:
                if s in sprops:
                    take(name, s, HIGH, "from mapping file", 1.0)
            if name in mapping:
                continue
        if name in shadows:
            continue
        for alias in t.aliases:
            s = source_by_lower.get(alias)
            if s:
                take(name, s, HIGH, f"your alias '{alias}'", 1.0)
        if name in mapping:
            continue
        s = source_by_lower.get(name.lower()) or source_by_key.get(_key(name))
        if s:
            take(name, s, HIGH, "same name", 0.97)

    # 2. Groups to groups.
    group_sources = [s for s in sources if sprops[s].is_group]
    group_targets = [n for n in targets if layout.targets[n].is_group and n not in mapping]
    pairs = sorted(
        ((score(sprops[s], tprops[t]), s, t) for s in group_sources for t in group_targets),
        reverse=True,
    )
    mixed_used = {s for v in mapping.values() for s in v if sprops[s].category == "mixed"}
    for sc, s, t in pairs:
        if sc < 0.45 or t in mapping:
            continue
        if tprops[t].category == "mixed" or sprops[s].category == "mixed":
            # Whole-show style groups: one to one, best score wins.
            if s in mixed_used:
                continue
            mixed_used.add(s)
            take(t, s, MEDIUM if sc >= 0.6 else LOW, "similar mixed group", sc)
            continue
        if sprops[s].category != tprops[t].category:
            continue
        if not (sprops[s].words & tprops[t].words) and sc < 0.75:
            continue
        leaves = layout.targets[t].leaves
        new = [m for m in leaves if m not in reached]
        if len(new) < 0.5 * len(leaves):
            continue
        take(t, s, MEDIUM if sc >= 0.7 else LOW, f"{sprops[s].category} group", sc)

    # 3. Model families.
    directly = {n for n in mapping if not layout.targets[n].is_group}
    families: dict[str, list[str]] = {}        # family name -> vendor model sources
    for s in sources:
        p = sprops[s]
        if p.is_group or p.category == "other":
            continue
        fam = None
        if vendor:
            # Prefer a group the vendor actually sequenced, then the tightest one.
            pure = [g for g in vendor.groups if s in g.leaves and g.category == p.category and len(g.leaves) >= 2]
            if pure:
                fam = min(pure, key=lambda g: (g.name not in sprops, len(g.leaves))).name
        families.setdefault(fam or f"*{p.category}", []).append(s)

    user_families = [g for g in layout.groups if g.leaves and g.category not in ("mixed", "other")]
    for fam, members in families.items():
        cat = sprops[members[0]].category
        members.sort(key=lambda s: sprops[s].nx)
        open_models = lambda names: sorted(  # noqa: E731
            (n for n in names if n in tprops and n not in directly),
            key=lambda n: tprops[n].nx,
        )
        best, best_sc = None, 0.0
        if not fam.startswith("*"):
            fwords = _tokens(fam)[0]
            vleaves = vendor.targets[fam].leaves
            vcount = len(vleaves)
            vnodes = sum(vendor.targets[m].nodes for m in vleaves) / max(1, vcount)
            for g in user_families:
                if not _compatible(g.category, cat) or not open_models(g.leaves):
                    continue
                member_sim = sum(
                    max(_jaccard(tprops[m].words, sprops[s].words) for s in members)
                    for m in g.leaves if m in tprops
                ) / max(1, len(g.leaves))
                unodes = g.nodes / max(1, len(g.leaves))
                sc = (0.3 * _jaccard(fwords, _tokens(g.name)[0])
                      + 0.35 * min(vcount, len(g.leaves)) / max(vcount, len(g.leaves))
                      + 0.3 * member_sim
                      + 0.15 * (min(vnodes, unodes) / max(vnodes, unodes) if vnodes and unodes else 0)
                      + (0.2 if g.category == cat else 0.0))
                if sc > best_sc:
                    best, best_sc = g, sc
        if best is not None and best_sc >= 0.45:
            for u, s in _spread(members, open_models(best.leaves)):
                take(u, s, MEDIUM if best_sc >= 0.6 else LOW,
                     f"{fam} spread over {best.name}, left to right", score(sprops[s], tprops[u]))
                directly.add(u)
            continue
        # No family to spread over: each vendor model takes its single best open model.
        for s in members:
            cands = [(score(sprops[s], tprops[n]), n) for n in open_models(tprops)
                     if not tprops[n].is_group and _compatible(tprops[n].category, cat)]
            if cands:
                sc, n = max(cands)
                if sc >= 0.55:
                    take(n, s, MEDIUM if sc >= 0.75 else LOW, f"best {cat} match", sc)
                    directly.add(n)

    # 4. Anything still dark: closest compatible match, low confidence.
    def reaching(model: str) -> list[str]:
        return [t for t in mapping if model in layout.leaves_of(t)]

    for n, p in tprops.items():
        if p.is_group or reaching(n):
            continue
        cands = [(score(sprops[s], p), s) for s in sources if _compatible(sprops[s].category, p.category)]
        # A strong name match counts even across categories ("Bulb Red" / "Singing bulb Red (Left)").
        cands += [(0.5 + 0.3 * _jaccard(sprops[s].words, p.words), s) for s in sources
                  if not sprops[s].is_group and _jaccard(sprops[s].words, p.words) >= 0.5]
        if cands:
            sc, s = max(cands)
            if sc >= (0.45 if sprops[s].category == p.category else 0.5):
                take(n, s, LOW, f"closest match ({sprops[s].category})", sc)

    used = {s for v in mapping.values() for s in v}
    covered = {m.name: reaching(m.name) for m in layout.models if m.name in tprops}
    return AutoMapResult(
        mapping=mapping,
        choices=choices,
        unused_sources=[s for s in sources if s not in used],
        uncovered=sorted(n for n, r in covered.items() if not r),
        covered=covered,
        shadows=sorted(shadows),
    )


def suggest(layout: Layout, seq: SequenceInfo, hints: Mapping | None = None) -> Mapping:
    """Mapping only, without a vendor layout."""
    return automap(layout, seq, None, hints).mapping
