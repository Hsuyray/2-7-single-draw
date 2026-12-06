from collections import Counter

from scripts.diagnose_postdraw_buckets import (
    Equity,
    equal_mass_mapping,
    label,
    within_rms,
)

SEVEN_FIVE = (0, 7, 5, 4, 3, 2)
NINE_SIX = (0, 9, 6, 5, 4, 3)
ACE_HIGH = (0, 14, 13, 12, 11, 9)
PAIR = (1, 2, 7, 4, 3)


def test_equity_lower_score_wins_and_ties_count_half():
    e = Equity([NINE_SIX, ACE_HIGH, PAIR, SEVEN_FIVE])
    # 7-5 beats the three others and ties itself: (3 + 0.5) / 4.
    assert e(SEVEN_FIVE) == 3.5 / 4
    # 9-6 loses to 7-5, ties itself, beats two.
    assert e(NINE_SIX) == 2.5 / 4
    # A pair loses to every no-pair hand.
    assert e(PAIR) == 0.5 / 4


def test_equal_mass_mapping_splits_by_decision_mass():
    weights = Counter({SEVEN_FIVE: 1, NINE_SIX: 1, ACE_HIGH: 1, PAIR: 1})
    ordered, mapping = equal_mass_mapping(weights, 2)
    assert ordered == [SEVEN_FIVE, NINE_SIX, ACE_HIGH, PAIR]
    assert [mapping[s] for s in ordered] == [0, 0, 1, 1]


def test_within_rms_is_zero_for_exact_groups_and_positive_when_merged():
    rows = [(SEVEN_FIVE, None, "L"), (NINE_SIX, None, "L")]
    values = {SEVEN_FIVE: 1.0, NINE_SIX: 0.0}
    assert within_rms(rows, lambda s: s, lambda r: values[r[0]]) == 0.0
    assert within_rms(rows, lambda s: 0, lambda r: values[r[0]]) == 0.5


def test_label():
    assert label(SEVEN_FIVE) == "7-5-4-3-2"
    assert label(PAIR) == "pair 2-7-4-3"
    assert label(ACE_HIGH) == "A-K-Q-J-9"
