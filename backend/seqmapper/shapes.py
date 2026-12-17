"""Where the lights of every model sit, for drawing a layout front on.

Follows the placement rules of xLights' own model classes (src-core/models): the same render size, scale and rotation,
so a layout looks like the xLights preview seen straight from the front. Only positions matter here, not wiring order.
"""
from __future__ import annotations

import math
import re
import xml.etree.ElementTree as ET
from collections import Counter
from pathlib import Path

from .layout import _int, _num, node_count

Point3 = tuple[float, float, float]
TAU = 2 * math.pi
WIDTH = 1000                # drawing units across; the height follows the layout
TILT = math.radians(22)     # looking down a little, for a layout with depth: the yard is not drawn over the porch


def _custom(m: ET.Element) -> list[Point3]:
    cells: list[tuple[int, int, int]] = []              # row, column, layer
    packed = m.get("CustomModelCompressed")
    if packed:
        for cell in packed.split(";"):
            v = cell.split(",")
            if len(v) >= 3:
                cells.append((int(v[1]), int(v[2]), int(v[3]) if len(v) > 3 else 0))
    else:
        for k, layer in enumerate((m.get("CustomModel") or "").split("|")):
            for r, row in enumerate(layer.split(";")):
                cells += [(r, c, k) for c, v in enumerate(row.split(",")) if v.strip()]
    if not cells:
        return []
    w = _int(m, "CustomWidth", "parm2") or max(c for _, c, _ in cells) + 1
    h = _int(m, "CustomHeight", "parm1") or max(r for r, _, _ in cells) + 1
    return [(c - (w - 1) / 2, (h - 1) / 2 - r, float(-k)) for r, c, k in cells]


def _strands(m: ET.Element) -> tuple[int, int]:
    """(number of strands, lights per strand) of a matrix, tree or sphere."""
    strings = max(1, _int(m, "NumStrings", "parm1", default=1))
    per = max(1, _int(m, "NodesPerString", "parm2", default=1))
    folds = min(per, max(1, _int(m, "StrandsPerString", "parm3", default=1)))
    return strings * folds, max(1, per // folds)


def _matrix(m: ET.Element) -> list[Point3]:
    strands, long = _strands(m)
    upright = m.get("DisplayAs") == "Vert Matrix" or m.get("Vertical", "").lower() in ("true", "1")
    w, h = (strands, long) if upright else (long, strands)
    return [(x - (w - 1) / 2, y - (h - 1) / 2, 0.0) for x in range(w) for y in range(h)]


def _tree(m: ET.Element) -> list[Point3]:
    wide, high = _strands(m)
    kind = m.get("DisplayAs", "")
    style = _int(m, "TreeType")                         # 2026 files: 0 round, 1 flat, 2 ribbon
    flat, ribbon = "Flat" in kind or style == 1, "Ribbon" in kind or style == 2
    up = [y / (high - 1) if high > 1 else 0.5 for y in range(high)]
    if flat or ribbon:
        foot = 5.0 if ribbon else 4.0
        tall = high * 2.0
        out = []
        for x in range(wide):
            at = x + 0.5 - wide / 2
            lean = tall / math.hypot(tall, at * (foot - 0.9)) if ribbon else 1.0
            out += [(at * foot + at * (0.9 - foot) * u, tall * u * lean - tall / 2, 0.0) for u in up]
        return out
    said = re.search(r"\d+", kind)
    degrees = _num(m.get("TreeDegrees"), float(said[0]) if said else 360.0) or 360.0
    tall = high * 3.0
    foot = top = tall / 1.8 / 2
    ratio = _num(m.get("TreeBottomTopRatio"), 6.0)
    if ratio:
        top = foot / abs(ratio)
    if ratio < 0:
        foot, top = top, foot
    arc = math.radians(degrees)
    step = arc / (wide - 1 if degrees < 350 and wide > 1 else wide)
    start = -arc / 2 + math.radians(_num(m.get("TreeRotation"), 3.0))
    turns = _num(m.get("TreeSpiralRotations")) * TAU
    out = []
    for x in range(wide):
        for u in up:
            a, r = start + x * step + turns * u, foot + (top - foot) * u
            out.append((r * math.sin(a), tall * u - tall / 2, r * math.cos(a)))
    return out


def _sphere(m: ET.Element) -> list[Point3]:
    wide, high = _strands(m)
    r = max(wide, high) / 2
    low, top = _num(m.get("StartLatitude"), -86.0), _num(m.get("EndLatitude"), 86.0)
    round_ = math.radians(_num(m.get("Degrees"), 360.0) or 360.0)
    out = []
    for y in range(high):
        lat = math.radians(low + (top - low) * y / (high - 1) if high > 1 else (low + top) / 2)
        for x in range(wide):
            a = (x + 0.5) / wide * round_ - round_ / 2
            out.append((r * math.cos(lat) * math.sin(a), r * math.sin(lat), r * math.cos(lat) * math.cos(a)))
    return out


def _layers(m: ET.Element, total: int) -> list[int]:
    """Lights per ring, outermost first."""
    sizes = [int(x) for x in (m.get("LayerSizes") or "").split(",") if x.strip().isdigit() and int(x) > 0]
    return sorted(sizes, reverse=True) or [total]


def _star(m: ET.Element) -> list[Point3]:
    points = max(2, _int(m, "StarPoints", "parm3", default=5))
    ratio = _num(m.get("starRatio"), 2.618034) or 2.618034
    sizes = _layers(m, max(1, node_count(m)))
    middle = _num(m.get("starCenterPercent"), -1.0)
    middle = 100 / len(sizes) if middle < 0 else middle
    r = max(sizes) / 2
    step = r * (100 - middle) / 100 / (len(sizes) - 1) if len(sizes) > 1 else 0.0
    out: list[Point3] = []
    for n in sizes:
        corner = [((r if k % 2 == 0 else r / ratio) * math.sin(k * math.pi / points),
                   (r if k % 2 == 0 else r / ratio) * math.cos(k * math.pi / points)) for k in range(2 * points + 1)]
        for i in range(n):
            k, f = divmod(i * 2 * points / n, 1)
            (x1, y1), (x2, y2) = corner[int(k)], corner[int(k) + 1]
            out.append((x1 + (x2 - x1) * f, y1 + (y2 - y1) * f, 0.0))
        r -= step
    return out


def _circle(m: ET.Element) -> list[Point3]:
    sizes = _layers(m, max(1, node_count(m)))
    far = max(sizes) / 2
    near = far * _num(m.get("circleCenterPercent") or m.get("CenterPercent") or m.get("parm3")) / 100
    out: list[Point3] = []
    for i, n in enumerate(sizes):
        r = far if len(sizes) == 1 else near + (far - near) * (1 - i / (len(sizes) - 1))
        out += [(r * math.sin(TAU * k / n), r * math.cos(TAU * k / n), 0.0) for k in range(n)]
    return out


def _wreath(m: ET.Element) -> list[Point3]:
    n = max(1, node_count(m))
    return [(n / 2 * math.sin(TAU * k / n), n / 2 * math.cos(TAU * k / n), 0.0) for k in range(n)]


def _spinner(m: ET.Element) -> list[Point3]:
    arms = max(1, _int(m, "NumStrings", "parm1", default=1) * _int(m, "ArmsPerString", "parm3", default=1))
    per = max(1, _int(m, "NodesPerArm", "parm2", default=1))
    hollow = _num(m.get("Hollow"), 20.0) / 100 * per
    arc = math.radians(_num(m.get("Arc"), 360.0) or 360.0)
    return [((hollow + i) * math.sin(arc * a / arms), (hollow + i) * math.cos(arc * a / arms), 0.0)
            for a in range(arms) for i in range(per)]


def _window(m: ET.Element) -> list[Point3]:
    top, side, bottom = _int(m, "TopNodes", "parm1"), _int(m, "SideNodes", "parm2"), _int(m, "BottomNodes", "parm3")
    w, h = max(top, bottom) + 2, max(1, side)
    out = [(s * w / 2, y - (h - 1) / 2, 0.0) for s in (-1, 1) for y in range(side)]
    for n, y in ((top, (h - 1) / 2), (bottom, -(h - 1) / 2)):
        out += [((i + 1) * w / (n + 1) - w / 2, y, 0.0) for i in range(n)]
    return out


def _cube(m: ET.Element) -> list[Point3]:
    w, h, d = (max(1, _int(m, a, b, default=1)) for a, b in
               (("CubeWidth", "parm1"), ("CubeHeight", "parm2"), ("CubeDepth", "parm3")))
    return [(x - (w - 1) / 2, y - (h - 1) / 2, z - (d - 1) / 2) for x in range(w) for y in range(h) for z in range(d)]


def _arches(m: ET.Element) -> tuple[list[Point3], float]:
    per = max(1, _int(m, "NodesPerArch", "parm2", default=1))
    layers = [int(x) for x in (m.get("LayerSizes") or "").split(",") if x.strip().isdigit() and int(x) > 0]
    many = 1 if layers else max(1, _int(m, "NumArches", "parm1", default=1))
    rings = sorted(layers, reverse=True) or [per]
    each = rings[0] * max(1, _int(m, "LightsPerNode", "parm3", default=1))
    arc = math.radians(_num(m.get("Arc"), 180.0) or 180.0)
    height, lean = _num(m.get("Height"), 1.0) or 1.0, math.radians(_num(m.get("Angle")))
    gap, hollow = _num(m.get("Gap") or m.get("arches_gap")), _num(m.get("Hollow"), 70.0) / 100
    wide, floor = 2 * each * math.sin(arc / 2), each * math.cos(arc / 2)
    out: list[Point3] = []
    for a in range(many):
        for i, n in enumerate(rings):
            size = 1 - (1 - hollow) * i / (len(rings) - 1) if len(rings) > 1 else 1.0
            for k in range(n):
                t = -arc / 2 + arc * (k / (n - 1) if n > 1 else 0.5)
                x, y = each * math.sin(t) * size, (each * math.cos(t) - floor) * height * size
                out.append((a * (wide + gap) + wide / 2 + x * math.cos(lean) - y * math.sin(lean),
                            x * math.sin(lean) + y * math.cos(lean), 0.0))
    return out, many * wide + (many - 1) * gap


def _drops(m: ET.Element) -> tuple[list[Point3], float]:
    pattern = [int(x) for x in re.findall(r"\d+", m.get("DropPattern") or "") if int(x) > 0] or [3, 4, 5, 4]
    height, out, x = _num(m.get("Height"), 1.0) or 1.0, [], -1
    for _ in range(max(1, _int(m, "NumStrings", "parm1", default=1))):
        left, drop = _int(m, "NodesPerString", "parm2"), 0
        while left > 0:
            x += 1
            n = min(left, pattern[drop % len(pattern)])
            out += [(float(x), y * height, 0.0) for y in range(n)]
            left, drop = left - n, drop + 1
    return out, max(1, x)


def _along(m: ET.Element, n: int) -> list[Point3]:
    """Lights spread evenly along a poly line, in the units of its points."""
    try:
        v = [float(q) for q in (m.get("PointData") or "").split(",")]
    except ValueError:
        return []
    pts = list(zip(v[::3], v[1::3], v[2::3]))
    size = [_num(m.get("Scale" + a), 1.0) for a in "XYZ"]
    legs = [math.dist([a * s for a, s in zip(p, size)], [b * s for b, s in zip(q, size)]) for p, q in zip(pts, pts[1:])]
    if not legs or not sum(legs):
        return pts[:1]
    counts = [_int(m, f"Seg{i + 1}") for i in range(len(legs))]
    if sum(counts) != n:
        counts = [max(1, round(n * length / sum(legs))) for length in legs]
    return [tuple(a + (b - a) * (i + 0.5) / c for a, b in zip(p, q))       # type: ignore[misc]
            for p, q, c in zip(pts, pts[1:], counts) for i in range(c)]


_BOXED = {"Custom": _custom, "Matrix": _matrix, "Horiz Matrix": _matrix, "Vert Matrix": _matrix, "Sphere": _sphere,
          "Star": _star, "Circle": _circle, "Wreath": _wreath, "Window Frame": _window, "Cube": _cube, "Spinner": _spinner}


def _turn(p: Point3, rx: float, ry: float, rz: float) -> Point3:
    x, y, z = p
    y, z = y * math.cos(rx) - z * math.sin(rx), y * math.sin(rx) + z * math.cos(rx)
    x, z = x * math.cos(ry) + z * math.sin(ry), z * math.cos(ry) - x * math.sin(ry)
    return x * math.cos(rz) - y * math.sin(rz), x * math.sin(rz) + y * math.cos(rz), z


def lights(m: ET.Element) -> list[Point3]:
    """World position of every light of a model; a single point when the type has no shape of its own."""
    kind = m.get("DisplayAs", "")
    home = tuple(_num(m.get("WorldPos" + a)) for a in "XYZ")
    angles = [math.radians(_num(m.get("Rotate" + a))) for a in "XYZ"]
    n = node_count(m)
    if m.get("X2") is not None and kind != "Poly Line":                    # stretched between two points
        end = tuple(_num(m.get(a + "2")) for a in "XYZ")
        length = math.hypot(*end)
        if kind == "Arches":
            pts, wide = _arches(m)
        elif kind == "Icicles":
            pts, wide = _drops(m)
        elif kind == "Candy Canes":
            canes = max(1, _int(m, "NumCanes", "parm1", default=1))
            stick = [(0.0, i * 0.25, 0.0) for i in range(13)] + [(0.5 - 0.5 * math.cos(a / 6 * math.pi), 3 + 0.5 * math.sin(a / 6 * math.pi), 0.0) for a in range(7)]
            pts, wide = [(c * 1.6 + x, y, z) for c in range(canes) for x, y, z in stick], max(1.0, 1.6 * canes - 0.6)
        else:
            count = max(1, n)
            pts, wide = [(float(i) + 0.5, 0.0, 0.0) for i in range(count)], count
        if not length:
            return [home]                                                  # type: ignore[list-item]
        flip = -1 if end[0] < 0 and kind != "Single Line" else 1            # drawn right to left: still stands upright
        ax = [e / length for e in end]
        level = math.hypot(ax[0], ax[2])
        up = (-ax[0] * ax[1] / level, level, -ax[2] * ax[1] / level) if level > 1e-6 else (-1.0, 0.0, 0.0)
        scale = length / wide
        out = []
        for x, y, z in pts:
            y, _ = y * math.cos(angles[0]) - z * math.sin(angles[0]), z
            at = x if flip == 1 else wide - x if kind != "Arches" else x
            out.append(tuple(h + a * at * scale + u * y * scale for h, a, u in zip(home, ax, up)))
        return out                                                         # type: ignore[return-value]
    if kind == "Poly Line":
        pts = _along(m, max(1, n))
    elif kind.startswith("Tree"):
        pts = _tree(m)
    elif kind in _BOXED:
        pts = _BOXED[kind](m)
    else:
        return [home]                                                      # type: ignore[list-item]
    size = [_num(m.get("Scale" + a), 1.0) for a in "XYZ"]
    out = [_turn((x * size[0], y * size[1], z * size[2]), *angles) for x, y, z in pts]
    return [(x + home[0], y + home[1], z + home[2]) for x, y, z in out] or [home]     # type: ignore[list-item]


def _frame(boxes: list[tuple[float, float, float, float]]) -> tuple[float, float, float, float]:
    """The part of the world to show: every prop, but not one parked far away from the rest."""
    def span(lows: list[float], highs: list[float]) -> tuple[float, float]:
        mids = sorted((a + b) / 2 for a, b in zip(lows, highs))
        a, b = mids[int(0.03 * (len(mids) - 1))], mids[math.ceil(0.97 * (len(mids) - 1))]
        room = 0.35 * (b - a) + 1
        keep = [(lo, hi) for lo, hi in zip(lows, highs) if a - room <= (lo + hi) / 2 <= b + room]
        return min(lo for lo, _ in keep), max(hi for _, hi in keep)
    x0, x1 = span([b[0] for b in boxes], [b[2] for b in boxes])
    y0, y1 = span([b[1] for b in boxes], [b[3] for b in boxes])
    return x0, y0, x1, y1


def draw(path: str | Path) -> dict:
    """{"width", "height", "shapes": [{"name", "d", "kind"}]}, farthest prop first, ready for one SVG path per prop."""
    root = ET.parse(path).getroot()
    box = root.find("models")
    found = []
    for m in box.findall("model") if box is not None else []:
        if not m.get("name") or m.get("DisplayAs") == "Image" or m.get("Active") == "0":
            continue
        try:
            found.append((m, lights(m)))
        except (ValueError, ZeroDivisionError, OverflowError):              # a broken model still gets its place
            found.append((m, [(_num(m.get("WorldPosX")), _num(m.get("WorldPosY")), 0.0)]))
    if not found:
        return {"width": WIDTH, "height": WIDTH // 2, "shapes": []}
    main = Counter(m.get("LayoutGroup") for m, _ in found).most_common(1)[0][0]      # others are not on the main preview
    mids = [[sorted(p[i] for p in q)[len(q) // 2] for _, q in found] for i in (0, 2)]
    spread, depth = (sorted(v)[int(0.95 * (len(v) - 1))] - sorted(v)[int(0.05 * (len(v) - 1))] for v in mids)
    far = [sum(p[2] for p in q) / len(q) for _, q in found]
    if depth > 0.25 * spread:
        found = [(m, [(x, y * math.cos(TILT) - z * math.sin(TILT), z) for x, y, z in q]) for m, q in found]
    x0, y0, x1, y1 = _frame([(min(p[0] for p in q), min(p[1] for p in q), max(p[0] for p in q), max(p[1] for p in q))
                             for m, q in found if m.get("LayoutGroup") == main])
    pad = 14
    scale = min((WIDTH - 2 * pad) / max(1e-6, x1 - x0), (WIDTH * 0.75 - 2 * pad) / max(1e-6, y1 - y0))
    height = round(max(220, (y1 - y0) * scale + 2 * pad))
    left = (WIDTH - (x1 - x0) * scale) / 2
    shapes = []
    for _, (m, pts) in sorted(zip(far, found), key=lambda f: f[0]):
        at = [(left + (x - x0) * scale, height - pad - (y - y0) * scale) for x, y, _ in pts]
        if m.get("DisplayAs", "").startswith("Dmx") and "Flood" not in m.get("DisplayAs", ""):
            x, y = at[0]
            kind, d = "head", f"M{x:.1f} {y - 5:.1f}l7 15h-14z"
        else:
            kind = "bulb" if node_count(m) <= 4 else "lights"
            spots = dict.fromkeys((round(x * 2) / 2, round(y * 2) / 2) for x, y in (at[:1] if kind == "bulb" else at))
            d = "".join(f"M{x:g} {y:g}h0" for x, y in spots)
        shapes.append({"name": m.get("name"), "d": d, "kind": kind})
    return {"width": WIDTH, "height": height, "shapes": shapes}
