import math
import xml.etree.ElementTree as ET

from seqmapper import shapes


def _lights(text):
    return shapes.lights(ET.fromstring(text))


def _box(pts):
    return [round(f(p[i] for p in pts), 1) for i in (0, 1) for f in (min, max)]


def test_line_matrix_and_custom():
    line = _lights('<model DisplayAs="Single Line" parm1="1" parm2="10" WorldPosX="5" WorldPosY="1" X2="0" Y2="100" Z2="0"/>')
    assert len(line) == 10 and _box(line) == [5, 5, 6, 96]
    old = _lights('<model DisplayAs="Horiz Matrix" parm1="4" parm2="10" parm3="1" ScaleX="2" ScaleY="3"/>')
    new = _lights('<model DisplayAs="Matrix" Vertical="false" NumStrings="4" NodesPerString="10" StrandsPerString="1" ScaleX="2" ScaleY="3"/>')
    assert old == new and _box(old) == [-9, 9, -4.5, 4.5]
    a = _lights('<model DisplayAs="Custom" CustomModel="1,;,2" parm1="2" parm2="2"/>')
    b = _lights('<model DisplayAs="Custom" CustomModelCompressed="1,0,0;2,1,1" CustomWidth="2" CustomHeight="2"/>')
    assert a == b == [(-0.5, 0.5, 0), (0.5, -0.5, 0)]


def test_tree_arch_star_and_icicles():
    tree = _lights('<model DisplayAs="Tree 180" parm1="16" parm2="50" parm3="1"/>')
    foot, top = ([p for p in tree if p[1] == f(q[1] for q in tree)] for f in (min, max))
    assert _box(foot)[1] > 5 * _box(top)[1] > 0                         # a cone, wide at the bottom
    arch = _lights('<model DisplayAs="Arches" parm1="1" parm2="25" parm3="1" X2="60" Y2="0" Z2="0" Height="1"/>')
    assert _box(arch) == [0, 60, 0, 30]
    star = _lights('<model DisplayAs="Star" parm1="1" parm2="50" parm3="5" LayerSizes="20,30"/>')
    assert len(star) == 50 and max(star, key=lambda p: p[1])[0] == 0     # one point straight up
    drops = _lights('<model DisplayAs="Icicles" parm1="1" parm2="50" DropPattern="5" X2="90" Y2="0" Z2="0" Height="-1"/>')
    assert _box(drops) == [0, 90, -40, 0]
    up = _lights('<model DisplayAs="Icicles" parm1="1" parm2="50" DropPattern="5" X2="90" Y2="0" Z2="0" Height="1" RotateX="180"/>')
    assert _box(up) == [0, 90, -40, 0]


def test_drawing_keeps_proportions_and_ignores_a_far_away_prop(tmp_path):
    f = tmp_path / "xlights_rgbeffects.xml"
    one = '<model name="{}" DisplayAs="Wreath" parm1="1" parm2="40" parm3="1" WorldPosX="{}" WorldPosY="{}"/>'
    f.write_text("<xrgb><models>" + "".join(one.format(f"W{i}", i * 100, i % 3 * 40) for i in range(40)) + one.format("Far", 90000, 0)
                 + '<model name="MH-1" DisplayAs="DmxMovingHead"/><model name="Pic" DisplayAs="Image"/></models></xrgb>')
    got = shapes.draw(f)
    by = {s["name"]: s for s in got["shapes"]}
    assert "Pic" not in by and by["MH-1"]["kind"] == "head" and by["W3"]["kind"] == "lights"
    xy = [tuple(map(float, p[:-2].split())) for p in by["W3"]["d"].split("M")[1:]]
    wide, high = (max(v) - min(v) for v in zip(*xy))
    assert math.isclose(wide, high, abs_tol=1.1) and wide > 5
