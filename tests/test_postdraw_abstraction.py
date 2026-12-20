"""
Relative postdraw key and fixed postdraw menu (B3, day80;
docs/proposals/ABSTRACTION-postdraw-key.md, solver/postdraw_abstraction.py).
"""

import argparse
import random

import pytest

from scripts.train_weighting_variant import build_trainer
from solver.cfr_trainer import CFRTrainer
from solver.checkpoint_evaluation import (
    evaluate_coverage,
    evaluate_head_to_head,
    setup_from_metadata,
)
from solver.game_state import ActionType
from solver.information_state import InformationState
from solver.legal_actions import BettingAction, _raise_is_legal
from solver.postdraw_abstraction import (
    SIZE_ALL_IN,
    MenuRaise,
    RelativePostdrawNode,
    menu_raise_to,
    size_class,
)
from solver.single_draw_game import GamePhase, SingleDrawGame
from solver.strategy_checkpoint import (
    StrategyCheckpointMetadata,
    load_strategy_checkpoint,
)
from solver.terminal_utility import terminal_utility


def make_trainer(postdraw_key="relative", bet_sizing="full"):
    trainer, config = build_trainer(argparse.Namespace(
        stack=20.0, max_draw=5, abstraction="bucket",
        bet_sizing=bet_sizing, seed=42, average_mode="simple",
        iteration_weighting="uniform", draw_action_sampling=4,
        postdraw_action_sampling=0,
    ))
    trainer.postdraw_key = postdraw_key
    return trainer, config


def trained(postdraw_key, iterations=40):
    trainer, config = make_trainer(postdraw_key, bet_sizing="fast")
    counter = 0

    def factory():
        nonlocal counter
        counter += 1
        return SingleDrawGame(config=config, button_seat=0,
                              deck_seed=42 + counter)

    trainer.train(factory, iterations=iterations)
    return trainer, config


def random_playouts(trainer, config, deals=1500, seed=7):
    """Yield (game, actions) at every postdraw decision of random play."""
    rng = random.Random(seed)
    for deal in range(deals):
        game = SingleDrawGame(config=config, button_seat=0,
                              deck_seed=1000 + deal)
        executed = []
        while game.phase != GamePhase.COMPLETE:
            actions = trainer._legal_actions(game)
            assert actions
            if game.phase == GamePhase.POSTDRAW_BETTING:
                yield game, actions, executed
            action = rng.choice(actions)
            if isinstance(action, MenuRaise):
                raise_to = menu_raise_to(
                    game, action, trainer.bet_sizing_policy)
                unclamped = None
                if not action.is_all_in:
                    state = game.betting_state
                    player = state.players[game.acting_seat]
                    to_call = state.amount_to_call(game.acting_seat)
                    unclamped = round(round((
                        player.committed_this_round + to_call
                        + action.pot_fraction * (game.pot + to_call))
                        / 0.1) * 0.1, 10)
                clamped = (
                    unclamped is None
                    or abs(unclamped - raise_to) > 1e-9)
                expected = (
                    SIZE_ALL_IN if action.is_all_in
                    else size_class(action.pot_fraction))
                executed.append((game.acting_seat, action, raise_to,
                                 expected, clamped))
            game = trainer._apply_node_action(game=game, action=action)
        assert abs(terminal_utility(game, seat=0)
                   + terminal_utility(game, seat=1)) < 1e-9


def test_trainer_requires_a_bet_sizing_policy():
    with pytest.raises(ValueError):
        CFRTrainer(postdraw_key="relative", raise_sizes=())
    with pytest.raises(ValueError):
        CFRTrainer(postdraw_key="nope")


def test_menu_raises_execute_as_legal_raises_and_games_are_zero_sum():
    trainer, config = make_trainer()
    policy = trainer.bet_sizing_policy
    raises = 0
    for game, actions, _ in random_playouts(trainer, config):
        for action in actions:
            if isinstance(action, MenuRaise):
                raise_to = menu_raise_to(game, action, policy)
                assert _raise_is_legal(game, raise_to=raise_to)
                raises += 1
            else:
                assert isinstance(action, BettingAction)
                assert action.action_type in (
                    game.betting_state.legal_actions())
    assert raises > 1000


def test_menu_and_key_depend_only_on_the_relative_node():
    trainer, config = make_trainer()
    menus = {}
    seen = 0
    for game, actions, _ in random_playouts(trainer, config):
        state = InformationState.from_game(
            game, observer_seat=game.acting_seat, abstraction="bucket",
            postdraw_key="relative")
        node = state.public_node
        assert isinstance(node, RelativePostdrawNode)
        # Deterministic.
        assert node == InformationState.from_game(
            game, observer_seat=game.acting_seat, abstraction="bucket",
            postdraw_key="relative").public_node
        assert menus.setdefault(node, actions) == actions
        assert node.can_raise == any(
            isinstance(a, MenuRaise) for a in actions)
        seen += 1
    assert seen > 300
    # Merging happens: fewer relative nodes than decisions.
    assert len(menus) < seen


def test_history_records_size_classes_of_menu_raises():
    trainer, config = make_trainer()
    checked = 0
    for game, _, executed in random_playouts(trainer, config):
        node = InformationState.from_game(
            game, observer_seat=game.acting_seat, abstraction="bucket",
            postdraw_key="relative").public_node
        raises = [step for step in node.history if len(step) == 3]
        assert len(raises) == len(executed)
        for (seat, _, size), (e_seat, action, raise_to, expected,
                              clamped) in zip(raises, executed):
            assert seat == e_seat
            if action.is_all_in:
                assert size == SIZE_ALL_IN
            elif not clamped and size != SIZE_ALL_IN:
                # An unclamped policy size keeps its size class
                # (all-in instead when it emptied the stack).
                assert size == expected
                checked += 1
    assert checked > 50


def test_relative_key_merges_states_that_differ_only_in_predraw_size():
    # Two real postdraw nodes whose relative keys are equal although their
    # exact public nodes differ must exist in random play.
    trainer, config = make_trainer()
    by_relative = {}
    for game, _, _ in random_playouts(trainer, config, deals=1500):
        relative = InformationState.from_game(
            game, observer_seat=game.acting_seat, abstraction="bucket",
            postdraw_key="relative").public_node
        exact = InformationState.from_game(
            game, observer_seat=game.acting_seat,
            abstraction="bucket").public_node
        by_relative.setdefault(relative, set()).add(exact)
    assert max(len(v) for v in by_relative.values()) > 1


def test_exact_key_is_unchanged_by_default():
    trainer, config = make_trainer("exact")
    for game, actions, _ in random_playouts(trainer, config, deals=50):
        assert not any(isinstance(a, MenuRaise) for a in actions)
        state = InformationState.from_game(
            game, observer_seat=game.acting_seat, abstraction="bucket")
        assert not isinstance(state.public_node, RelativePostdrawNode)


def test_relative_checkpoint_is_v4_and_round_trips(tmp_path):
    trainer, _ = trained("relative")
    path = trainer.save_checkpoint(tmp_path / "relative.chk.gz")
    loaded = load_strategy_checkpoint(path)
    assert loaded.metadata.format_version == 4
    assert loaded.metadata.postdraw_key == "relative"
    assert (loaded.strategy_index.strategies()
            == trainer.strategy_index().strategies())
    assert any(isinstance(s.public_node, RelativePostdrawNode)
               for s in loaded.strategy_index.strategies())

    exact, _ = trained("exact", iterations=5)
    exact_loaded = load_strategy_checkpoint(
        exact.save_checkpoint(tmp_path / "exact.chk.gz"))
    assert exact_loaded.metadata.format_version == 3
    assert exact_loaded.metadata.postdraw_key == "exact"


def test_metadata_refuses_mismatched_version_and_key():
    trainer, _ = make_trainer("relative")
    trainer.completed_iterations = 1
    metadata = trainer.checkpoint_metadata()
    fields = dict(metadata.__dict__)
    fields["format_version"] = 3
    with pytest.raises(ValueError):
        StrategyCheckpointMetadata(**fields)
    fields["format_version"] = 4
    fields["postdraw_key"] = "exact"
    with pytest.raises(ValueError):
        StrategyCheckpointMetadata(**fields)


def test_evaluation_finds_relative_postdraw_states(tmp_path):
    trainer, _ = trained("relative", iterations=200)
    loaded = load_strategy_checkpoint(
        trainer.save_checkpoint(tmp_path / "relative.chk.gz"))
    setup = setup_from_metadata(loaded.metadata)
    assert setup.postdraw_key == "relative"
    coverage, _ = evaluate_coverage(
        loaded.strategy_index, setup, deals=300, seed=2027, top=0)
    post = coverage["by_phase"]["postdraw_betting"]
    assert post["total"] > 0
    assert post["matched"] > 0
    assert coverage["action_space_mismatches"] == 0


def test_head_to_head_between_postdraw_keys(tmp_path):
    relative, _ = trained("relative", iterations=60)
    exact, _ = trained("exact", iterations=60)
    current = load_strategy_checkpoint(
        relative.save_checkpoint(tmp_path / "r.chk.gz"))
    previous = load_strategy_checkpoint(
        exact.save_checkpoint(tmp_path / "e.chk.gz"))
    result = evaluate_head_to_head(
        current.strategy_index, previous.strategy_index,
        setup_from_metadata(current.metadata), seed=2027, deal_pairs=50,
        previous_postdraw_key="exact")
    assert result["deal_pairs"] == 50
    assert abs(result["utility"]) < 20
    assert result["max_zero_sum_error"] < 1e-9


def test_bucket_diagnostic_reads_relative_checkpoints(tmp_path):
    from scripts.diagnose_postdraw_buckets import collect

    trainer, _ = trained("relative", iterations=200)
    loaded = load_strategy_checkpoint(
        trainer.save_checkpoint(tmp_path / "relative.chk.gz"))
    setup = setup_from_metadata(loaded.metadata)
    rows, choices = collect(loaded.strategy_index, setup, deals=300,
                            seed=2027, tag="test")
    assert rows and choices
    assert all(line.startswith(("BTN | ", "BB | "))
               for _, line, _, _ in choices)
    # Menu raises count as raises: some stored strategy raises postdraw.
    assert any(raise_p > 0 for _, _, raise_p, _ in choices)
    assert all(0 <= raise_p + fold_p <= 1 + 1e-9
               for _, _, raise_p, fold_p in choices)
