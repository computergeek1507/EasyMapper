"""Renders through the real installed xLights. Opt in with SEQMAPPER_IT=1."""
import os
import time

import pytest
from fastapi.testclient import TestClient

from seqmapper.config import find_xlights
from seqmapper.main import create_app

pytestmark = pytest.mark.skipif(
    os.environ.get("SEQMAPPER_IT") != "1" or find_xlights() is None,
    reason="set SEQMAPPER_IT=1 with xLights installed",
)


def test_render_fixture(show_dir, vendor_xsq):
    client = TestClient(create_app())
    sid = client.post("/api/sessions", json={"show_dir": str(show_dir)}).json()["id"]
    client.post(f"/api/sessions/{sid}/sequence", json={"path": str(vendor_xsq)})
    client.put(f"/api/sessions/{sid}/mapping", json={"mapping": {"Group - Arches": "Arches", "Mega Tree": "MegaTree"}})
    client.post(f"/api/sessions/{sid}/render")
    for _ in range(120):
        render = client.get(f"/api/sessions/{sid}").json()["render"]
        if render["state"] != "running":
            break
        time.sleep(1)
    assert render["state"] == "done", render
    assert client.get(f"/api/sessions/{sid}/download/fseq").status_code == 200
