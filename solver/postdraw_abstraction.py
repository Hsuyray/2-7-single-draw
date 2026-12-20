"""
Relative postdraw information-set key and fixed postdraw action menu
(B3, day80; docs/proposals/ABSTRACTION-postdraw-key.md).

postdraw_key = "exact" (default): postdraw information sets use the full
PublicNodeKey (raw pot, stacks, whole action history with chip amounts) and
the legal raise_to amounts, exactly as before.

postdraw_key = "relative": at postdraw betting nodes only,

- the public part of the key is a RelativePostdrawNode: acting seat, button
  seat, stack-to-pot band, both draw counts, the postdraw history as
  (seat, type, size class) and whether a raise is allowed. No chip amounts,
  no predraw history;
- the actions are a fixed menu: check, or fold / call, then, when the engine
  allows a raise, one MenuRaise per policy pot fraction plus all-in. A
  MenuRaise is executed in the real game by computing the policy size and
  clamping it to the legal range (too large or past the all-in threshold ->
  all-in; below the minimum raise -> minimum raise). Several menu entries may
  execute the same chip amount; they then have the same value, which CFR
  handles without change.

Payoffs are always computed in the real game, so zero-sum and chip
conservation are unaffected.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING, Literal

from solver.game_state import ActionType
from solver.legal_actions import CHIP_EPSILON, BettingAction

if TYPE_CHECKING:
    from solver.bet_sizing import BetSizingPolicy
    from solver.single_draw_game import SingleDrawGame


PostdrawKeyMode = Literal[
    "exact",
    "relative",
]

POSTDRAW_KEY_MODES: tuple[str, ...] = (
    "exact",
    "relative",
)

POSTDRAW_PHASE = "postdraw_betting"

# Stack-to-pot band edges: < 0.5, 0.5-1, 1-2, 2-4, >= 4.
SPR_BAND_EDGES: tuple[float, ...] = (0.5, 1.0, 2.0, 4.0)

# Size-class edges on the raise's pot fraction, midway between the policy
# fractions they separate (0.33 | 0.5 and 0.66 | 0.9), so chip rounding never
# moves a policy size across an edge.
SMALL_MAX_FRACTION = 0.415
MEDIUM_MAX_FRACTION = 0.78

SIZE_SMALL = "S"
SIZE_MEDIUM = "M"
SIZE_LARGE = "L"
SIZE_ALL_IN = "A"


@dataclass(frozen=True)
class RelativePostdrawNode:
    """Public part of a relative postdraw information set."""

    phase: str
    acting_seat: int
    button_seat: int
    spr_band: int
    # (acting seat's draw count, opponent's draw count)
    draw_counts: tuple[int | None, int | None]
    # Postdraw actions so far: (seat, action type) or
    # (seat, "raise", size class).
    history: tuple[tuple, ...]
    can_raise: bool


@dataclass(frozen=True)
class MenuRaise:
    """
    A postdraw raise from the fixed menu: the policy pot fraction it is built
    from, or all-in (pot_fraction None).
    """

    pot_fraction: float | None

    @property
    def is_all_in(self) -> bool:
        return self.pot_fraction is None

    @property
    def label(self) -> str:
        if self.pot_fraction is None:
            return "All-in"
        return f"{self.pot_fraction * 100:g}% Pot"


def validate_postdraw_key(mode: str) -> None:
    if mode not in POSTDRAW_KEY_MODES:
        raise ValueError(
            f"Unknown postdraw key {mode!r}; expected one of "
            f"{POSTDRAW_KEY_MODES}."
        )


def uses_relative_key(game: "SingleDrawGame", mode: str) -> bool:
    return (
        mode == "relative"
        and game.phase.value == POSTDRAW_PHASE
    )


def spr_band(game: "SingleDrawGame") -> int:
    """Smallest live stack / pot, in len(SPR_BAND_EDGES) + 1 bands."""
    live = [
        player.stack
        for player in game.betting_state.players
        if not player.has_folded
    ]
    pot = game.pot
    if not live or pot <= 0:
        return 0
    spr = min(live) / pot
    return sum(spr >= edge for edge in SPR_BAND_EDGES)


def size_class(fraction: float) -> str:
    if fraction < SMALL_MAX_FRACTION:
        return SIZE_SMALL
    if fraction < MEDIUM_MAX_FRACTION:
        return SIZE_MEDIUM
    return SIZE_LARGE


def postdraw_history(game: "SingleDrawGame") -> tuple[tuple, ...]:
    """
    The postdraw actions so far as (seat, type) / (seat, "raise", class).

    Replays the postdraw round from the pot at its start (pot minus what was
    committed this round) to recover each raise's pot fraction.
    """
    players = game.betting_state.players
    pot = game.pot - sum(
        player.committed_this_round for player in players
    )
    post = [
        action
        for action in game.action_history
        if action.phase == POSTDRAW_PHASE
    ]
    last_raise_index = {
        action.seat: index
        for index, action in enumerate(post)
        if action.action_type == ActionType.RAISE.value
    }
    committed: dict[int, float] = {}
    current_bet = 0.0
    out: list[tuple] = []

    for index, action in enumerate(post):
        seat = action.seat
        already = committed.get(seat, 0.0)

        if action.action_type == ActionType.RAISE.value:
            raise_to = float(action.amount)
            to_call = current_bet - already
            fraction = (
                (raise_to - already - to_call)
                / max(CHIP_EPSILON, pot + to_call)
            )
            if (
                players[seat].is_all_in
                and last_raise_index[seat] == index
            ):
                size = SIZE_ALL_IN
            else:
                size = size_class(fraction)
            pot += raise_to - already
            committed[seat] = raise_to
            current_bet = raise_to
            out.append((seat, action.action_type, size))
            continue

        if action.action_type == ActionType.CALL.value:
            # A call for less (all-in) ends the round, so its exact
            # amount never affects a later raise's fraction.
            pot += current_bet - already
            committed[seat] = current_bet

        out.append((seat, action.action_type))

    return tuple(out)


def relative_postdraw_node(
    game: "SingleDrawGame",
) -> RelativePostdrawNode:
    acting_seat = game.acting_seat
    if acting_seat is None:
        raise RuntimeError("Postdraw node has no acting player.")

    by_seat = {
        seat: result.action.draw_count
        for seat, result in game.draw_results.items()
    }
    opponent_seat = 1 - acting_seat

    return RelativePostdrawNode(
        phase=game.phase.value,
        acting_seat=acting_seat,
        button_seat=game.button_seat,
        spr_band=spr_band(game),
        draw_counts=(
            by_seat.get(acting_seat),
            by_seat.get(opponent_seat),
        ),
        history=postdraw_history(game),
        can_raise=(
            ActionType.RAISE
            in game.betting_state.legal_actions()
        ),
    )


def postdraw_menu(
    game: "SingleDrawGame",
    policy: "BetSizingPolicy",
) -> tuple:
    """
    The fixed postdraw menu for this node: the same for every real node with
    the same RelativePostdrawNode (it depends only on whether a bet is faced
    and whether a raise is allowed).
    """
    state = game.betting_state
    acting_seat = state.acting_seat
    if acting_seat is None:
        return ()

    legal = state.legal_actions()
    if not legal:
        return ()

    actions: list = []
    if ActionType.CHECK in legal:
        actions.append(BettingAction(ActionType.CHECK))
    else:
        actions.append(BettingAction(ActionType.FOLD))
        actions.append(BettingAction(ActionType.CALL))

    if ActionType.RAISE in legal:
        actions.extend(
            MenuRaise(fraction) for fraction in policy.pot_fractions
        )
        actions.append(MenuRaise(None))

    return tuple(actions)


def menu_raise_to(
    game: "SingleDrawGame",
    action: MenuRaise,
    policy: "BetSizingPolicy",
) -> float:
    """
    The legal raise_to a menu raise executes as in this real node: the policy
    size, clamped to [minimum raise, all-in], all-in when it reaches the
    policy's all-in threshold.
    """
    state = game.betting_state
    seat = state.acting_seat
    if seat is None:
        raise RuntimeError("No acting player for a menu raise.")
    if ActionType.RAISE not in state.legal_actions():
        raise RuntimeError("Menu raise where no raise is legal.")

    player = state.players[seat]
    all_in_to = state.maximum_raise_to(seat)
    if action.is_all_in:
        return all_in_to

    to_call = state.amount_to_call(seat)
    raw = (
        player.committed_this_round
        + to_call
        + action.pot_fraction * (game.pot + to_call)
    )
    raise_to = round(
        round(raw / policy.chip_increment) * policy.chip_increment,
        10,
    )

    minimum_to = state.minimum_raise_to()
    if raise_to < minimum_to - CHIP_EPSILON:
        raise_to = minimum_to

    if raise_to >= all_in_to - CHIP_EPSILON:
        return all_in_to

    if (
        policy.include_all_in
        and player.stack > 0
        and (raise_to - player.committed_this_round) / player.stack
        >= policy.all_in_threshold
    ):
        return all_in_to

    return raise_to


def executable_menu_action(
    game: "SingleDrawGame",
    action,
    policy: "BetSizingPolicy",
):
    """A menu action as the BettingAction the engine executes."""
    if isinstance(action, MenuRaise):
        return BettingAction(
            ActionType.RAISE,
            raise_to=menu_raise_to(game, action, policy),
        )
    return action
