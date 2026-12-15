"""Auto map with a vendor layout: aliases, categories, families, shadows, negation."""
from pathlib import Path

from seqmapper.automap import _tokens, automap, shadow_models
from seqmapper.layout import classify, load_layout_file, node_count
from seqmapper.sequence import SequenceInfo, SourceElement

USER = """<?xml version="1.0" encoding="UTF-8"?>
<xrgb><models>
  <model name="AA Mega Tree" DisplayAs="Tree 360" NumStrings="16" NodesPerString="100" WorldPosX="0" WorldPosY="50" StartChannel="!C:1">
    <Aliases><alias name="mega tree"/></Aliases></model>
  <model name="Matrix - 1L" DisplayAs="Matrix" NumStrings="2" NodesPerString="768" WorldPosX="-50" WorldPosY="60" StartChannel="!C:5000"/>
  <model name="Matrix - 1L-Virtual" DisplayAs="Matrix" NumStrings="2" NodesPerString="768" WorldPosX="-50" WorldPosY="60" StartChannel="@Matrix - 1L:1"/>
  <model name="FlatTree-1" DisplayAs="Tree Flat" NumStrings="1" NodesPerString="100" WorldPosX="-90" WorldPosY="0" StartChannel="!C:9000"/>
  <model name="FlatTree-2" DisplayAs="Tree Flat" NumStrings="1" NodesPerString="100" WorldPosX="-60" WorldPosY="0" StartChannel="!C:9300"/>
  <model name="FlatTree-3" DisplayAs="Tree Flat" NumStrings="1" NodesPerString="100" WorldPosX="60" WorldPosY="0" StartChannel="!C:9600"/>
  <model name="FlatTree-4" DisplayAs="Tree Flat" NumStrings="1" NodesPerString="100" WorldPosX="90" WorldPosY="0" StartChannel="!C:9900"/>
  <model name="Arch-1" DisplayAs="Arches" NumArches="1" NodesPerArch="50" WorldPosX="-30" WorldPosY="0" X2="20" Y2="0" StartChannel="!C:10200"/>
  <model name="Arch-2" DisplayAs="Arches" NumArches="1" NodesPerArch="50" WorldPosX="10" WorldPosY="0" X2="20" Y2="0" StartChannel="!C:10400"/>
  <model name="Eaves" DisplayAs="Single Line" NumStrings="1" NodesPerString="300" WorldPosX="-100" WorldPosY="80" X2="200" Y2="0" StartChannel="!C:11000"/>
  <model name="Icicles Single String" DisplayAs="Single Line" NumStrings="1" NodesPerString="150" WorldPosX="-100" WorldPosY="70" StartChannel="!C:12000"/>
  <model name="Cane-1" DisplayAs="Custom" CustomModelCompressed="1,0,0;2,0,1;3,0,2" WorldPosX="0" WorldPosY="0" StartChannel="!C:13000"/>
</models><modelGroups>
  <modelGroup name="Group - Flat Trees" models="FlatTree-1,FlatTree-2,FlatTree-3,FlatTree-4"/>
  <modelGroup name="Group - Arches" models="Arch-1,Arch-2"/>
  <modelGroup name="Group - Outline No Icicles" models="Eaves"/>
  <modelGroup name="01 Everything" models="Group - Flat Trees,Group - Arches,AA Mega Tree,Matrix - 1L,Eaves,Cane-1"/>
</modelGroups></xrgb>
"""

VENDOR = """<?xml version="1.0" encoding="UTF-8"?>
<xrgb><models>
  <model name="Mega Tree" DisplayAs="Tree 180" parm1="2" parm2="750" WorldPosX="0" WorldPosY="500"/>
  <model name="Tree 1" DisplayAs="Tree 180" parm1="1" parm2="80" WorldPosX="-800" WorldPosY="300"/>
  <model name="Tree 2" DisplayAs="Tree 180" parm1="1" parm2="80" WorldPosX="800" WorldPosY="300"/>
  <model name="Arch 1" DisplayAs="Arches" parm1="1" parm2="50" WorldPosX="-100" WorldPosY="0"/>
  <model name="Arch 2" DisplayAs="Arches" parm1="1" parm2="50" WorldPosX="100" WorldPosY="0"/>
  <model name="01 Icicles 1" DisplayAs="Single Line" parm1="1" parm2="200" WorldPosX="0" WorldPosY="900"/>
  <model name="Cane 1" DisplayAs="Custom" parm1="3" parm2="3" CustomModel="1,,;2,,;3,," WorldPosX="0" WorldPosY="0"/>
</models><modelGroups>
  <modelGroup name="Trees" models="Tree 1,Tree 2"/>
  <modelGroup name="Arches" models="Arch 1,Arch 2"/>
  <modelGroup name="Icicles" models="01 Icicles 1"/>
  <modelGroup name="All" models="Mega Tree,Trees,Arches,Icicles,Cane 1"/>
</modelGroups></xrgb>
"""


def _layouts(tmp_path: Path):
    (tmp_path / "u.xml").write_text(USER, encoding="utf-8")
    (tmp_path / "v.xml").write_text(VENDOR, encoding="utf-8")
    return load_layout_file(tmp_path / "u.xml"), load_layout_file(tmp_path / "v.xml")


def _seq(*names: str) -> SequenceInfo:
    return SequenceInfo(Path("x.xsq"), "", 25, 10.0, [SourceElement(n, 1, 5) for n in names], [])


def test_node_counts_both_formats(tmp_path):
    user, vendor = _layouts(tmp_path)
    assert user.targets["AA Mega Tree"].nodes == 1600
    assert user.targets["Cane-1"].nodes == 3
    assert vendor.targets["Mega Tree"].nodes == 1500
    assert vendor.targets["Cane 1"].nodes == 3
    assert user.targets["01 Everything"].leaves[:4] == ["FlatTree-1", "FlatTree-2", "FlatTree-3", "FlatTree-4"]


def test_categories():
    assert classify("Single Line", "Icicles Single String", 150) == "icicle"     # not a singing face
    assert classify("Single Line", "11 Matrix Top-1", 45) == "line"
    assert classify("Tree 360", "AA Mega Tree", 1600) == "megatree"
    assert classify("Custom", "Singing Tree Female", 400) == "face"
    assert classify("Custom", "Cane-1", 3) == "cane"


def test_negated_words_ignored():
    assert "icicle" not in _tokens("Group - House Outline No Icicles")[0]
    assert _tokens("FlatTree-1") == ({"flat", "tree"}, {"1"})


def test_shadow_detected(tmp_path):
    user, _ = _layouts(tmp_path)
    assert shadow_models(user) == {"Matrix - 1L-Virtual"}


def test_automap_end_to_end(tmp_path):
    user, vendor = _layouts(tmp_path)
    seq = _seq("Mega Tree", "Trees", "Tree 1", "Tree 2", "Arches", "Icicles", "All", "Cane 1")
    r = automap(user, seq, vendor)
    m = r.mapping
    assert m["AA Mega Tree"] == ["Mega Tree"]
    assert r.choices["AA Mega Tree"][0].reason == "your alias 'mega tree'"
    assert m["Group - Arches"] == ["Arches"]
    assert m["Group - Flat Trees"] == ["Trees"]
    # Vendor family Trees (2) spread left to right over the user's 4 flat trees.
    assert [m[f"FlatTree-{i}"] for i in range(1, 5)] == [["Tree 1"], ["Tree 1"], ["Tree 2"], ["Tree 2"]]
    assert m["01 Everything"] == ["All"]
    assert "Group - Outline No Icicles" not in m
    assert m["Icicles Single String"] == ["Icicles"]
    assert m["Cane-1"] == ["Cane 1"]
    assert "Matrix - 1L-Virtual" not in m
    assert r.shadows == ["Matrix - 1L-Virtual"]
