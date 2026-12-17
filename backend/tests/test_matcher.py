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


def test_xmap_round_trip_with_submodels(tmp_path):
    mapping = {"Wheel": ["Big Wheel"], "Wheel/Rim": ["Big Wheel/Rim"], "Dimmers/Strand": ["MH Dimmers/Strand"]}
    write_xmap(mapping, tmp_path / "m.xmap")
    text = (tmp_path / "m.xmap").read_text(encoding="utf-8")
    assert "Dimmers\tStrand 1\t\tMH Dimmers/Strand 1\twhite" in text
    assert read_xmap(tmp_path / "m.xmap") == mapping
