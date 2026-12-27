from dataclasses import dataclass

from solver.draw_hand_bucket import (
    coarse_draw_bucket,
    draw_hand_bucket,
    validate_draw_bucket,
)
from solver.hand import Hand
from solver.hand_abstraction import (
    exact_hand_key,
)
from solver.information_state import (
    AbstractionMode,
    PrivateHandKey,
)
from solver.postdraw_strength_bucket import (
    postdraw_strength_bucket,
)
from solver.single_draw_game import (
    GamePhase,
)


@dataclass(frozen=True)
class HandStrategyResolver:
    abstraction: AbstractionMode

    # "coarse" for checkpoints trained with --draw-bucket coarse: draw-phase
    # keys then use coarse_draw_bucket, as InformationState.from_game does.
    draw_bucket: str = "standard"

    def resolve(
        self,
        *,
        hand: Hand,
        phase: GamePhase,
    ) -> PrivateHandKey:
        if self.abstraction == "exact":
            return exact_hand_key(
                hand
            )

        if self.abstraction == "bucket":
            if (
                phase
                == GamePhase.POSTDRAW_BETTING
            ):
                return postdraw_strength_bucket(
                    hand
                )

            validate_draw_bucket(
                self.draw_bucket
            )

            bucket = draw_hand_bucket(
                hand
            )

            if (
                self.draw_bucket == "coarse"
                and phase == GamePhase.DRAW
            ):
                return coarse_draw_bucket(
                    bucket
                )

            return bucket

        raise ValueError(
            "Unknown abstraction mode."
        )