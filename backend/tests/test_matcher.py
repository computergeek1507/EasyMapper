"""Matching with a vendor layout through a session, submodel rows and singing faces."""
import xml.etree.ElementTree as ET
import zipfile

from seqmapper import matcher
from seqmapper.remap import apply_mapping
from seqmapper.session import SessionStore
from seqmapper.xmap import read_xmap, write_xmap

USER = """<xrgb><models>
  <model name="Big Wheel" DisplayAs="Custom" CustomModelCompressed="1,0,0;2,0,1;3,0,2;4,0,3" WorldPosX="0" StartChannel="1">
    <subModel name="Spokes" line0="1-2"/><subModel name="Rim" line0="3-4"/></model>
  <model name="Arch-1" DisplayAs="Arches" NumArches="1" NodesPerArch="50" WorldPosX="-30" StartChannel="100"/>
  <model name="Arch-2" DisplayAs="Arches" NumArches="1" NodesPerArch="50" WorldPosX="30" StartChannel="300"/>
  <model name="Arch-1 copy" DisplayAs="Arches" NumArches="1" NodesPerArch="50" WorldPosX="-30" StartChannel="@Arch-1:1"/>
  <model name="Bulb Red" DisplayAs="Custom" CustomModelCompressed="1,0,0;2,0,1" WorldPosX="50" StartChannel="500">
    <faceInfo Name="Plain" Type="NodeRange" Mouth-AI="1" Mouth-E="1" Mouth-O="2"/>
    <faceInfo Name="Red" Type="NodeRange" CustomColors="1" Mouth-AI="1" Mouth-E="1" Mouth-O="2" FaceOutline="1"/></model>
</models><modelGroups><modelGroup name="Group - Arches" models="Arch-1,Arch-2"/></modelGroups></xrgb>"""

VENDOR = """<xrgb><models>
  <model name="Big Wheel" DisplayAs="Custom" CustomModel="1,2,3,4" WorldPosX="0">
    <subModel name="Rim" line0="3-4"/><subModel name="Spokes" line0="1-2"/></model>
  <model name="A1" DisplayAs="Arches" parm1="1" parm2="50" WorldPosX="-9"/>
  <model name="A2" DisplayAs="Arches" parm1="1" parm2="50" WorldPosX="9"/>
  <model name="Singing Bulb" DisplayAs="Custom" CustomModel="1,2" WorldPosX="20">
    <faceInfo Name="Vendor Face" Type="NodeRange" Mouth-AI="1" Mouth-E="1" Mouth-O="2"/></model>
</models><modelGroups><modelGroup name="Arches" models="A1,A2"/></modelGroups></xrgb>"""

XSQ = """<xsequence><head><sequenceTiming>25 ms</sequenceTiming><sequenceDuration>10</sequenceDuration></head>
<ColorPalettes><ColorPalette>C</ColorPalette></ColorPalettes>
<EffectDB><Effect>E_A=1</Effect><Effect>E_CHOICE_Faces_FaceDefinition=Vendor Face,E_CHOICE_Faces_TimingTrack=Voice</Effect></EffectDB>
<DisplayElements><Element type="model" name="Arches"/><Element type="model" name="Big Wheel"/><Element type="model" name="Singing Bulb"/></DisplayElements>
<ElementEffects>
 <Element type="timing" name="Voice"><EffectLayer><Effect label="x" startTime="0" endTime="9"/></EffectLayer></Element>
 <Element type="model" name="Arches"><EffectLayer><Effect ref="0" name="On" startTime="0" endTime="100" palette="0"/></EffectLayer></Element>
 <Element type="model" name="Big Wheel"><EffectLayer/>
  <SubModelEffectLayer name="Spokes"><Effect ref="0" name="On" startTime="0" endTime="100" palette="0"/></SubModelEffectLayer>
  <SubModelEffectLayer layer="1" name="Spokes"><Effect ref="0" name="Bars" startTime="0" endTime="100" palette="0"/></SubModelEffectLayer>
  <SubModelEffectLayer name="Rim"><Effect ref="0" name="On" startTime="5" endTime="50" palette="0"/></SubModelEffectLayer></Element>
 <Element type="model" name="Singing Bulb"><EffectLayer><Effect ref="1" name="Faces" startTime="0" endTime="100" palette="0"/></EffectLayer></Element>
</ElementEffects></xsequence>"""


def _session(tmp_path):
    show = tmp_path / "show"
    show.mkdir()
    (show / "xlights_rgbeffects.xml").write_text(USER, encoding="utf-8")
    pkg = tmp_path / "Song.zip"
    with zipfile.ZipFile(pkg, "w") as zf:
        zf.writestr("V/xlights_rgbeffects.xml", VENDOR)
        zf.writestr("V/Song.xsq", XSQ)
    s = SessionStore().create(str(show))
    s.load_sequence(pkg)
    return s


def test_session_maps_groups_submodels_and_singers(tmp_path):
    s = _session(tmp_path)
    s.run_automap()
    assert s.mapping["Group - Arches"] == ["Arches"]
    assert s.mapping["Big Wheel/Spokes"] == ["Big Wheel/Spokes"]
    assert s.mapping["Big Wheel/Rim"] == ["Big Wheel/Rim"]
    assert s.mapping["Bulb Red"] == ["Singing Bulb"]
    assert not any(t.startswith("Arch-1 copy") for t in s.mapping)      # sits on Arch-1's channels
    assert all(c.reason for cs in s.choices.values() for c in cs)


def test_hand_made_choice_survives_auto_map(tmp_path):
    s = _session(tmp_path)
    s.run_automap()
    s.set_mapping({**s.mapping, "Bulb Red": ["Arches"]})
    s.run_automap()
    assert s.mapping["Bulb Red"] == ["Arches"]
    assert s.mapping["Group - Arches"] == ["Arches"]


def test_ignored_vendor_row_is_left_out(tmp_path):
    s = _session(tmp_path)
    s.ignore = ["Big Wheel"]
    s.run_automap()
    assert not any(x.startswith("Big Wheel") for v in s.mapping.values() for x in v)


def test_submodel_rows_and_faces_are_written(tmp_path):
    s = _session(tmp_path)
    s.run_automap()
    out = tmp_path / "out.xsq"
    layout = matcher.Layout(str(s.layout.show_dir / "xlights_rgbeffects.xml"))
    result = apply_mapping(s.package.xsq, s.mapping, out, s.layout.submodel_names(), layout)
    root = ET.parse(out).getroot()
    wheel = root.find("ElementEffects/Element[@name='Big Wheel']")
    assert wheel[0].tag == "EffectLayer"
    assert [(x.get("name"), x.get("layer")) for x in wheel.findall("SubModelEffectLayer")] == [
        ("Spokes", None), ("Spokes", "1"), ("Rim", None)]
    assert result.faces_changed == 1
    ref = int(root.find("ElementEffects/Element[@name='Bulb Red']//Effect").get("ref"))
    assert "FaceDefinition=Red," in root.findall("EffectDB/Effect")[ref].text
    assert "Vendor Face" in root.findall("EffectDB/Effect")[1].text     # shared entry untouched


def test_whole_prop_only_carries_submodels_the_target_has(tmp_path):
    s = _session(tmp_path)
    out = tmp_path / "out.xsq"
    xsq = tmp_path / "in.xsq"
    xsq.write_text(XSQ.replace("<EffectLayer/>", '<EffectLayer><Effect ref="0" name="On" startTime="0" endTime="9"/></EffectLayer>'), encoding="utf-8")
    result = apply_mapping(xsq, {"Arch-1": ["Big Wheel"], "Big Wheel": ["Big Wheel"]}, out, s.layout.submodel_names())
    root = ET.parse(out).getroot()
    assert root.find("ElementEffects/Element[@name='Arch-1']/SubModelEffectLayer") is None
    assert len(root.findall("ElementEffects/Element[@name='Big Wheel']/SubModelEffectLayer")) == 3
    assert len(result.warnings) == 2


def test_single_prop_on_a_group_draws_on_each_prop(tmp_path):
    s = _session(tmp_path)
    s.set_mapping({"Group - Arches": ["A1"], "Arch-1": ["Arches"]})
    assert s.spread() == {"Group - Arches"}             # a vendor group on a prop, or group on group, is left as is
    out = tmp_path / "out.xsq"
    apply_mapping(s.package.xsq, {"Group - Arches": ["Arches"], "Arch-1": ["Arches"]}, out, spread={"Group - Arches"})
    root = ET.parse(out).getroot()
    text = lambda n: root.findall("EffectDB/Effect")[int(root.find(f"ElementEffects/Element[@name='{n}']//Effect").get("ref"))].text  # noqa: E731
    assert text("Group - Arches") == "B_CHOICE_BufferStyle=Per Model Default,E_A=1"
    assert text("Arch-1") == "E_A=1"
    back = tmp_path / "back.xsq"                        # a group effect moved to one prop: no "Per Model" there
    apply_mapping(out, {"Arch-1": ["Group - Arches"]}, back, spread=set(), faces_layout=matcher.Layout(str(s.layout.show_dir / "xlights_rgbeffects.xml")))
    root = ET.parse(back).getroot()
    assert text("Arch-1") == "B_CHOICE_BufferStyle=Default,E_A=1"


def test_vendor_picture_face_is_stored_once_with_its_pictures(tmp_path):
    (tmp_path / "pics").mkdir()
    (tmp_path / "pics" / "open.png").write_bytes(b"png")
    (tmp_path / "user.xml").write_text(USER, encoding="utf-8")
    (tmp_path / "vendor.xml").write_text(
        """<xrgb><models><model name="Screen"><faceInfo Name="Vendor Face" Type="Matrix" Mouth-AI-EyesOpen="D:\\x\\open.png"
        Mouth-E-EyesOpen="D:\\x\\open.png"/></model></models></xrgb>""", encoding="utf-8")
    (tmp_path / "in.xsq").write_text(XSQ, encoding="utf-8")
    out = tmp_path / "out.xsq"
    apply_mapping(tmp_path / "in.xsq", {"Big Wheel": ["Singing Bulb"]}, out, faces_layout=matcher.Layout(str(tmp_path / "user.xml")),
                  vendor=(tmp_path / "vendor.xml", tmp_path / "pics"))
    root = ET.parse(out).getroot()
    assert [i.get("path") for i in root.findall("SequenceMedia/Image")] == ["Faces/Vendor Face/open.png"]
    assert root.find("SequenceMedia/Image/Data").text == "cG5n"
    assert root.find("FaceDefinitions/faceInfo").get("Mouth-AI-EyesOpen") == "Faces/Vendor Face/open.png"


def test_background_group_never_lands_on_an_override_group(tmp_path):
    kinds = ["Arch", "Mega Tree", "Star", "Snowflake", "Candy Cane", "Matrix"]
    props = [f"{k} {i}" for k in kinds for i in range(5)]
    models = "".join(f'<model name="{p}" DisplayAs="Custom" CustomModel="1,2,3" WorldPosX="{i}" StartChannel="{i * 9 + 1}"/>'
                     for i, p in enumerate(props))

    def layout(folder, groups):
        folder.mkdir()
        g = "".join(f'<modelGroup name="{n}" models="{",".join(props)}"/>' for n in groups)
        (folder / "xlights_rgbeffects.xml").write_text(
            f"<xrgb><models>{models}</models><modelGroups>{g}</modelGroups></xrgb>", encoding="utf-8")
        return str(folder / "xlights_rgbeffects.xml")

    def rows(names):
        return "".join(f'<Element type="model" name="{n}"><EffectLayer><Effect ref="0" name="On" startTime="0" endTime="9"/>'
                       "</EffectLayer></Element>" for n in names)

    def sequence(path, names):
        path.write_text("<xsequence><head/><EffectDB><Effect>E_A=1</Effect></EffectDB><DisplayElements>"
                        + "".join(f'<Element type="model" name="{n}"/>' for n in names)
                        + f"</DisplayElements><ElementEffects>{rows(names)}</ElementEffects></xsequence>", encoding="utf-8")
        return str(path)

    vendor = layout(tmp_path / "v", ["All", "All Front"])
    user = layout(tmp_path / "u", ["95 All Override", "01 Everything", "96 House"])
    xsq = sequence(tmp_path / "v.xsq", ["All", *props, "All Front"])

    def plan():
        p = matcher.make_plan(xsq, vendor, user)[0]
        return {r["source"]: r["target"] for r in p.rows if r["layer"] == "house"}, matcher.draw_order(p.rows, p.t)
    got, order = plan()
    assert got["All"] != "95 All Override" and got["All Front"] == "95 All Override"
    assert order[0] == got["All"] and order[-1] == "95 All Override"
    # nothing in the name of "96 House": the show folder's own sequences tell that it sits at the bottom
    sequence(tmp_path / "u" / "old.xsq", ["01 Everything", *props, "96 House", "95 All Override"])
    lay = matcher.Layout(user)
    assert [lay.over(g) for g in ("01 Everything", "96 House", "95 All Override")] == [False, True, True]
    assert plan()[0]["All"] == "01 Everything"
    assert matcher.settle(["95 All Override", "Arch 1", "01 Everything"], lay) == ["01 Everything", "Arch 1", "95 All Override"]


def _layout(path, models, groups=()):
    g = "".join(f'<modelGroup name="{n}" models="{m}"/>' for n, m in groups)
    path.write_text(f"<xrgb><models>{models}</models><modelGroups>{g}</modelGroups></xrgb>", encoding="utf-8")
    return str(path)


def _line(name, kind="Single Line"):
    return f'<model name="{name}" DisplayAs="{kind}" NumStrings="1" NodesPerString="40" StrandsPerString="1" WorldPosX="1"/>'


def test_house_lines_go_by_direction_even_when_the_props_differ(tmp_path):
    vendor = _layout(tmp_path / "v.xml", "".join(map(_line, ("Garage Left", "Pergola Right", "Window 1", "Garage Top", "Window 2 Top"))),
                     [("Vertical Lines", "Garage Left,Pergola Right,Window 1"), ("Horizontal Lines", "Garage Top,Window 2 Top")])
    user = _layout(tmp_path / "u.xml", "".join(map(_line, ("Eaves", "Rail 1", "Vertical - 1", "Vertical - 2"))),
                   [("Group - House Horizontals", "Eaves,Rail 1"), ("Group - House Verticals", "Vertical - 1,Vertical - 2")])
    rows = "".join(f'<Element type="model" name="{n}"><EffectLayer><Effect ref="0" name="{k}" startTime="0" endTime="9"/></EffectLayer></Element>'
                   for n, k in (("Vertical Lines", "Bars"), ("Horizontal Lines", "On")))
    (tmp_path / "s.xsq").write_text(f"<xsequence><head/><EffectDB><Effect>E_A=1</Effect></EffectDB><ElementEffects>{rows}"
                                    "</ElementEffects></xsequence>", encoding="utf-8")
    plan = matcher.make_plan(str(tmp_path / "s.xsq"), vendor, user)[0]
    assert {r["target"]: r["source"] for r in plan.rows} == {
        "Group - House Verticals": "Vertical Lines", "Group - House Horizontals": "Horizontal Lines"}


def _sequence(path, names):
    rows = "".join(f'<Element type="model" name="{n}"><EffectLayer><Effect ref="0" name="On" startTime="{i}" endTime="99"/></EffectLayer></Element>'
                   for i, n in enumerate(names))
    path.write_text(f"<xsequence><head/><EffectDB><Effect>E_A=1</Effect></EffectDB><ElementEffects>{rows}</ElementEffects></xsequence>",
                    encoding="utf-8")
    return str(path)


def test_group_over_several_sets_and_a_wide_group_of_the_same_name(tmp_path):
    spin = ["Big Spinner 1", "Big Spinner 2", "Small Spinner 1", "Small Spinner 2"]
    rest = ["Arch 1", "Wreath", "Snowflake", "Mega Tree", "Candy Cane 1", "Present 1", "Star 1"]
    models = "".join(f'<model name="{n}" DisplayAs="Custom" CustomModel="{",".join(map(str, range(1, 400 if "Big" in n else 60)))}"'
                     f' WorldPosX="{i}"/>' for i, n in enumerate(spin + rest))
    vendor = _layout(tmp_path / "v.xml", models, [
        ("ALL House", ",".join(spin + rest)), ("Spinners", ",".join(spin)), ("Big Spinners", ",".join(spin[:2])),
        ("Small Spinners", ",".join(spin[2:]))])
    user = _layout(tmp_path / "u.xml", models.replace("Spinner ", "Whirl Spinner "), [
        ("07 All House", ",".join(n.replace("Spinner ", "Whirl Spinner ") for n in spin + rest))])
    plan = matcher.make_plan(_sequence(tmp_path / "s.xsq", ["ALL House", "Spinners", "Arch 1"]), vendor, user)[0]
    got = {r["target"]: r["source"] for r in plan.rows}
    assert got["07 All House"] == "ALL House" and got["Arch 1"] == "Arch 1"
    assert {got.get(n.replace("Spinner ", "Whirl Spinner ")) for n in spin} == {"Spinners"}


def test_all_stars_shares_props_with_the_single_star_groups(tmp_path):
    stars = [f"Tree Star {i}" for i in range(1, 7)] + [f"Pole Star {i}" for i in range(1, 4)]
    models = "".join(f'<model name="{n}" DisplayAs="Star" NumStrings="1" NodesPerString="50" WorldPosX="{i}"/>' for i, n in enumerate(stars))
    wreath = '<model name="Door Wreath" DisplayAs="Custom" CustomModel="1,2,3"><subModel name="Big Star" line0="1-2"/></model>'
    groups = [("Tree Stars", ",".join(stars[:6])), ("Pole Stars", ",".join(stars[6:]))]
    vendor = _layout(tmp_path / "v.xml", models + wreath, [("ALL Stars", ",".join(stars + ["Door Wreath/Big Star"])), *groups])
    user = _layout(tmp_path / "u.xml", models, [("Group - Stars", ",".join(stars)), *groups])
    plan = matcher.make_plan(_sequence(tmp_path / "s.xsq", ["ALL Stars", "Tree Stars", "Pole Stars"]), vendor, user)[0]
    assert {r["target"]: r["source"] for r in plan.rows} == {
        "Group - Stars": "ALL Stars", "Tree Stars": "Tree Stars", "Pole Stars": "Pole Stars"}
    assert matcher.draw_order(plan.rows, plan.t)[0] == "Group - Stars"      # under the single star groups


def test_group_of_default_submodels_is_a_group_of_props(tmp_path):
    spin = "".join(f'<model name="{{}}{i}" DisplayAs="Custom" CustomModel="1,2,3,4" WorldPosX="{i}"><subModel name="default" line0="1-4"/></model>'
                   for i in (1, 2, 3))
    radio = '<model name="Radio" DisplayAs="Custom" CustomModel="1,2,3,4"><subModel name="Speaker" line0="1-2"/></model>'
    vendor = _layout(tmp_path / "v.xml", spin.replace("{}", "Spinner "), [("Spinners", "Spinner 1,Spinner 2,Spinner 3")])
    user = _layout(tmp_path / "u.xml", spin.replace("{}", "HSpinner") + radio,
                   [("Group - HSpinners", "HSpinner1/default,HSpinner2/default,HSpinner3/default,Radio/Speaker")])
    plan = matcher.make_plan(_sequence(tmp_path / "s.xsq", ["Spinners"]), vendor, user)[0]
    assert {r["target"]: r["source"] for r in plan.rows} == {"Group - HSpinners": "Spinners"}


def test_tree_models_and_parts_of_a_real_tree(tmp_path):
    lay = matcher.Layout(_layout(tmp_path / "v.xml", """
        <model name="Ribbon Tree 16-50" DisplayAs="Tree Flat" parm1="16" parm2="50" parm3="1"/>
        <model name="Yard Tree 1" DisplayAs="Tree Flat" parm1="4" parm2="20" parm3="1"/>
        <model name="Tree Trunk" DisplayAs="Custom" CustomModel="1,2,3"/>
        <model name="Tree Branches" DisplayAs="Custom" CustomModel="1,2,3"/>"""))
    assert {n: p.family for n, p in lay.props.items()} == {
        "Ribbon Tree 16-50": "megatree", "Yard Tree 1": "minitree", "Tree Trunk": "tree part", "Tree Branches": "tree part"}


def test_two_vendor_trees_share_two_mega_trees(tmp_path):
    vendor = _layout(tmp_path / "v.xml", """<model name="Mega Tree" DisplayAs="Tree 360" parm1="32" parm2="100" parm3="1"/>
        <model name="Ribbon Tree 16-50" DisplayAs="Tree Flat" parm1="16" parm2="50" parm3="1"/>""")
    user = _layout(tmp_path / "u.xml", """<model name="AA Mega Tree" DisplayAs="Tree 180" parm1="28" parm2="50" parm3="1"/>
        <model name="AA Mega Super Tree" DisplayAs="Tree 180" parm1="32" parm2="75" parm3="1"/>""")
    plan = matcher.make_plan(_sequence(tmp_path / "s.xsq", ["Mega Tree", "Ribbon Tree 16-50"]), vendor, user)[0]
    assert sorted(r["source"] for r in plan.rows) == ["Mega Tree", "Ribbon Tree 16-50"]


def test_lines_are_measured_and_never_cross_direction(tmp_path):
    line = '<model name="{}" DisplayAs="{}" parm1="1" parm2="30" WorldPosX="{}" {}/>'.format
    up, flat = 'X2="1" Y2="50" Z2="0"', 'X2="60" Y2="-1" Z2="0"'
    vendor = _layout(tmp_path / "v.xml", "".join(line(f"House Vert {i}", "Single Line", i, up) for i in (1, 2, 3)),
                     [("House Verticals", "House Vert 1,House Vert 2,House Vert 3")])
    user = _layout(tmp_path / "u.xml", "".join(line(f"Rail - {i}", "Single Line", i, flat) for i in (1, 2, 3))
                   + line("Garage", "Poly Line", 9, 'PointData="0,0,0,0,40,0,50,40,0,50,0,0"')
                   + line("Drive", "Poly Line", 9, 'PointData="0,0,0,0,0,80,50,1,90"'), [("Group - Railings", "Rail - 1,Rail - 2,Rail - 3")])
    v, u = matcher.Layout(vendor), matcher.Layout(user)
    assert (v.props["House Vert 1"].way, u.props["Rail - 1"].way, u.props["Garage"].way, u.props["Drive"].way) == (
        "vertical", "horizontal", None, "horizontal")
    plan = matcher.make_plan(_sequence(tmp_path / "s.xsq", ["House Verticals"]), vendor, user)[0]
    assert not [r for r in plan.rows if "Rail" in r["target"]]


def test_male_and_female_singers(tmp_path):
    (tmp_path / "show_mapping.json").write_text('{"voices": {"Zed": "female", "Amy": "male"}}')
    for vendor, want in (("Singing Tree Female", "female"), ("Singing Tree Male", "male"), ("Mrs Claus", "female"), ("Bulb Red", "")):
        assert matcher.voice(vendor) == want
    face = '<faceInfo Name="F" Type="NodeRange" Mouth-AI="1" Mouth-O="2" Mouth-E="3"/>'
    one = '<model name="{}" DisplayAs="Custom" CustomModel="1,2,3,4" WorldPosX="{}">' + face + "</model>"
    vendor = _layout(tmp_path / "v.xml", one.format("Singing Tree Male", 1) + one.format("Singing Tree Female", 2))
    user = _layout(tmp_path / "u.xml", one.format("Amy", 1) + one.format("Zed", 2))
    xsq = tmp_path / "s.xsq"
    sing = "".join(f'<Element type="model" name="{n}"><EffectLayer><Effect ref="0" name="Faces" startTime="{i}" endTime="99"/></EffectLayer></Element>'
                   for i, n in enumerate(("Singing Tree Male", "Singing Tree Female")))
    xsq.write_text("<xsequence><head/><EffectDB><Effect>E_CHOICE_Faces_FaceDefinition=F,E_CHOICE_Faces_TimingTrack=L</Effect></EffectDB>"
                   f"<ElementEffects>{sing}</ElementEffects></xsequence>", encoding="utf-8")
    plan = matcher.make_plan(str(xsq), vendor, user)[0]
    assert {r["target"]: r["source"] for r in plan.rows} == {"Zed": "Singing Tree Female", "Amy": "Singing Tree Male"}


def test_a_group_named_for_the_prop_type_is_the_props_not_a_part(tmp_path):
    arch = '<model name="{}" DisplayAs="Arches" parm1="1" parm2="50" parm3="1" X2="60" Y2="0" Z2="0" WorldPosX="{}"/>'
    vendor = _layout(tmp_path / "v.xml", "".join(arch.format(f"02.18.0 Arch {i}", i * 70) for i in range(1, 5)),
                     [("01.5.0Grp ALL ARCHES", ",".join(f"02.18.0 Arch {i}" for i in range(1, 5)))])
    user = _layout(tmp_path / "u.xml", "".join(arch.format(f"Arches-{i}", i * 70) for i in range(1, 5)),
                   [("Group - Arches", ",".join(f"Arches-{i}" for i in range(1, 5)))])
    plan = matcher.make_plan(_sequence(tmp_path / "s.xsq", ["01.5.0Grp ALL ARCHES"]), vendor, user)[0]
    assert {r["target"]: r["source"] for r in plan.rows} == {"Group - Arches": "01.5.0Grp ALL ARCHES"}


def test_a_spare_vendor_prop_lends_its_parts_but_not_to_empty_or_whole_submodels(tmp_path):
    subs = "Rings,Big Petals,Feathers,Arrows,Outline,Spokes,Stars".split(",")
    def spinner(name, x, extra=""):
        parts = "".join(f'<subModel name="{s}" type="ranges" line0="{i * 10 + 1}-{i * 10 + 5}"/>' for i, s in enumerate(subs))
        return (f'<model name="{name}" DisplayAs="Custom" WorldPosX="{x}" CustomModel="{",".join(map(str, range(1, 81)))}">'
                f'{parts}{extra}</model>')
    heading = '<subModel name="**WHOLE SPINNER" type="ranges" line0=""/><subModel name="All" type="ranges" line0="1-80"/>'
    vendor = _layout(tmp_path / "v.xml", spinner("Showstopper Spinner", 1) + spinner("GE Rosa Wreath", 2))
    user = _layout(tmp_path / "u.xml", spinner("Showstopper Spinner", 1, heading.replace("All", "Big Ring")))
    rows = ["Showstopper Spinner", "GE Rosa Wreath/Rings", "GE Rosa Wreath/Feathers", "GE Rosa Wreath/Spokes"]
    plan = matcher.make_plan(_sequence(tmp_path / "s.xsq", rows), vendor, user)[0]
    got = {r["target"]: r["source"] for r in plan.rows}
    assert got["Showstopper Spinner"] == "Showstopper Spinner"
    assert got.get("Showstopper Spinner/Rings") == "GE Rosa Wreath/Rings"
    assert "Showstopper Spinner/**WHOLE SPINNER" not in got and "Showstopper Spinner/Big Ring" not in got


def test_an_inverted_tree_is_not_a_mega_tree(tmp_path):
    tree = '<model name="{}" DisplayAs="Tree 360" parm1="{}" parm2="{}" parm3="1" WorldPosX="{}"/>'
    vendor = _layout(tmp_path / "v.xml", tree.format("INVERTED MEGA TREE", 7, 28, 1) + tree.format("MEGA TREE 16 x 50", 16, 50, 2))
    user = _layout(tmp_path / "u.xml", tree.format("AA Mega Tree", 16, 100, 1))
    plan = matcher.make_plan(_sequence(tmp_path / "s.xsq", ["INVERTED MEGA TREE", "MEGA TREE 16 x 50"]), vendor, user)[0]
    assert {r["target"]: r["source"] for r in plan.rows} == {"AA Mega Tree": "MEGA TREE 16 x 50"}


def test_a_helper_wired_to_nothing_outside_the_main_view_is_no_prop(tmp_path):
    line = '<model name="{}" DisplayAs="Single Line" parm1="1" parm2="50" parm3="1" X2="50" Y2="0" Z2="0" ' \
           'WorldPosX="{}" Controller="{}" LayoutGroup="{}"/>'
    vendor = _layout(tmp_path / "v.xml", line.format("Roof Line", 1, "F16", "Default"))
    props = "".join(line.format(f"Line {i}", i, "F16", "Default") for i in range(3))
    user = _layout(tmp_path / "u.xml", props + line.format("YardStick", 9, "No Controller", "Controllers")
                   + line.format("Mega Line", 5, "No Controller", "Default"))
    plan = matcher.make_plan(_sequence(tmp_path / "s.xsq", ["Roof Line"]), vendor, user)[0]
    assert plan.t.props["YardStick"].skip.startswith("helper")
    assert not plan.t.props["Mega Line"].skip                    # no controller, but in the main view: a real prop
    assert "YardStick" not in {r["target"] for r in plan.rows}


def test_a_sphere_model_named_tree_is_a_sphere(tmp_path):
    sphere = '<model name="{}" DisplayAs="Sphere" parm1="20" parm2="10" parm3="1" WorldPosX="{}"/>'
    tree = '<model name="{}" DisplayAs="Tree 360" parm1="6" parm2="25" parm3="1" WorldPosX="{}"/>'
    vendor = _layout(tmp_path / "v.xml", sphere.format("TREE SPHERE", 1))
    user = _layout(tmp_path / "u.xml", tree.format("PixTree-1", 1) + sphere.format("Sphere 1", 2))
    plan = matcher.make_plan(_sequence(tmp_path / "s.xsq", ["TREE SPHERE"]), vendor, user)[0]
    assert plan.v.props["TREE SPHERE"].family == "sphere"
    assert {r["target"] for r in plan.rows} == {"Sphere 1"}


def test_the_kind_named_last_wins_over_matrix(tmp_path):
    custom = '<model name="{}" DisplayAs="Custom" WorldPosX="{}" CustomModel="{}"/>'
    small = ",".join(map(str, range(1, 49)))
    lay = _layout(tmp_path / "v.xml", custom.format("Matrix L Candy Cane", 1, small) + custom.format("Window Frame Matrix", 2, small))
    v = matcher.Layout(lay)
    assert v.props["Matrix L Candy Cane"].family == "cane"
    assert v.props["Window Frame Matrix"].family == "matrix"


def test_fewer_props_take_vendor_props_from_first_to_last():
    assert [matcher.spread(i, 5, 8) for i in range(5)] == [0, 2, 4, 5, 7]
    assert [matcher.spread(i, 3, 8) for i in range(3)] == [0, 4, 7]
    assert matcher.spread(0, 1, 8) == 3


def test_a_vendor_group_of_parts_goes_to_the_layouts_group_of_the_same_parts(tmp_path):
    subs = ["Spiral Big", "Star", "Balls", "Outline"]
    def prop(name, x):
        parts = "".join(f'<subModel name="{s}" type="ranges" line0="{i * 20 + 1}-{i * 20 + 20}"/>' for i, s in enumerate(subs))
        return (f'<model name="{name}" DisplayAs="Custom" WorldPosX="{x}" CustomModel="{",".join(map(str, range(1, 81)))}">'
                f'{parts}</model>')
    names = ["Spiral X NSR (Tree) 1", "Spiral X NSR (Tree) 2"]
    vendor = _layout(tmp_path / "v.xml", prop(names[0], 1) + prop(names[1], 2),
                     [("Spiral X NSR (Tree) - Spiral Big GROUP", ",".join(f"{n}/Spiral Big" for n in names)),
                      ("Spiral X NSR (Tree) - ALL GROUP", ",".join(names))])
    other = '<model name="Spiral Tree-{0}" DisplayAs="Custom" WorldPosX="{0}0" CustomModel="{1}">' \
            '<subModel name="Big" type="ranges" line0="1-40"/></model>'
    user = _layout(tmp_path / "u.xml", prop(names[0], 1) + prop(names[1], 2)
                   + "".join(other.format(i, ",".join(map(str, range(1, 81)))) for i in (5, 6)),
                   [("Group - Spiral X NSR (Tree) - Spiral Big", ",".join(f"{n}/Spiral Big" for n in names)),
                    ("Group - Spiral X NSR (Tree) - ALL", ",".join(names))])
    rows = ["Spiral X NSR (Tree) - ALL GROUP", "Spiral X NSR (Tree) - Spiral Big GROUP"]
    plan = matcher.make_plan(_sequence(tmp_path / "s.xsq", rows), vendor, user)[0]
    got = {r["target"]: r["source"] for r in plan.rows}
    assert got["Group - Spiral X NSR (Tree) - Spiral Big"] == "Spiral X NSR (Tree) - Spiral Big GROUP"
    # found its own group: not also spread, as a similar part, over other props
    assert all(got[t] != "Spiral X NSR (Tree) - Spiral Big GROUP" for t in got if t.startswith("Spiral Tree"))


def test_kinds_of_props_with_faces(tmp_path):
    mouth = 'Mouth-AI="1" Mouth-E="2" Mouth-O="3"'
    path = _layout(tmp_path / "v.xml", f"""
      <model name="Ribbon" DisplayAs="Custom" CustomModel="1,2"><faceInfo Name="Cara" Type="NodeRange" FaceOutline="1-34"/></model>
      <model name="Santa Tree" DisplayAs="Custom" CustomModel="1,2"><subModel name="Eyes Open"/><subModel name="Top Lip"/>
        <faceInfo Name="F" Type="NodeRange" {mouth}/></model>
      <model name="Singing Matrix" DisplayAs="Horiz Matrix"><faceInfo Name="F" Type="NodeRange" {mouth}/></model>
      <model name="Big Snowflake" DisplayAs="Custom" CustomModel="1,2"><faceInfo Name="F" Type="NodeRange" FaceOutline="1"/></model>""")
    kinds = {n: p.family for n, p in matcher.Layout(path).props.items()}
    assert kinds == {"Ribbon": "face part", "Santa Tree": "singer", "Singing Matrix": "matrix", "Big Snowflake": "snowflake"}


def test_xmap_round_trip_with_submodels(tmp_path):
    mapping = {"Wheel": ["Big Wheel"], "Wheel/Rim": ["Big Wheel/Rim"], "Dimmers/Strand": ["MH Dimmers/Strand"]}
    write_xmap(mapping, tmp_path / "m.xmap")
    text = (tmp_path / "m.xmap").read_text(encoding="utf-8")
    assert "Dimmers\tStrand 1\t\tMH Dimmers/Strand 1\twhite" in text
    assert read_xmap(tmp_path / "m.xmap") == mapping
