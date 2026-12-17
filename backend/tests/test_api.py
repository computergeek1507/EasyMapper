import json

from fastapi.testclient import TestClient

from seqmapper.main import create_app
from seqmapper.songs import FILE

from test_package_api import make_package


def test_a_songs_changes_are_kept_in_the_show_folder_and_come_back(tmp_path, vendor_xsq, show_dir):
    client = TestClient(create_app())
    pkg = make_package(tmp_path, vendor_xsq, show_dir)

    def open_song():
        sid = client.post("/api/sessions", json={"show_dir": str(show_dir)}).json()["id"]
        client.post(f"/api/sessions/{sid}/sequence", json={"path": str(pkg)})
        return sid, client.post(f"/api/sessions/{sid}/automap").json()

    sid, s = open_song()
    assert s["edits"] == 0
    target = s["targets"][0]["name"]
    source = s["sequence"]["sources"][0]["name"]
    s = client.put(f"/api/sessions/{sid}/mapping", json={"mapping": {**s["mapping"], target: [source]}}).json()
    assert s["edits"] == 1
    kept = json.loads((show_dir / FILE).read_text(encoding="utf-8"))["songs"][pkg.name]["targets"]
    assert kept == {target: [source]}

    sid, s = open_song()                                # opened again: the change comes back
    assert s["edits"] == 1 and s["mapping"][target] == [source]

    s = client.delete(f"/api/sessions/{sid}/edits").json()
    assert s["edits"] == 0 and s["mapping"].get(target) != [source]
    assert "songs" not in json.loads((show_dir / FILE).read_text(encoding="utf-8"))
