from scripts.decompose_postdraw_public_nodes import draw_group, make_coarsenings
from solver.single_draw_game import GamePhase, SingleDrawGame
from solver.game_state import GameConfig
from solver.public_state import PublicNodeKey


def test_draw_group_merges_three_or_more():
    assert [draw_group(c) for c in (None, 0, 1, 2, 3, 4, 5)] == [
        None, 0, 1, 2, 3, 3, 3]


def test_full_coarsening_is_identity_and_others_are_hashable():
    game = SingleDrawGame(config=GameConfig(player_count=2,
                                            starting_stack=20.0),
                          button_seat=0, deck_seed=7)
    node = PublicNodeKey.from_game(game)
    assert game.phase == GamePhase.PREDRAW_BETTING
    for name, key in make_coarsenings(20.0).items():
        value = key(node)
        hash(value)
        if name == "full":
            assert value is node
