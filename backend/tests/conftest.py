import shutil
from pathlib import Path

import pytest

FIXTURES = Path(__file__).parent / "fixtures"


@pytest.fixture
def show_dir(tmp_path: Path) -> Path:
    d = tmp_path / "show"
    d.mkdir()
    for name in ("xlights_rgbeffects.xml", "xlights_networks.xml"):
        shutil.copy(FIXTURES / name, d / name)
    return d


@pytest.fixture
def vendor_xsq() -> Path:
    return FIXTURES / "vendor.xsq"


@pytest.fixture(autouse=True)
def isolated_work_dir(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("SEQMAPPER_WORK", str(tmp_path / "work"))
