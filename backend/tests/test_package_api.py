import zipfile

import pytest
from fastapi.testclient import TestClient

from seqmapper.main import create_app
from seqmapper.package import open_package
from seqmapper.render import stage_show


def make_package(tmp_path, vendor_xsq, show_dir):
    pkg = tmp_path / "vendor.xsqz"
    with zipfile.ZipFile(pkg, "w") as zf:
        zf.write(show_dir / "xlights_rgbeffects.xml", "Vendor Show/xlights_rgbeffects.xml")
        zf.write(vendor_xsq, "Vendor Show/Sequences/Song/Song.xsq")
        zf.writestr("Vendor Show/Sequences/Song/Song.mp3", b"not really audio")
    return pkg


def test_package_root_is_vendor_show(tmp_path, vendor_xsq, show_dir):
    pkg = open_package(make_package(tmp_path, vendor_xsq, show_dir), tmp_path / "x")
    assert pkg.extracted and pkg.root.name == "Vendor Show"
    assert pkg.xsq.name == "Song.xsq"


def test_stage_puts_user_layout_in_package_root(tmp_path, vendor_xsq, show_dir):
    pkg = open_package(make_package(tmp_path, vendor_xsq, show_dir), tmp_path / "x")
    stage = stage_show(show_dir, pkg, tmp_path / "stage")
    assert stage.show_dir == pkg.root
    assert (pkg.root / "vendor_xlights_rgbeffects.xml").is_file()
    assert (pkg.root / "xlights_networks.xml").is_file()


def test_zip_slip_rejected(tmp_path):
    bad = tmp_path / "bad.zip"
    with zipfile.ZipFile(bad, "w") as zf:
        zf.writestr("../evil.xsq", "<x/>")
    with pytest.raises(ValueError):
        open_package(bad, tmp_path / "x")


def test_api_flow_without_render(show_dir, vendor_xsq, tmp_path):
    client = TestClient(create_app())
    s = client.post("/api/sessions", json={"show_dir": str(show_dir)}).json()
    sid = s["id"]
    s = client.post(f"/api/sessions/{sid}/sequence", json={"path": str(vendor_xsq)}).json()
    assert {x["name"] for x in s["sequence"]["sources"]} == {"Arches", "MegaTree", "MegaTree/Star", "Matrix"}
    s = client.post(f"/api/sessions/{sid}/automap").json()
    assert s["mapping"]["Mega Tree"] == ["MegaTree"]
    r = client.put(f"/api/sessions/{sid}/mapping", json={"mapping": {"Not A Model": "Arches"}})
    assert r.status_code == 400
    s = client.put(f"/api/sessions/{sid}/mapping", json={"mapping": {"Matrix Left": "Matrix"}}).json()
    assert s["mapping"] == {"Matrix Left": ["Matrix"]}
    assert client.get(f"/api/sessions/{sid}/xmap").status_code == 200
    s = client.put(f"/api/sessions/{sid}/mapping", json={"mapping": {"Mega Tree/Star Ring": "MegaTree/Star"}}).json()
    assert s["mapping"] == {"Mega Tree/Star Ring": ["MegaTree/Star"]}
    r = client.put(f"/api/sessions/{sid}/mapping", json={"mapping": {"Mega Tree/Nope": "MegaTree/Star"}})
    assert r.status_code == 400
