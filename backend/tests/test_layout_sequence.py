from seqmapper.layout import load_layout
from seqmapper.sequence import load_sequence


def test_layout_models_groups_submodels(show_dir):
    layout = load_layout(show_dir)
    assert {t.name for t in layout.models} == {"Arch-1", "Arch-2", "Mega Tree", "Matrix Left"}
    group = layout.targets["Group - Arches"]
    assert group.is_group and group.members == ["Arch-1", "Arch-2"]
    assert layout.targets["Mega Tree"].submodels == ["Star Ring"]


def test_sequence_lists_only_rows_with_effects(vendor_xsq):
    seq = load_sequence(vendor_xsq)
    assert seq.frame_ms == 25
    assert seq.duration_s == 10.0
    assert seq.timing_tracks == ["Beats"]
    by_name = {s.name: s for s in seq.sources}
    assert set(by_name) == {"Arches", "MegaTree", "Matrix"}
    assert by_name["MegaTree"].effects == 3            # submodel effect counted
    assert by_name["MegaTree"].sub_rows == ["Star"]
