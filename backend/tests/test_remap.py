import xml.etree.ElementTree as ET

import pytest

from seqmapper.remap import apply_mapping, normalize_mapping


def rows(path, section):
    root = ET.parse(path).getroot()
    return [(e.get("type"), e.get("name")) for e in root.find(section)]


def test_one_to_one_and_one_to_many(vendor_xsq, tmp_path):
    out = tmp_path / "out.xsq"
    mapping = normalize_mapping({"Group - Arches": "Arches", "Mega Tree": "MegaTree", "Arch-1": "MegaTree"})
    result = apply_mapping(vendor_xsq, mapping, out)

    assert rows(out, "ElementEffects") == [
        ("timing", "Beats"), ("model", "Group - Arches"), ("model", "Mega Tree"), ("model", "Arch-1")]
    assert rows(out, "DisplayElements") == rows(out, "ElementEffects")
    assert result.dropped_sources == ["Empty Prop", "Matrix"]

    root = ET.parse(out).getroot()
    mega = root.find("ElementEffects/Element[@name='Mega Tree']")
    assert len(mega.findall("EffectLayer")) == 2
    assert mega.find("SubModelEffectLayer").get("name") == "Star"
    # Shared tables are untouched, so effect ref/palette indexes stay valid.
    src = ET.parse(vendor_xsq).getroot()
    assert [e.text for e in root.find("EffectDB")] == [e.text for e in src.find("EffectDB")]
    assert [e.text for e in root.find("ColorPalettes")] == [e.text for e in src.find("ColorPalettes")]


def test_many_to_one_merges_layers(vendor_xsq, tmp_path):
    out = tmp_path / "out.xsq"
    result = apply_mapping(vendor_xsq, {"Matrix Left": ["Matrix", "MegaTree"]}, out)
    el = ET.parse(out).getroot().find("ElementEffects/Element[@name='Matrix Left']")
    layers = el.findall("EffectLayer")
    assert len(layers) == 3
    assert [l.find("Effect").get("name") for l in layers] == ["Bars", "Bars", "On"]
    assert result.warnings == []


def test_unknown_source_rejected(vendor_xsq, tmp_path):
    with pytest.raises(KeyError):
        apply_mapping(vendor_xsq, {"Arch-1": ["Nope"]}, tmp_path / "out.xsq")


def test_render_check_survives_a_log_line_inside_a_row():
    from seqmapper.render import parse_cmp
    text = """Per-model differences (worst first):
  maxD   diffCh/totCh   channels(1-based)    model
  255    75/75          64420-64494          HFlake1
  255    75/75          63841-63915          H[2026-12-17 22:21:22.464] [curl] [error] Curl request failed: 28 Timeout
  255    30/75          63916-63990          HFlake5
"""
    sizes = {"HFlake1": 75, "HFlake4": 75, "HFlake5": 75, "Hat": 300}
    assert parse_cmp(text, sizes) == {"HFlake1": 1.0, "HFlake5": 0.4, "HFlake4": 1.0}
