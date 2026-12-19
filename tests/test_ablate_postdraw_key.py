from types import SimpleNamespace

from scripts.ablate_postdraw_key import size_class
from scripts.decompose_postdraw_public_nodes import nearest_slot, spr_band

FRACTIONS = (0.2, 0.33, 0.5, 0.66, 0.9, 1.0, 1.25)


def node(pot, stacks, folded=()):
    return SimpleNamespace(pot=pot, players=tuple(
        SimpleNamespace(seat=i, stack=s, has_folded=i in folded)
        for i, s in enumerate(stacks)))


def test_spr_band_uses_smallest_live_stack():
    assert spr_band(node(10, (40, 3))) == 0       # 0.3
    assert spr_band(node(10, (40, 15))) == 2      # 1.5
    assert spr_band(node(10, (40, 45))) == 4      # 4.0
    assert spr_band(node(10, (3, 45), folded=(0,))) == 4


def test_nearest_slot_and_classes():
    assert nearest_slot(0.34, FRACTIONS) == 0.33
    assert nearest_slot(1.6, FRACTIONS) == "other"
    assert [size_class(s) for s in (0.2, 0.33, 0.5, 0.66, 0.9, "all_in")] \
        == ["S", "S", "M", "M", "L", "A"]
