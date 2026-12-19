"""
Postdraw public-node decomposition (B3, day79). Analysis only.

Why are there so many postdraw information sets? A postdraw PublicNodeKey
holds the whole public history (every predraw action with its exact size, both
draw counts, every postdraw action with its size), the raw float pot, bets and
stacks. This script counts the postdraw public nodes stored in a checkpoint
and reached in self-play, then counts how many distinct keys remain when parts
of the key are dropped. It changes no key: each "coarsening" is a candidate
abstraction, measured by

- keys: distinct coarse keys among the stored postdraw public nodes;
- merge: stored public nodes per coarse key (mean);
- played: self-play decision mass, as the share of decisions at coarse keys
  that received >= 20 / >= 100 decisions in self-play, and the median number
  of decisions per key a played decision sits at. More decisions per key means
  more training updates per information set if the key were merged.

Coarsenings (each keeps position = who acts and phase):
- full: the public node as stored.
- no_sizes: action types only (no amounts), plus pot and stacks rounded to
  1 chip.
- pot_draws_post: pot (1 chip), both draw counts, postdraw history with
  sizes; the predraw sequence is dropped.
- pot_draws_post_aggr: pot_draws_post + who made the last predraw raise.
- draws_post_types: both draw counts + postdraw action types + pot band
  (pot / starting stack in 5 bands); no exact sizes, no predraw sequence.
- draw_groups: the full key, but each draw count grouped as 0 / 1 / 2 / 3+.
- slot_spr (proposal, day80; docs/proposals/ABSTRACTION-postdraw-key.md):
  position, stack-to-pot band, both draw counts, last predraw aggressor,
  postdraw history as (who, type, size slot) where the slot is the policy pot
  fraction (or all-in) the raise was built from, and the legal action slots
  at this node. No chip amounts, no predraw sizes.
- slot_spr_no_aggr: slot_spr without the last predraw aggressor.

The slot_spr keys need the information-set actions, so they are measured on
stored information sets (public node + its legal raise slots).

Each coarsening is also measured at the information-set level (coarse key +
own hand bucket): median self-play decisions per information set that a
played decision sits at. Halving the buckets would roughly double that.

Example:
    python -m scripts.decompose_postdraw_public_nodes \
        experiments/postdraw_sampling/ds4_pd0.chk.gz --deals 50000 \
        --out experiments/postdraw_buckets/public_nodes_ds4_pd0_fast.json
"""

import argparse
import json
import statistics
import sys
from collections import Counter, defaultdict
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]

if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from solver.checkpoint_evaluation import (  # noqa: E402
    evaluate_coverage,
    setup_from_metadata,
)
from solver.strategy_checkpoint import load_strategy_checkpoint  # noqa: E402

POSTDRAW = "postdraw_betting"
PREDRAW = "predraw_betting"


def position(node) -> str:
    return "BTN" if node.acting_seat == node.button_seat else "BB"


def draws(node) -> tuple:
    # Relative to the actor: (actor's draw count, opponent's draw count).
    by_seat = {p.seat: p.draw_count for p in node.players}
    actor = node.acting_seat
    return (by_seat.get(actor), by_seat.get(1 - actor))


def post_actions(node, with_sizes: bool) -> tuple:
    out = []
    for a in node.action_history:
        if a.phase != POSTDRAW:
            continue
        who = "me" if a.seat == node.acting_seat else "opp"
        if with_sizes and a.amount is not None:
            out.append((who, a.action_type, round(a.amount, 1)))
        else:
            out.append((who, a.action_type))
    return tuple(out)


def last_predraw_raiser(node) -> str:
    raiser = "none"
    for a in node.action_history:
        if a.phase == PREDRAW and a.action_type == "raise":
            raiser = "me" if a.seat == node.acting_seat else "opp"
    return raiser


def draw_group(count) -> object:
    if count is None:
        return None
    return min(count, 3)


SPR_BANDS = (0.5, 1.0, 2.0, 4.0)


def spr_band(node) -> int:
    """Effective stack (smallest live stack) / pot, in 5 bands."""
    live = [p.stack for p in node.players if not p.has_folded]
    if not live or node.pot <= 0:
        return 0
    spr = min(live) / node.pot
    return sum(spr >= edge for edge in SPR_BANDS)


def nearest_slot(fraction: float, fractions) -> object:
    best = min(fractions, key=lambda f: abs(f - fraction))
    # Chip rounding (0.1) moves a fraction by well under 0.05 at the pots
    # that occur; anything further away is a capped / all-in size.
    return best if abs(best - fraction) <= 0.05 else "other"


def postdraw_slots(node, fractions) -> tuple:
    """
    Postdraw history as (who, type, slot): replays the postdraw round from
    the pot at its start to recover the pot fraction each raise used.
    """
    post = [a for a in node.action_history if a.phase == POSTDRAW]
    committed = defaultdict(float)
    current_bet = 0.0
    added = 0.0
    for a in post:
        if a.action_type == "call":
            added += current_bet - committed[a.seat]
            committed[a.seat] = current_bet
        elif a.action_type == "raise":
            added += a.amount - committed[a.seat]
            committed[a.seat] = a.amount
            current_bet = a.amount
    pot = node.pot - added
    committed = defaultdict(float)
    current_bet = 0.0
    all_in = {p.seat for p in node.players if p.is_all_in}
    out = []
    for a in post:
        who = "me" if a.seat == node.acting_seat else "opp"
        if a.action_type == "raise":
            to_call = current_bet - committed[a.seat]
            fraction = ((a.amount - committed[a.seat] - to_call)
                        / max(1e-9, pot + to_call))
            slot = nearest_slot(fraction, fractions)
            if a.seat in all_in and a.amount == max(
                    b.amount for b in post
                    if b.seat == a.seat and b.action_type == "raise"):
                slot = "all_in"
            pot += a.amount - committed[a.seat]
            committed[a.seat] = a.amount
            current_bet = a.amount
            out.append((who, "raise", slot))
        else:
            if a.action_type == "call":
                pot += current_bet - committed[a.seat]
                committed[a.seat] = current_bet
            out.append((who, a.action_type))
    return tuple(out)


def legal_slots(node, actions, fractions) -> tuple:
    """The information set's actions as types / raise slots."""
    me = next(p for p in node.players if p.seat == node.acting_seat)
    to_call = node.current_bet - me.committed_this_round
    max_raise_to = me.committed_this_round + me.stack
    out = []
    for action in actions:
        kind = getattr(getattr(action, "action_type", None), "value",
                       str(getattr(action, "action_type", action)))
        raise_to = getattr(action, "raise_to", None)
        if raise_to is None:
            out.append(kind)
        elif abs(raise_to - max_raise_to) < 1e-6:
            out.append("all_in")
        else:
            out.append(nearest_slot(
                (raise_to - me.committed_this_round - to_call)
                / max(1e-9, node.pot + to_call), fractions))
    return tuple(sorted(map(str, out)))


def make_slot_keys(fractions):
    def slot_spr(state, actions):
        n = state.public_node
        return (position(n), spr_band(n), draws(n), last_predraw_raiser(n),
                postdraw_slots(n, fractions),
                legal_slots(n, actions, fractions))

    def slot_spr_no_aggr(state, actions):
        n = state.public_node
        return (position(n), spr_band(n), draws(n),
                postdraw_slots(n, fractions),
                legal_slots(n, actions, fractions))

    return {"slot_spr": slot_spr, "slot_spr_no_aggr": slot_spr_no_aggr}


def make_coarsenings(stack: float):
    def band(pot: float) -> int:
        return min(4, int(pot / (2 * stack) * 5))

    return {
        "full": lambda n: n,
        "no_sizes": lambda n: (
            position(n), round(n.pot), round(n.current_bet),
            tuple(round(p.stack) for p in n.players),
            tuple((a.phase, a.seat, a.action_type, a.draw_count)
                  for a in n.action_history)),
        "pot_draws_post": lambda n: (
            position(n), round(n.pot), draws(n),
            post_actions(n, with_sizes=True)),
        "pot_draws_post_aggr": lambda n: (
            position(n), round(n.pot), draws(n),
            post_actions(n, with_sizes=True), last_predraw_raiser(n)),
        "draws_post_types": lambda n: (
            position(n), band(n.pot), draws(n),
            post_actions(n, with_sizes=False)),
        "draw_groups": lambda n: (
            position(n), round(n.pot, 1), round(n.current_bet, 1),
            tuple(draw_group(d) for d in draws(n)),
            tuple((a.phase, a.seat, a.action_type,
                   None if a.amount is None else round(a.amount, 1))
                  for a in n.action_history)),
    }


def main(argv=None) -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[1])
    parser.add_argument("checkpoint")
    parser.add_argument("--deals", type=int, default=50000)
    parser.add_argument("--seed", type=int, default=2027)
    parser.add_argument("--out", required=True)
    args = parser.parse_args(argv)

    loaded = load_strategy_checkpoint(Path(args.checkpoint))
    setup = setup_from_metadata(loaded.metadata)
    index = loaded.strategy_index

    stored = [n for n in index.public_nodes() if n.phase == POSTDRAW]
    info_sets = Counter()
    for state in index.strategies():
        if state.public_node.phase == POSTDRAW:
            info_sets[state.public_node] += 1

    _, visits = evaluate_coverage(index, setup, deals=args.deals,
                                  seed=args.seed, top=0)
    played = Counter()
    played_states = Counter()
    for state, count in visits.items():
        if state.public_node.phase == POSTDRAW:
            played[state.public_node] += count
            played_states[state] += count
    total_played = sum(played.values())

    stack = setup.game_config.starting_stack
    coarsenings = make_coarsenings(stack)

    # Component counts.
    predraw_seqs = Counter(
        tuple((a.seat, a.action_type, a.amount) for a in n.action_history
              if a.phase == PREDRAW) for n in stored)
    draw_pairs = Counter(draws(n) for n in stored)
    post_seqs = Counter(post_actions(n, with_sizes=True) for n in stored)

    results = {}
    for name, key in coarsenings.items():
        keys = defaultdict(int)
        for n in stored:
            keys[key(n)] += 1
        played_by_key = Counter()
        for n, c in played.items():
            played_by_key[key(n)] += c
        per_decision = sorted(
            c for c in played_by_key.values() for _ in range(c))
        by_info_set = Counter()
        for state, c in played_states.items():
            by_info_set[(key(state.public_node), state.own_hand_key)] += c
        per_info_set = sorted(
            c for c in by_info_set.values() for _ in range(c))
        results[name] = {
            "keys": len(keys),
            "merge_mean": round(len(stored) / max(1, len(keys)), 2),
            "played_keys": len(played_by_key),
            "played_share_at_keys_ge_20": round(sum(
                c for c in played_by_key.values() if c >= 20)
                / max(1, total_played), 4),
            "played_share_at_keys_ge_100": round(sum(
                c for c in played_by_key.values() if c >= 100)
                / max(1, total_played), 4),
            "played_median_decisions_per_key": (
                statistics.median(per_decision) if per_decision else None),
            "played_info_sets": len(by_info_set),
            "played_median_decisions_per_info_set": (
                statistics.median(per_info_set) if per_info_set else None),
        }

    # Proposal keys: measured on stored information sets, since they include
    # the legal raise slots.
    fractions = tuple(loaded.metadata.bet_pot_fractions or ())
    stored_states = {
        state: tuple(strategy)
        for state, strategy in index.strategies().items()
        if state.public_node.phase == POSTDRAW
    }
    for name, key in make_slot_keys(fractions).items():
        coarse_of = {state: key(state, actions)
                     for state, actions in stored_states.items()}
        public_keys = {k[:-1] for k in coarse_of.values()}
        played_by_key = Counter()
        by_info_set = Counter()
        for state, c in played_states.items():
            k = coarse_of.get(state)
            if k is None:
                continue
            played_by_key[k] += c
            by_info_set[(k, state.own_hand_key)] += c
        per_decision = sorted(
            c for c in played_by_key.values() for _ in range(c))
        per_info_set = sorted(
            c for c in by_info_set.values() for _ in range(c))
        results[name] = {
            "keys": len(set(coarse_of.values())),
            "public_keys_without_action_set": len(public_keys),
            "merge_mean": round(len(stored) / max(1, len(set(
                coarse_of.values()))), 2),
            "info_sets": len({(k, s.own_hand_key)
                              for s, k in coarse_of.items()}),
            "played_keys": len(played_by_key),
            "played_share_at_keys_ge_20": round(sum(
                c for c in played_by_key.values() if c >= 20)
                / max(1, total_played), 4),
            "played_share_at_keys_ge_100": round(sum(
                c for c in played_by_key.values() if c >= 100)
                / max(1, total_played), 4),
            "played_median_decisions_per_key": (
                statistics.median(per_decision) if per_decision else None),
            "played_info_sets": len(by_info_set),
            "played_median_decisions_per_info_set": (
                statistics.median(per_info_set) if per_info_set else None),
        }

    report = {
        "checkpoint": str(args.checkpoint),
        "deals": args.deals,
        "seed": args.seed,
        "stored_postdraw_public_nodes": len(stored),
        "stored_postdraw_info_sets": sum(info_sets.values()),
        "info_sets_per_public_node_mean": round(
            sum(info_sets.values()) / max(1, len(stored)), 1),
        "played_postdraw_decisions": total_played,
        "played_postdraw_public_nodes": len(played),
        "components": {
            "distinct_predraw_sequences": len(predraw_seqs),
            "distinct_draw_count_pairs": len(draw_pairs),
            "distinct_postdraw_sequences_with_sizes": len(post_seqs),
        },
        "coarsenings": results,
    }

    Path(args.out).parent.mkdir(parents=True, exist_ok=True)
    Path(args.out).write_text(json.dumps(report, indent=2) + "\n",
                              encoding="utf-8")

    print(f"stored postdraw public nodes: {len(stored):,}  info sets: "
          f"{report['stored_postdraw_info_sets']:,} "
          f"({report['info_sets_per_public_node_mean']} per node)")
    print(f"played postdraw decisions: {total_played:,} at "
          f"{len(played):,} public nodes")
    print("components among stored nodes: "
          + ", ".join(f"{k} {v:,}" for k, v in report["components"].items()))
    print(f"{'coarsening':<22}{'keys':>9}{'merge':>8}{'played keys':>13}"
          f"{'>=20':>8}{'>=100':>8}{'median/key':>12}{'median/info set':>17}")
    for name, r in results.items():
        print(f"{name:<22}{r['keys']:>9,}{r['merge_mean']:>8}"
              f"{r['played_keys']:>13,}"
              f"{r['played_share_at_keys_ge_20']:>8.1%}"
              f"{r['played_share_at_keys_ge_100']:>8.1%}"
              f"{r['played_median_decisions_per_key']:>12}"
              f"{r['played_median_decisions_per_info_set']:>17}")


if __name__ == "__main__":
    main()
