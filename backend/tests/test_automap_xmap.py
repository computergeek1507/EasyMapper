from seqmapper.automap import suggest
from seqmapper.layout import load_layout
from seqmapper.sequence import load_sequence
from seqmapper.xmap import read_xmap, write_xmap


def test_suggest_by_name(show_dir, vendor_xsq):
    got = suggest(load_layout(show_dir), load_sequence(vendor_xsq))
    assert got["Mega Tree"] == ["MegaTree"]          # case/space-insensitive
    assert got["Group - Arches"] == ["Arches"]       # 'group' word ignored
    assert got["Matrix Left"] == ["Matrix"]           # best match of the same category


def test_hints_win(show_dir, vendor_xsq):
    got = suggest(load_layout(show_dir), load_sequence(vendor_xsq), hints={"Matrix Left": ["Matrix"]})
    assert got["Matrix Left"] == ["Matrix"]


def test_xmap_round_trip(tmp_path):
    mapping = {"Group - Arches": ["Arches"], "Matrix Left": ["Matrix", "MegaTree"]}
    path = tmp_path / "m.xmap"
    write_xmap(mapping, path)
    text = path.read_text(encoding="utf-8")
    assert text.startswith("false\n2\nGroup - Arches\nMatrix Left\n")
    assert read_xmap(path) == mapping
