from scripts.count_node_updates import phase_counts, weighted_median
from solver.cfr_trainer import CFRTrainer
from tests.test_postdraw_abstraction import trained


def test_weighted_median():
    assert weighted_median([]) == 0.0
    assert weighted_median([(5, 1)]) == 5.0
    assert weighted_median([(1, 1), (9, 3)]) == 9.0
    assert weighted_median([(1, 3), (9, 1)]) == 1.0
    assert weighted_median([(0, 0), (4, 2)]) == 4.0


def test_phase_counts_cover_every_node():
    assert phase_counts(CFRTrainer()) == {}
    trainer, _ = trained("relative", iterations=20)
    counts = phase_counts(trainer)
    assert sum(row["info_sets"] for row in counts.values()) == len(
        trainer.node_store.nodes
    )
    assert "postdraw_betting" in counts
    for row in counts.values():
        assert row["regret_updates_mean"] >= 0
        assert 0 <= row["share_below_3"] <= 1
