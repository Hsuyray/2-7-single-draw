"""
Where the near-uniform draw decisions come from (C1 / A2 draw-phase diagnosis, day83).

The draw phase is the only Q3 failure left on the relative-key C1 solution
(near-uniform when played 13.9% at 32k). "Near-uniform" means the stored
average strategy is uniform within 1e-6, i.e. it never moved off its start.
Under simple averaging the average only accumulates the current strategy at
opponent visits, and the current strategy only moves off uniform after a
traverser (regret) update, so an exactly uniform average means every opponent
visit came before the first useful regret update.

Self-play (button 0) with the checkpoint; at every played draw decision with
more than one action this records whether the stored strategy is near-uniform,
the draw order (first drawer, or second drawer and the opponent's draw count),
how common the hand's draw bucket is (exact share over all 2,598,960 hands)
and, with --state, the training node's regret updates and opponent visits.
Prints the near-uniform share by each of these.

    python -m scripts.diagnose_draw_phase CHECKPOINT [--state STATE] [--deals 20000] [--out OUT.json]
"""

from __future__ import annotations

import argparse
import itertools
import json
from collections import Counter, defaultdict
from pathlib import Path

from solver.checkpoint_evaluation import (
    _is_near_uniform,
    derive_seed,
    deck_seed_base,
    make_deal_factory,
    make_profile_evaluator,
    setup_from_metadata,
)
from solver.draw_hand_bucket import draw_hand_bucket
from solver.hand import Hand
from solver.hand_universe import standard_deck_cards
from solver.strategy_checkpoint import load_strategy_checkpoint
from solver.training_run import load_training_state

DEFAULT_DEALS = 20_000
DEFAULT_SEED = 2027
LABEL = "draw_diagnosis"

UPDATE_BINS = ((0, 0), (1, 1), (2, 2), (3, 4), (5, 9), (10, 19), (20, None))

# Played multi-action draw decisions at the same public draw node in the
# self-play sample.
PUBLIC_NODE_BINS = ((0, 10), (10, 100), (100, 1000), (1000, None))

# Expected number of deals (per seat) whose hand falls in the bucket over the
# whole training run: bucket share x completed iterations.
EXPECTED_DEAL_BINS = (
    (0, 5), (5, 20), (20, 100), (100, 500), (500, None),
)


def bucket_shares() -> dict:
    counts: Counter = Counter()

    for cards in itertools.combinations(standard_deck_cards(), 5):
        counts[draw_hand_bucket(Hand(cards))] += 1

    total = sum(counts.values())

    return {bucket: count / total for bucket, count in counts.items()}


def range_label(low, high) -> str:
    """Labels for half-open ranges [low, high); None is open-ended."""
    return f">={low}" if high is None else f"{low}-{high}"


def count_label(low, high) -> str:
    """Labels for inclusive integer ranges [low, high]."""
    if high is None:
        return f">={low}"
    return str(low) if low == high else f"{low}-{high}"


def bin_label(value: float, bins, inclusive: bool) -> str:
    for low, high in bins:
        upper_ok = high is None or (
            value <= high if inclusive else value < high
        )

        if value >= low and upper_ok:
            return (count_label if inclusive else range_label)(low, high)

    raise ValueError(value)


class DrawObserver:
    def __init__(self, nodes, shares, iterations) -> None:
        self.nodes = nodes
        self.shares = shares
        self.iterations = iterations
        self.rows: list[dict] = []
        self.missing = 0

    def on_deal_start(self, deal_index: int) -> None:
        pass

    def on_deal_end(self, *, seat_0_utility, seat_1_utility) -> None:
        pass

    def on_decision(self, *, game, information_state, actions, strategy):
        if information_state.phase != "draw":
            return

        if strategy is None:
            self.missing += 1
            return

        if len(strategy) < 2:
            return

        seat = game.acting_seat
        opponent = 1 - seat
        opponent_result = game.draw_results.get(opponent)

        order = (
            "first"
            if opponent_result is None
            else f"second (opp drew {len(opponent_result.discarded_cards)})"
        )

        share = self.shares[information_state.own_hand_key]

        row = {
            "near_uniform": _is_near_uniform(strategy),
            "order": order,
            "expected_deals": share * self.iterations,
            "actions": len(strategy),
            "public_node": information_state.public_node,
        }

        if self.nodes is not None:
            node = self.nodes.get(information_state)

            if node is not None:
                row["regret_updates"] = node.regret_update_count
                row["opponent_visits"] = node.strategy_update_count
                row["current_uniform"] = _is_near_uniform(
                    node.current_strategy()
                )

        self.rows.append(row)


def table(rows, key, order=None) -> list[dict]:
    groups: dict = defaultdict(list)

    for row in rows:
        if key(row) is not None:
            groups[key(row)].append(row)

    total = len(rows)
    total_uniform = sum(row["near_uniform"] for row in rows) or 1
    labels = order if order is not None else sorted(groups)

    return [
        {
            "group": label,
            "decision_share": len(groups[label]) / total,
            "near_uniform_rate": (
                sum(row["near_uniform"] for row in groups[label])
                / len(groups[label])
            ),
            "share_of_near_uniform": (
                sum(row["near_uniform"] for row in groups[label])
                / total_uniform
            ),
        }
        for label in labels
        if groups[label]
    ]


def print_table(title, rows) -> None:
    print(f"\n{title}")
    print(
        f"  {'group':<26}{'decisions':>11}{'near-uniform':>14}"
        f"{'share of n-u':>14}"
    )

    for row in rows:
        print(
            f"  {str(row['group']):<26}{row['decision_share']:>11.1%}"
            f"{row['near_uniform_rate']:>14.1%}"
            f"{row['share_of_near_uniform']:>14.1%}"
        )


def parse_args(argv=None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[1])
    parser.add_argument("checkpoint")
    parser.add_argument("--state", default=None)
    parser.add_argument("--deals", type=int, default=DEFAULT_DEALS)
    parser.add_argument("--seed", type=int, default=DEFAULT_SEED)
    parser.add_argument("--out", default=None)
    return parser.parse_args(argv)


def main(argv=None) -> dict:
    args = parse_args(argv)

    print(f"Loading {args.checkpoint} ...")
    checkpoint = load_strategy_checkpoint(args.checkpoint)
    setup = setup_from_metadata(checkpoint.metadata)

    if setup.abstraction != "bucket":
        raise SystemExit(
            "Only bucket-abstraction checkpoints are supported "
            "(draw information sets are keyed by the draw bucket)."
        )
    iterations = checkpoint.metadata.completed_iterations

    nodes = None

    if args.state is not None:
        print(f"Loading {args.state} ...")
        trainer = load_training_state(args.state).trainer

        if trainer.completed_iterations != iterations:
            raise SystemExit(
                f"State is at {trainer.completed_iterations:,} iterations, "
                f"checkpoint at {iterations:,}: they must match."
            )

        nodes = trainer.node_store.nodes

    print("Draw bucket shares over all hands ...")
    shares = bucket_shares()

    print(f"Self-play ({args.deals:,} deals, button 0) ...")
    observer = DrawObserver(nodes, shares, iterations)
    evaluator = make_profile_evaluator(
        checkpoint.strategy_index,
        setup,
        random_seed=derive_seed(args.seed, LABEL, "policy"),
    )
    evaluator.evaluate(
        make_deal_factory(
            setup.game_config,
            first_deck_seed=deck_seed_base(args.seed, LABEL),
            button_seat=0,
        ),
        deals=args.deals,
        observer=observer,
    )

    rows = observer.rows
    near_uniform = sum(row["near_uniform"] for row in rows)

    report: dict = {
        "checkpoint": str(args.checkpoint),
        "state": args.state,
        "iterations": iterations,
        "deals": args.deals,
        "seed": args.seed,
        "draw_buckets": len(shares),
        "played_multi_action_draw_decisions": len(rows),
        "missing_draw_decisions": observer.missing,
        "near_uniform_rate": near_uniform / len(rows),
        "tables": {},
    }

    report["tables"]["draw_order"] = table(rows, lambda row: row["order"])
    report["tables"]["expected_deals_in_bucket"] = table(
        rows,
        lambda row: bin_label(
            row["expected_deals"], EXPECTED_DEAL_BINS, inclusive=False
        ),
        [range_label(low, high) for low, high in EXPECTED_DEAL_BINS],
    )

    public_counts = Counter(row["public_node"] for row in rows)
    report["public_draw_nodes_played"] = len(public_counts)
    report["tables"]["public_node_decisions"] = table(
        rows,
        lambda row: bin_label(
            public_counts[row["public_node"]], PUBLIC_NODE_BINS,
            inclusive=False,
        ),
        [range_label(low, high) for low, high in PUBLIC_NODE_BINS],
    )

    if nodes is not None:
        update_order = [count_label(low, high) for low, high in UPDATE_BINS]
        report["tables"]["regret_updates"] = table(
            rows,
            lambda row: (
                bin_label(row["regret_updates"], UPDATE_BINS, inclusive=True)
                if "regret_updates" in row else None
            ),
            update_order,
        )
        report["tables"]["opponent_visits"] = table(
            rows,
            lambda row: (
                bin_label(row["opponent_visits"], UPDATE_BINS, inclusive=True)
                if "opponent_visits" in row else None
            ),
            update_order,
        )

        uniform_rows = [
            row for row in rows
            if row["near_uniform"] and "regret_updates" in row
        ]
        report["near_uniform_breakdown"] = {
            "decisions": len(uniform_rows),
            "no_regret_update": sum(
                row["regret_updates"] == 0 for row in uniform_rows
            ),
            "updated_but_current_still_uniform": sum(
                row["regret_updates"] > 0 and row["current_uniform"]
                for row in uniform_rows
            ),
            "updated_and_current_moved": sum(
                row["regret_updates"] > 0 and not row["current_uniform"]
                for row in uniform_rows
            ),
        }

    print(
        f"\nplayed multi-action draw decisions: {len(rows):,}  "
        f"missing: {observer.missing:,}  near-uniform: "
        f"{report['near_uniform_rate']:.2%}  draw buckets: {len(shares):,}"
    )

    titles = {
        "draw_order": "by draw order",
        "expected_deals_in_bucket": (
            "by expected training deals in the hand's bucket "
            "(bucket share x iterations)"
        ),
        "public_node_decisions": (
            "by played decisions at the same public draw node (self-play)"
        ),
        "regret_updates": "by regret updates of the training node",
        "opponent_visits": (
            "by opponent visits (strategy accumulations) of the training node"
        ),
    }

    for name, rows_of_table in report["tables"].items():
        print_table(titles[name], rows_of_table)

    if "near_uniform_breakdown" in report:
        breakdown = report["near_uniform_breakdown"]
        print("\nnear-uniform decisions:")

        for name, value in breakdown.items():
            if name != "decisions":
                print(
                    f"  {name:<36}{value:>9,}"
                    f"  ({value / max(breakdown['decisions'], 1):.1%})"
                )

    if args.out:
        Path(args.out).write_text(
            json.dumps(report, indent=2), encoding="utf-8"
        )

    return report


if __name__ == "__main__":
    main()
