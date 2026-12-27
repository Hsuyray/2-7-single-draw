"""
Static measurement of draw-bucket coarsenings (day83;
docs/proposals/ABSTRACTION-draw-bucket.md section 2).

No checkpoint needed. For every candidate key it reports, over all
C(52, 5) hands:

- buckets: number of distinct keys;
- effective: exp(entropy) of the hand-weighted key distribution;
- rare mass: share of hands in keys expected fewer than 20 (and 5) times
  in --iterations deals (key share x iterations).

With --loss-hands N it also samples N hands and, for each of the 32
discards (positions in the draw-bucket card ordering, as the trainer's
draw actions), computes the exact probability of ending 9-low or better
(hand_classes.draw_outcome_counts). Every hand in a key then plays the
discard that is best for the key as a whole; the report gives the mean
probability lost and the share of hands not on their own best discard.
This is only a proxy (no stand vs draw value beyond 9-low, no opponent
range). It is slow: ~430 s for 6,000 hands.

Usage:
    python -m scripts.ablate_draw_bucket
    python -m scripts.ablate_draw_bucket --loss-hands 6000
"""

from __future__ import annotations

import argparse
import itertools
import math
import random
import sys
from collections import Counter, defaultdict
from dataclasses import replace
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from solver.draw_hand_bucket import (  # noqa: E402
    HIGH_RANK_CLASS,
    coarse_draw_bucket,
    draw_bucket_card_ordering,
    draw_hand_bucket,
)
from solver.hand import Hand  # noqa: E402
from solver.hand_classes import draw_outcome_counts  # noqa: E402
from solver.hand_universe import standard_deck_cards  # noqa: E402


def drop_flush_positions(bucket):
    return replace(
        bucket,
        flush_risk_positions=(False,) * len(bucket.flush_risk_positions),
    )


def merge_high_when_paired(bucket):
    if bucket.unique_rank_count == len(bucket.rank_classes):
        return bucket

    def merge(classes):
        return tuple(sorted(min(value, HIGH_RANK_CLASS) for value in classes))

    return replace(
        bucket,
        rank_classes=tuple(
            min(value, HIGH_RANK_CLASS) for value in bucket.rank_classes
        ),
        pair_classes=merge(bucket.pair_classes),
        trip_classes=merge(bucket.trip_classes),
        quad_classes=merge(bucket.quad_classes),
    )


CANDIDATES = {
    "K0 standard": lambda bucket: bucket,
    "K1 drop 4-flush positions": drop_flush_positions,
    "K2 paired: merge T-J, Q-K-A": merge_high_when_paired,
    "K3 coarse (K1 + K2)": coarse_draw_bucket,
}

DISCARDS = [
    subset
    for size in range(6)
    for subset in itertools.combinations(range(5), size)
]


def all_hand_buckets() -> Counter:
    counts: Counter = Counter()
    for cards in itertools.combinations(standard_deck_cards(), 5):
        counts[draw_hand_bucket(Hand(cards))] += 1
    return counts


def bucket_table(base: Counter, iterations: int) -> list[dict]:
    total = sum(base.values())
    rows = []
    for name, key in CANDIDATES.items():
        merged: Counter = Counter()
        for bucket, count in base.items():
            merged[key(bucket)] += count
        shares = [count / total for count in merged.values()]
        rows.append({
            "candidate": name,
            "buckets": len(merged),
            "effective": math.exp(-sum(p * math.log(p) for p in shares)),
            "rare_lt_20": sum(p for p in shares if p * iterations < 20),
            "rare_lt_5": sum(p for p in shares if p * iterations < 5),
        })
    return rows


def nine_low_or_better(outcome: str) -> bool:
    return outcome.startswith("made_") and outcome[5:6] in "789"


def discard_values(hand: Hand) -> dict:
    order = draw_bucket_card_ordering(hand)
    values = {}
    for subset in DISCARDS:
        outcomes, total = draw_outcome_counts(
            hand, tuple(order[position] for position in subset)
        )
        values[subset] = sum(
            count for outcome, count in outcomes.items()
            if nine_low_or_better(outcome)
        ) / total
    return values


def loss_table(hand_count: int, seed: int) -> list[dict]:
    rng = random.Random(seed)
    deck = list(standard_deck_cards())
    hands = [Hand(tuple(rng.sample(deck, 5))) for _ in range(hand_count)]
    values = [discard_values(hand) for hand in hands]
    buckets = [draw_hand_bucket(hand) for hand in hands]
    rows = []
    for name, key in CANDIDATES.items():
        groups = defaultdict(list)
        for index, bucket in enumerate(buckets):
            groups[key(bucket)].append(index)
        lost = 0.0
        off_best = 0
        for members in groups.values():
            shared = max(
                DISCARDS,
                key=lambda subset: sum(values[i][subset] for i in members),
            )
            for i in members:
                best = max(values[i].values())
                lost += best - values[i][shared]
                off_best += values[i][shared] < best - 1e-12
        rows.append({
            "candidate": name,
            "groups": len(groups),
            "mean_loss": lost / hand_count,
            "off_own_best": off_best / hand_count,
        })
    return rows


def main(argv=None) -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--iterations", type=int, default=32000)
    parser.add_argument("--loss-hands", type=int, default=0)
    parser.add_argument("--seed", type=int, default=1)
    args = parser.parse_args(argv)

    print(f"Draw buckets over all hands (rare: expected deals in "
          f"{args.iterations:,} iterations)")
    print(f"{'candidate':<30}{'buckets':>8}{'effective':>10}"
          f"{'rare<20':>9}{'rare<5':>8}")
    for row in bucket_table(all_hand_buckets(), args.iterations):
        print(f"{row['candidate']:<30}{row['buckets']:>8}"
              f"{row['effective']:>10.0f}{row['rare_lt_20']:>9.1%}"
              f"{row['rare_lt_5']:>8.1%}")

    if args.loss_hands:
        print(f"\nInformation-loss proxy (P(9-low or better), "
              f"{args.loss_hands:,} sampled hands, seed {args.seed})")
        print(f"{'candidate':<30}{'groups':>8}{'mean loss':>11}"
              f"{'off own best':>14}")
        for row in loss_table(args.loss_hands, args.seed):
            print(f"{row['candidate']:<30}{row['groups']:>8}"
                  f"{row['mean_loss']:>11.4f}{row['off_own_best']:>14.1%}")


if __name__ == "__main__":
    main()
