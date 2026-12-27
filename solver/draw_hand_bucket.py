from collections import Counter
from dataclasses import dataclass, replace

from solver.canonical_hand import RANK_ORDER
from solver.hand import Hand


@dataclass(frozen=True)
class DrawHandBucket:
    rank_classes: tuple[int, ...]
    rank_multiplicities: tuple[int, ...]
    pair_classes: tuple[int, ...]
    trip_classes: tuple[int, ...]
    quad_classes: tuple[int, ...]
    unique_rank_count: int
    flush_risk_positions: tuple[bool, ...]
    is_straight: bool
    is_flush: bool


def draw_bucket_card_ordering(
    hand: Hand,
) -> tuple[int, ...]:
    """
    Return original Hand.cards indices in the
    deterministic ordering used by the draw
    bucket abstraction.

    Example:

        bucket_to_original[0]

    gives the original Hand.cards index of the
    first bucket-canonical card.
    """
    if len(hand.cards) != 5:
        raise ValueError(
            "Draw-hand abstraction requires "
            "exactly five cards."
        )

    suit_counts = Counter(
        card.suit
        for card in hand.cards
    )

    dominant_suit, dominant_count = max(
        suit_counts.items(),
        key=lambda item: (
            item[1],
            item[0],
        ),
    )

    flush_relevant = (
        dominant_count >= 4
    )

    return tuple(
        sorted(
            range(
                len(hand.cards)
            ),
            key=lambda index: (
                RANK_ORDER[
                    hand.cards[index].rank
                ],
                (
                    0
                    if (
                        flush_relevant
                        and hand.cards[index].suit
                        == dominant_suit
                    )
                    else 1
                ),
                hand.cards[index].suit,
                index,
            ),
        )
    )


def draw_hand_bucket(
    hand: Hand,
) -> DrawHandBucket:
    if len(hand.cards) != 5:
        raise ValueError(
            "Draw-hand abstraction requires "
            "exactly five cards."
        )

    bucket_to_original = (
        draw_bucket_card_ordering(
            hand
        )
    )

    ordered_cards = tuple(
        hand.cards[
            original_index
        ]
        for original_index
        in bucket_to_original
    )

    rank_values = tuple(
        RANK_ORDER[
            card.rank
        ]
        for card in ordered_cards
    )

    rank_classes = tuple(
        _rank_class(
            rank
        )
        for rank in rank_values
    )

    exact_rank_counts = Counter(
        rank_values
    )

    suit_counts = Counter(
        card.suit
        for card in hand.cards
    )

    dominant_suit, dominant_count = max(
        suit_counts.items(),
        key=lambda item: (
            item[1],
            item[0],
        ),
    )

    flush_relevant = (
        dominant_count >= 4
    )

    return DrawHandBucket(
        rank_classes=rank_classes,
        rank_multiplicities=tuple(
            exact_rank_counts[
                rank
            ]
            for rank in rank_values
        ),
        pair_classes=tuple(
            sorted(
                _rank_class(
                    rank
                )
                for rank, count
                in exact_rank_counts.items()
                if count == 2
            )
        ),
        trip_classes=tuple(
            sorted(
                _rank_class(
                    rank
                )
                for rank, count
                in exact_rank_counts.items()
                if count == 3
            )
        ),
        quad_classes=tuple(
            sorted(
                _rank_class(
                    rank
                )
                for rank, count
                in exact_rank_counts.items()
                if count == 4
            )
        ),
        unique_rank_count=len(
            exact_rank_counts
        ),
        flush_risk_positions=tuple(
            (
                flush_relevant
                and card.suit
                == dominant_suit
            )
            for card in ordered_cards
        ),
        is_straight=_is_straight(
            rank_values
        ),
        is_flush=(
            dominant_count == 5
        ),
    )


def _rank_class(
    rank: int,
) -> int:
    """
    Classes:
        2-3   -> 0
        4-5   -> 1
        6-7   -> 2
        8-9   -> 3
        T-J   -> 4
        Q-K-A -> 5
    """
    if rank <= 3:
        return 0

    if rank <= 5:
        return 1

    if rank <= 7:
        return 2

    if rank <= 9:
        return 3

    if rank <= 11:
        return 4

    return 5


def _is_straight(
    rank_values: tuple[
        int,
        ...,
    ],
) -> bool:
    unique_ranks = sorted(
        set(
            rank_values
        )
    )

    if len(unique_ranks) != 5:
        return False

    return all(
        (
            unique_ranks[
                index + 1
            ]
            - unique_ranks[
                index
            ]
            == 1
        )
        for index in range(4)
    )


# Draw-phase bucket granularity (day83; docs/proposals/ABSTRACTION-draw-bucket.md).
# "standard" (default) is draw_hand_bucket unchanged. "coarse" (K3) is used for
# the draw phase only: it forgets which positions are 4-flush cards and, in
# hands with a pair or better, merges rank classes T-J (4) and Q-K-A (5). The
# card ordering, and so the meaning of every discard action, is unchanged.
DRAW_BUCKET_MODES: tuple[str, ...] = (
    "standard",
    "coarse",
)

HIGH_RANK_CLASS = 4


def validate_draw_bucket(mode: str) -> None:
    if mode not in DRAW_BUCKET_MODES:
        raise ValueError(
            f"Unknown draw bucket {mode!r}; expected one of "
            f"{DRAW_BUCKET_MODES}."
        )


def coarse_draw_bucket(
    bucket: DrawHandBucket,
) -> DrawHandBucket:
    def merge_high(classes: tuple[int, ...]) -> tuple[int, ...]:
        return tuple(min(value, HIGH_RANK_CLASS) for value in classes)

    coarse = replace(
        bucket,
        flush_risk_positions=(False,) * len(bucket.flush_risk_positions),
    )

    if bucket.unique_rank_count == len(bucket.rank_classes):
        return coarse

    return replace(
        coarse,
        rank_classes=merge_high(bucket.rank_classes),
        pair_classes=tuple(sorted(merge_high(bucket.pair_classes))),
        trip_classes=tuple(sorted(merge_high(bucket.trip_classes))),
        quad_classes=tuple(sorted(merge_high(bucket.quad_classes))),
    )
