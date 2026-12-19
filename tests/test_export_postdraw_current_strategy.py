import argparse
import math

from scripts.export_postdraw_current_strategy import (
    hybrid_strategies,
    phase_of,
)
from scripts.train_weighting_variant import build_trainer
from solver.single_draw_game import SingleDrawGame


def trained(iterations=30):
    trainer, config = build_trainer(argparse.Namespace(
        stack=20.0, max_draw=5, abstraction="bucket", bet_sizing="fast",
        seed=42, average_mode="simple", iteration_weighting="uniform",
        draw_action_sampling=4, postdraw_action_sampling=0,
    ))
    counter = 0

    def factory():
        nonlocal counter
        counter += 1
        return SingleDrawGame(config=config, button_seat=0,
                              deck_seed=42 + counter)

    trainer.train(factory, iterations=iterations)
    return trainer


def test_only_postdraw_nodes_change_and_they_become_current():
    trainer = trained()
    average = trainer.average_strategies()
    hybrid, replaced = hybrid_strategies(trainer, float("inf"))
    assert set(hybrid) == set(average)
    postdraw = [s for s in average if phase_of(s) == "postdraw_betting"]
    assert replaced == len(postdraw) > 0
    for state, strategy in hybrid.items():
        assert math.isclose(sum(strategy.values()), 1.0, abs_tol=1e-9)
        if phase_of(state) == "postdraw_betting":
            assert strategy == trainer.node_store.get(
                state).current_strategy()
        else:
            assert strategy == average[state]


def test_threshold_zero_replaces_nothing():
    trainer = trained()
    average = trainer.average_strategies()
    hybrid, replaced = hybrid_strategies(trainer, 0)
    assert replaced == 0
    assert hybrid == average
