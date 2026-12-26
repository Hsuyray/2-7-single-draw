"""
B3 day80: checkpoint strategy export (solver/strategy_export.py).

- "average" is exactly trainer.strategy_index().
- "postdraw_current" changes postdraw betting nodes only, to their current
  strategy.
- save_training_checkpoint --strategy-export postdraw_current writes the same
  strategies as scripts/export_checkpoint from that run's training state, and
  the training state is the same as with the default export.
- export_checkpoint --verify-average accepts the matching checkpoint and
  rejects another one.
"""

import json
from pathlib import Path

import pytest

from scripts import export_checkpoint, save_training_checkpoint
from scripts.fingerprint_node_store import fingerprint_trainer
from solver.strategy_checkpoint import load_strategy_checkpoint
from solver.strategy_export import (
    POSTDRAW_PHASE,
    export_strategy_index,
    phase_of,
)
from solver.training_run import load_training_state

CONFIG = [
    "--max-draw", "5",
    "--abstraction", "bucket",
    "--bet-sizing", "fast",
    "--average-mode", "simple",
    "--draw-action-sampling", "4",
    "--batch-size", "4",
]


def train(tmp_path: Path, name: str, iterations: int, *extra: str):
    save_training_checkpoint.main(CONFIG + [
        "--iterations", str(iterations),
        "--output", str(tmp_path / f"{name}.chk.gz"),
        "--state-output", str(tmp_path / f"{name}.state.gz"),
        *extra,
    ])
    return tmp_path / f"{name}.chk.gz", tmp_path / f"{name}.state.gz"


def strategies(path: Path) -> dict:
    return load_strategy_checkpoint(path).strategy_index.strategies()


@pytest.fixture(scope="module")
def runs(tmp_path_factory):
    tmp_path = tmp_path_factory.mktemp("export")
    return {
        "average": train(tmp_path, "average", 8),
        "current": train(tmp_path, "current", 8,
                         "--strategy-export", "postdraw_current"),
        "other": train(tmp_path, "other", 4),
        "dir": tmp_path,
    }


def test_average_export_is_the_trainer_index(runs):
    trainer = load_training_state(runs["average"][1]).trainer
    index, replaced = export_strategy_index(trainer, "average")
    assert replaced == 0
    assert index.strategies() == trainer.strategy_index().strategies()
    # The default training run wrote exactly this.
    assert strategies(runs["average"][0]) == index.strategies()


def test_postdraw_current_changes_only_postdraw_nodes(runs):
    trainer = load_training_state(runs["average"][1]).trainer
    average = trainer.strategy_index().strategies()
    index, replaced = export_strategy_index(trainer, "postdraw_current")
    current = index.strategies()
    assert set(current) == set(average)
    postdraw = [s for s in average if phase_of(s) == POSTDRAW_PHASE]
    assert replaced == len(postdraw) > 0
    changed = 0
    for state, strategy in current.items():
        if phase_of(state) == POSTDRAW_PHASE:
            assert strategy == trainer.node_store.get(
                state).current_strategy()
            changed += strategy != average[state]
        else:
            assert strategy == average[state]
    assert changed > 0


def test_export_threshold_zero_replaces_nothing(runs):
    trainer = load_training_state(runs["average"][1]).trainer
    index, replaced = export_strategy_index(
        trainer, "postdraw_current", threshold=0)
    assert replaced == 0
    assert index.strategies() == trainer.strategy_index().strategies()


def test_unknown_export_is_refused(runs):
    trainer = load_training_state(runs["average"][1]).trainer
    with pytest.raises(ValueError):
        export_strategy_index(trainer, "nope")


def test_training_flag_matches_export_from_state(runs):
    # Training is unchanged by the export mode.
    assert fingerprint_trainer(
        load_training_state(runs["current"][1]).trainer
    ) == fingerprint_trainer(
        load_training_state(runs["average"][1]).trainer
    )
    out = runs["dir"] / "from_state.chk.gz"
    assert export_checkpoint.main([
        str(runs["average"][1]),
        "--strategy-export", "postdraw_current",
        "--output", str(out),
        "--verify-average", str(runs["average"][0]),
    ]) == 0
    assert strategies(out) == strategies(runs["current"][0])
    assert strategies(out) != strategies(runs["average"][0])
    summary = json.loads(
        (runs["dir"] / "from_state.chk.gz.export.json").read_text())
    assert summary["strategy_export"] == "postdraw_current"
    assert summary["iterations"] == 8
    assert summary["nodes_replaced"] > 0


def test_average_export_from_state_reproduces_checkpoint(runs):
    out = runs["dir"] / "average_again.chk.gz"
    assert export_checkpoint.main([
        str(runs["average"][1]),
        "--output", str(out),
    ]) == 0
    assert strategies(out) == strategies(runs["average"][0])


def test_verify_average_rejects_another_checkpoint(runs):
    assert export_checkpoint.main([
        str(runs["average"][1]),
        "--output", str(runs["dir"] / "unused.chk.gz"),
        "--verify-average", str(runs["other"][0]),
    ]) == 1


def test_draw_current_replaces_exactly_uniform_draw_averages(runs):
    """
    day83: only draw nodes whose average is still uniform and whose current
    strategy moved are replaced, by the current strategy.
    """
    from solver.checkpoint_evaluation import (
        NEAR_UNIFORM_TOLERANCE as EVALUATION_TOLERANCE,
    )
    from solver.strategy_export import (
        DRAW_PHASE,
        NEAR_UNIFORM_TOLERANCE,
        is_uniform,
    )

    assert NEAR_UNIFORM_TOLERANCE == EVALUATION_TOLERANCE

    trainer = load_training_state(runs["average"][1]).trainer
    average = trainer.strategy_index().strategies()
    index, replaced = export_strategy_index(trainer, "draw_current")
    exported = index.strategies()

    assert set(exported) == set(average)

    changed = [state for state in average if exported[state] != average[state]]

    assert replaced == len(changed) > 0

    for state in changed:
        node = trainer.node_store.nodes[state]
        assert phase_of(state) == DRAW_PHASE
        assert is_uniform(average[state])
        assert not is_uniform(exported[state])
        assert exported[state] == node.current_strategy()

    # Every draw node left on a uniform average has a uniform current too.
    for state, strategy in exported.items():
        if phase_of(state) == DRAW_PHASE and len(strategy) > 1:
            if is_uniform(strategy):
                assert is_uniform(
                    trainer.node_store.nodes[state].current_strategy()
                )
