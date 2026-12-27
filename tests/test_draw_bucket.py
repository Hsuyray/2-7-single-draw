"""
Coarse draw bucket (day83; docs/proposals/ABSTRACTION-draw-bucket.md,
solver/draw_hand_bucket.coarse_draw_bucket).
"""

import argparse
from copy import deepcopy

import pytest

from scripts.train_weighting_variant import build_trainer
from solver.best_response import SampledBestResponse
from solver.cfr_trainer import CFRTrainer
from solver.checkpoint_evaluation import (
    SBR_GROUPINGS,
    evaluate_coverage,
    evaluate_head_to_head,
    make_deal_factory,
    setup_from_metadata,
)
from solver.draw_hand_bucket import (
    coarse_draw_bucket,
    draw_bucket_card_ordering,
    draw_hand_bucket,
)
from solver.hand import Hand
from solver.hand_strategy_resolver import HandStrategyResolver
from solver.information_state import InformationState
from solver.single_draw_game import GamePhase, SingleDrawGame
from solver.strategy_checkpoint import (
    StrategyCheckpointMetadata,
    load_strategy_checkpoint,
)


def coarse(*cards):
    return coarse_draw_bucket(draw_hand_bucket(Hand.from_strings(*cards)))


def standard(*cards):
    return draw_hand_bucket(Hand.from_strings(*cards))


# --- the mapping ----------------------------------------------------------


def test_coarse_forgets_four_flush_positions_but_keeps_flushes():
    four_flush = ("2h", "3h", "4h", "7h", "9c")
    assert any(standard(*four_flush).flush_risk_positions)
    assert not any(coarse(*four_flush).flush_risk_positions)
    # Same ranks without the 4-flush: one coarse bucket.
    assert coarse(*four_flush) == coarse("2h", "3d", "4h", "7s", "9c")

    flush = ("2h", "3h", "4h", "7h", "9h")
    assert coarse(*flush).is_flush
    assert coarse(*flush) != coarse("2h", "3h", "4h", "7h", "9c")


def test_coarse_merges_high_classes_only_in_paired_hands():
    # Paired: T-J and Q-K-A become one class.
    assert coarse("2c", "2d", "5h", "8s", "Kc") == coarse(
        "2c", "2d", "5h", "8s", "Tc")
    assert coarse("Kc", "Kd", "5h", "8s", "3c") == coarse(
        "Jc", "Jd", "5h", "8s", "3c")
    assert standard("2c", "2d", "5h", "8s", "Kc") != standard(
        "2c", "2d", "5h", "8s", "Tc")
    # Classes below T stay apart.
    assert coarse("2c", "2d", "5h", "8s", "Kc") != coarse(
        "2c", "2d", "5h", "8s", "9c")
    # Unpaired: J-high and K-high stay apart.
    assert coarse("2c", "3d", "5h", "8s", "Kc") != coarse(
        "2c", "3d", "5h", "8s", "Jc")


def test_coarse_is_a_coarsening_of_standard():
    deck = [r + s for r in "23456789TJQKA" for s in "cdhs"]
    import random

    rng = random.Random(7)
    by_standard = {}
    for _ in range(3000):
        cards = rng.sample(deck, 5)
        key = standard(*cards)
        value = coarse(*cards)
        assert by_standard.setdefault(key, value) == value


def test_card_ordering_is_unchanged():
    # Discard actions are positions in this ordering, so it must not
    # depend on the draw-bucket mode (coarse only replaces bucket fields).
    hand = Hand.from_strings("2h", "3h", "4h", "7h", "9c")
    bucket = draw_hand_bucket(hand)
    assert len(coarse_draw_bucket(bucket).rank_classes) == len(
        bucket.rank_classes)
    assert draw_bucket_card_ordering(hand) == draw_bucket_card_ordering(hand)


# --- training, key and checkpoint ----------------------------------------


def make_trainer(draw_bucket="coarse"):
    trainer, config = build_trainer(argparse.Namespace(
        stack=20.0, max_draw=5, abstraction="bucket",
        bet_sizing="fast", seed=42, average_mode="simple",
        iteration_weighting="uniform", draw_action_sampling=4,
        postdraw_action_sampling=0,
    ))
    trainer.postdraw_key = "relative"
    trainer.draw_bucket = draw_bucket
    trainer.__post_init__()
    return trainer, config


def trained(draw_bucket, iterations=150):
    trainer, config = make_trainer(draw_bucket)
    counter = 0

    def factory():
        nonlocal counter
        counter += 1
        return SingleDrawGame(config=config, button_seat=0,
                              deck_seed=42 + counter)

    trainer.train(factory, iterations=iterations)
    return trainer, config


def test_trainer_refuses_coarse_without_bucket_abstraction():
    with pytest.raises(ValueError):
        CFRTrainer(max_draw=1, abstraction="exact", draw_bucket="coarse")
    with pytest.raises(ValueError):
        CFRTrainer(max_draw=1, draw_bucket="unknown")


def _draw_game(config):
    game = SingleDrawGame(config=config, button_seat=0, deck_seed=5)
    while game.phase != GamePhase.DRAW:
        from solver.game_state import ActionType

        game.apply_betting_action(ActionType.CALL
                                  if game.phase == GamePhase.PREDRAW_BETTING
                                  and game.acting_seat == 0
                                  else ActionType.CHECK)
    return game


def test_key_changes_only_in_the_draw_phase():
    _, config = make_trainer()
    game = SingleDrawGame(config=config, button_seat=0, deck_seed=5)
    seat = game.acting_seat
    predraw = [InformationState.from_game(
        game, observer_seat=seat, abstraction="bucket", draw_bucket=mode)
        for mode in ("standard", "coarse")]
    assert predraw[0] == predraw[1]

    draw = _draw_game(config)
    seat = draw.acting_seat
    states = {mode: InformationState.from_game(
        draw, observer_seat=seat, abstraction="bucket", draw_bucket=mode)
        for mode in ("standard", "coarse")}
    assert states["coarse"].public_node == states["standard"].public_node
    assert states["coarse"].own_hand_key == coarse_draw_bucket(
        states["standard"].own_hand_key)

    resolver = HandStrategyResolver(abstraction="bucket",
                                    draw_bucket="coarse")
    assert resolver.resolve(hand=draw.hands[seat], phase=GamePhase.DRAW) == (
        states["coarse"].own_hand_key)
    assert resolver.resolve(
        hand=draw.hands[seat], phase=GamePhase.PREDRAW_BETTING) == (
        draw_hand_bucket(draw.hands[seat]))


def test_draw_actions_do_not_depend_on_the_mode():
    standard_trainer, config = make_trainer("standard")
    coarse_trainer, _ = make_trainer("coarse")
    game = _draw_game(config)
    assert (standard_trainer._legal_actions(game)
            == coarse_trainer._legal_actions(game))


def test_coarse_checkpoint_is_v5_and_round_trips(tmp_path):
    trainer, _ = trained("coarse", iterations=40)
    loaded = load_strategy_checkpoint(
        trainer.save_checkpoint(tmp_path / "coarse.chk.gz"))
    assert loaded.metadata.format_version == 5
    assert loaded.metadata.draw_bucket == "coarse"
    assert loaded.metadata.postdraw_key == "relative"
    strategies = loaded.strategy_index.strategies()
    assert strategies == trainer.strategy_index().strategies()
    draw = [s for s in strategies if s.phase == "draw"]
    assert draw
    assert not any(any(s.own_hand_key.flush_risk_positions) for s in draw)

    fields = dict(loaded.metadata.__dict__)
    fields["format_version"] = 4
    with pytest.raises(ValueError):
        StrategyCheckpointMetadata(**fields)
    fields["format_version"] = 5
    fields["draw_bucket"] = "standard"
    with pytest.raises(ValueError):
        StrategyCheckpointMetadata(**fields)


def test_standard_checkpoint_keeps_its_version(tmp_path):
    trainer, _ = trained("standard", iterations=5)
    loaded = load_strategy_checkpoint(
        trainer.save_checkpoint(tmp_path / "standard.chk.gz"))
    assert loaded.metadata.format_version == 4
    assert loaded.metadata.draw_bucket == "standard"


# --- evaluation looks draw states up with the checkpoint's mode ----------


@pytest.fixture(scope="module")
def coarse_checkpoint(tmp_path_factory):
    trainer, _ = trained("coarse", iterations=200)
    path = tmp_path_factory.mktemp("coarse") / "coarse.chk.gz"
    return load_strategy_checkpoint(trainer.save_checkpoint(path))


def test_evaluation_finds_coarse_draw_states(coarse_checkpoint):
    setup = setup_from_metadata(coarse_checkpoint.metadata)
    assert setup.draw_bucket == "coarse"
    assert setup.to_dict()["draw_bucket"] == "coarse"
    coverage, _ = evaluate_coverage(
        coarse_checkpoint.strategy_index, setup, deals=300, seed=2027,
        top=0)
    draw = coverage["by_phase"]["draw"]
    assert draw["total"] > 0
    # 200 iterations: the standard bucket reaches ~26% here.
    assert draw["matched"] / draw["total"] > 0.2
    assert coverage["action_space_mismatches"] == 0

    # Looked up with the standard bucket, coarse draw states mostly miss.
    from dataclasses import replace

    wrong, _ = evaluate_coverage(
        coarse_checkpoint.strategy_index,
        replace(setup, draw_bucket="standard"), deals=300, seed=2027,
        top=0)
    assert wrong["by_phase"]["draw"]["matched"] < draw["matched"]


def _sbr(checkpoint, seat):
    setup = setup_from_metadata(checkpoint.metadata)
    return setup, SampledBestResponse(
        strategy_index=checkpoint.strategy_index,
        abstraction=setup.abstraction,
        responder_seat=seat,
        max_draw=setup.max_draw,
        raise_sizes=setup.raise_sizes,
        bet_sizing_policy=setup.bet_sizing_policy,
        draw_action_mode=setup.draw_action_mode,
        random_seed=11,
        response_grouping=SBR_GROUPINGS["coarse"],
        postdraw_key=setup.postdraw_key,
        draw_bucket=setup.draw_bucket,
    )


def test_coarse_sbr_baseline_is_profile_self_play(coarse_checkpoint):
    # Bug 5's lesson: the responder seat must play the profile in the
    # profile's own keys, so the baseline summed over seats is zero.
    values = []
    for seat in (0, 1):
        setup, sbr = _sbr(coarse_checkpoint, seat)
        deals = make_deal_factory(setup.game_config, first_deck_seed=777)
        values.append(sum(
            sbr._sample_profile_rollout(deepcopy(deals()))
            for _ in range(300)
        ))
    assert values[0] + values[1] == pytest.approx(0.0, abs=1e-9)


def test_coarse_sbr_runs_and_learns(coarse_checkpoint):
    setup, sbr = _sbr(coarse_checkpoint, 0)

    def factory():
        return make_deal_factory(setup.game_config, first_deck_seed=777)

    result = sbr.optimize(
        factory(), deals=30, max_sweeps=1,
        validation_game_factory=factory(), validation_deals=60)
    for value in (result.baseline_value, result.response_value,
                  result.improvement):
        assert value == value and abs(value) < 50


def test_head_to_head_between_draw_buckets(coarse_checkpoint, tmp_path):
    standard_trainer, _ = trained("standard", iterations=60)
    previous = load_strategy_checkpoint(
        standard_trainer.save_checkpoint(tmp_path / "s.chk.gz"))
    result = evaluate_head_to_head(
        coarse_checkpoint.strategy_index, previous.strategy_index,
        setup_from_metadata(coarse_checkpoint.metadata), seed=2027,
        deal_pairs=50, previous_postdraw_key="relative",
        previous_draw_bucket="standard")
    assert result["deal_pairs"] == 50
    assert abs(result["utility"]) < 20
    assert result["max_zero_sum_error"] < 1e-9


def test_ablation_script_tables():
    from collections import Counter

    from scripts.ablate_draw_bucket import bucket_table, loss_table

    base = Counter({
        standard("2c", "2d", "5h", "8s", "Kc"): 3,
        standard("2c", "2d", "5h", "8s", "Tc"): 1,
        standard("2h", "3h", "4h", "7h", "9c"): 6,
    })
    rows = {row["candidate"]: row for row in bucket_table(base, 10)}
    assert rows["K0 standard"]["buckets"] == 3
    assert rows["K3 coarse (K1 + K2)"]["buckets"] == 2
    assert rows["K0 standard"]["rare_lt_20"] == pytest.approx(1.0)

    for row in loss_table(5, seed=3):
        assert row["mean_loss"] >= 0
        assert 0 <= row["off_own_best"] <= 1
