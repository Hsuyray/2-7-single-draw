import random
from collections.abc import Callable, Hashable
from copy import deepcopy
from dataclasses import dataclass

from solver.bet_sizing import (
    BetSizingPolicy,
)
from solver.information_state import (
    AbstractionMode,
    InformationState,
)
from solver.legal_actions import (
    DrawActionMode,
    SolverAction,
)
from solver.postdraw_abstraction import (
    uses_relative_key,
)
from solver.single_draw_game import (
    GamePhase,
    SingleDrawGame,
)
from solver.strategy_index import (
    Strategy,
    StrategyIndex,
)
from solver.strategy_profile_evaluator import (
    StrategyProfileEvaluator,
    standard_error,
)
from solver.terminal_utility import (
    terminal_utility,
)


GameFactory = Callable[
    [],
    SingleDrawGame,
]


PureResponsePolicy = dict[
    Hashable,
    SolverAction,
]


# Maps a responder information state and its legal
# actions to a policy key. It must depend only on
# the responder's own information (the state and
# the actions), so a policy keyed by it is a legal
# strategy. Include the actions in the key: states
# sharing a key must share their legal actions.
ResponseGrouping = Callable[
    [
        InformationState,
        tuple[SolverAction, ...],
    ],
    Hashable,
]


@dataclass(frozen=True)
class SampledBestResponseResult:
    responder_seat: int

    training_deals: int
    validation_deals: int
    sweeps: int

    baseline_value: float
    response_value: float

    information_states: int
    changed_actions: int

    opponent_strategy_hits: int
    opponent_strategy_misses: int

    # Per validation deal sums of squares, for
    # standard errors. The improvement is paired:
    # response and baseline play the same deck.
    baseline_sum_squares: float = 0.0
    response_sum_squares: float = 0.0
    improvement_sum_squares: float = 0.0

    # Responder decisions in the validation
    # rollouts: taken from the learned policy, or
    # from the fallback (highest-probability
    # profile action). A tied fallback (uniform or
    # missing strategy) resolves to the first legal
    # action: fold when facing a bet, stand pat on
    # the draw.
    response_policy_decisions: int = 0
    response_fallback_decisions: int = 0
    response_fallback_tie_decisions: int = 0

    @property
    def response_fallback_share(
        self,
    ) -> float:
        total = (
            self.response_policy_decisions
            + self.response_fallback_decisions
        )

        if total == 0:
            return 0.0

        return (
            self.response_fallback_decisions
            / total
        )

    @property
    def improvement(self) -> float:
        return (
            self.response_value
            - self.baseline_value
        )

    @property
    def baseline_standard_error(
        self,
    ) -> float:
        return standard_error(
            mean=self.baseline_value,
            sum_squares=(
                self.baseline_sum_squares
            ),
            count=self.validation_deals,
        )

    @property
    def improvement_standard_error(
        self,
    ) -> float:
        return standard_error(
            mean=self.improvement,
            sum_squares=(
                self.improvement_sum_squares
            ),
            count=self.validation_deals,
        )

    @property
    def opponent_strategy_coverage(
        self,
    ) -> float:
        total = (
            self.opponent_strategy_hits
            + self.opponent_strategy_misses
        )

        if total == 0:
            return 1.0

        return (
            self.opponent_strategy_hits
            / total
        )

    @property
    def deals(self) -> int:
        """
        Backward-compatible alias used by
        earlier tests/scripts.
        """
        return self.training_deals


class SampledBestResponse:
    """
    External-sampling information-set
    response optimizer.

    This is NOT exact exploitability.

    Training:
      - initial chance/private state is sampled
      - opponent actions are sampled from the
        fixed StrategyIndex
      - responder actions are enumerated
      - sampled action values are aggregated
        by InformationState

    Evaluation:
      - uses independent held-out games
      - opponent actions are sampled
      - responder follows the learned pure
        information-set policy

    The responder never conditions its action
    on the opponent's private hand.

    Grouped mode (response_grouping given):
      - one pure action is learned per group of
        information states, so each group pools
        the samples of all its states
      - where the response has no learned action
        (validation states outside every learned
        group, and unlearned states during
        training), it plays the profile's mixed
        strategy instead of its argmax
      - the response is still a legal strategy,
        so its expected gain is a lower bound on
        the profile's exploitability

    Without response_grouping the behaviour is
    exactly the original per-information-set
    response with argmax fallback.
    """

    def __init__(
        self,
        *,
        strategy_index: StrategyIndex,
        abstraction: AbstractionMode,
        responder_seat: int,
        max_draw: int = 3,
        raise_sizes: (
            tuple[float, ...]
            | None
        ) = None,
        bet_sizing_policy: (
            BetSizingPolicy
            | None
        ) = None,
        draw_action_mode: DrawActionMode = "full",
        random_seed: int | None = None,
        response_grouping: (
            ResponseGrouping
            | None
        ) = None,
        postdraw_key: str = "exact",
        draw_bucket: str = "standard",
    ) -> None:
        if responder_seat not in {
            0,
            1,
        }:
            raise ValueError(
                "Responder seat must be "
                "zero or one."
            )

        if not (
            0
            <= max_draw
            <= 5
        ):
            raise ValueError(
                "Maximum draw must be "
                "between zero and five."
            )

        self.strategy_index = (
            strategy_index
        )

        self.abstraction = (
            abstraction
        )

        self.responder_seat = (
            responder_seat
        )

        self.opponent_seat = (
            1
            - responder_seat
        )

        self._random = random.Random(
            random_seed
        )

        self.response_grouping = (
            response_grouping
        )

        self._action_helper = (
            StrategyProfileEvaluator(
                strategy_index=(
                    strategy_index
                ),
                abstraction=(
                    abstraction
                ),
                max_draw=max_draw,
                raise_sizes=raise_sizes,
                bet_sizing_policy=(
                    bet_sizing_policy
                ),
                draw_action_mode=(
                    draw_action_mode
                ),
                random_seed=random_seed,
            )
        )

        # The evaluated strategy may use the relative postdraw key
        # (docs/proposals/ABSTRACTION-postdraw-key.md). Its seat then
        # gets that key and action menu; the responder keeps the
        # exact key and legal actions, so a coarser checkpoint does
        # not also get a coarser (weaker) responder. With the exact
        # key both seats use the same helper, as before.
        # The same holds for the coarse draw bucket
        # (docs/proposals/ABSTRACTION-draw-bucket.md): the profile's seat
        # looks draw states up with it, the responder learns with the
        # standard bucket.
        self.postdraw_key = postdraw_key
        self.draw_bucket = draw_bucket

        if postdraw_key == "exact" and draw_bucket == "standard":
            self._opponent_action_helper = (
                self._action_helper
            )
        else:
            self._opponent_action_helper = (
                StrategyProfileEvaluator(
                    strategy_index=(
                        strategy_index
                    ),
                    abstraction=(
                        abstraction
                    ),
                    max_draw=max_draw,
                    raise_sizes=raise_sizes,
                    bet_sizing_policy=(
                        bet_sizing_policy
                    ),
                    draw_action_mode=(
                        draw_action_mode
                    ),
                    random_seed=random_seed,
                    postdraw_key=postdraw_key,
                    draw_bucket=draw_bucket,
                )
            )

        self._opponent_hits = 0
        self._opponent_misses = 0

        self._response_policy_decisions = 0
        self._response_fallback_decisions = 0
        self._response_fallback_ties = 0

    def optimize(
        self,
        game_factory: GameFactory,
        *,
        deals: int,
        max_sweeps: int = 5,
        validation_game_factory: (
            GameFactory
            | None
        ) = None,
        validation_deals: int | None = None,
    ) -> SampledBestResponseResult:
        if deals <= 0:
            raise ValueError(
                "Deals must be positive."
            )

        if max_sweeps <= 0:
            raise ValueError(
                "Maximum sweeps must be "
                "positive."
            )

        if validation_game_factory is None:
            validation_game_factory = (
                game_factory
            )

        if validation_deals is None:
            validation_deals = deals

        if validation_deals <= 0:
            raise ValueError(
                "Validation deals must be "
                "positive."
            )

        self._opponent_hits = 0
        self._opponent_misses = 0

        self._response_policy_decisions = 0
        self._response_fallback_decisions = 0
        self._response_fallback_ties = 0

        policy: PureResponsePolicy = {}

        initial_policy: PureResponsePolicy = {}

        completed_sweeps = 0

        for _ in range(
            max_sweeps
        ):
            completed_sweeps += 1

            action_sums: dict[
                InformationState,
                dict[
                    SolverAction,
                    float,
                ],
            ] = {}

            action_counts: dict[
                InformationState,
                dict[
                    SolverAction,
                    int,
                ],
            ] = {}

            legal_actions_by_state: dict[
                InformationState,
                tuple[
                    SolverAction,
                    ...,
                ],
            ] = {}

            for _deal in range(
                deals
            ):
                game = deepcopy(
                    game_factory()
                )

                self._sampled_response_traversal(
                    game=game,
                    policy=policy,
                    action_sums=action_sums,
                    action_counts=action_counts,
                    legal_actions_by_state=(
                        legal_actions_by_state
                    ),
                )

            changed_this_sweep = 0

            for (
                state,
                actions,
            ) in legal_actions_by_state.items():
                if (
                    state not in policy
                    and self.response_grouping
                    is not None
                ):
                    # Grouped keys are not states;
                    # every visited group has
                    # sampled values for all its
                    # actions, so the loop below
                    # always sets an action.
                    policy[state] = None
                    initial_policy[state] = None

                if state not in policy:
                    strategy = (
                        self.strategy_index
                        .strategy_for_state(
                            state
                        )
                    )

                    initial_action = (
                        self._highest_probability_action(
                            actions=actions,
                            strategy=strategy,
                        )
                    )

                    policy[
                        state
                    ] = initial_action

                    initial_policy[
                        state
                    ] = initial_action

                best_action = (
                    policy[
                        state
                    ]
                )

                best_value = (
                    float("-inf")
                )

                for action in actions:
                    count = (
                        action_counts
                        .get(
                            state,
                            {},
                        )
                        .get(
                            action,
                            0,
                        )
                    )

                    if count <= 0:
                        continue

                    total = (
                        action_sums[
                            state
                        ][
                            action
                        ]
                    )

                    mean_value = (
                        total
                        / count
                    )

                    if (
                        mean_value
                        > best_value
                    ):
                        best_value = (
                            mean_value
                        )

                        best_action = (
                            action
                        )

                if (
                    policy[
                        state
                    ]
                    != best_action
                ):
                    policy[
                        state
                    ] = best_action

                    changed_this_sweep += 1

            if (
                changed_this_sweep
                == 0
            ):
                break

        # Evaluate CFR-vs-CFR and response-vs-CFR
        # on fresh held-out games.
        baseline_total = 0.0
        response_total = 0.0

        baseline_sum_squares = 0.0
        response_sum_squares = 0.0
        improvement_sum_squares = 0.0

        for _ in range(
            validation_deals
        ):
            base_game = deepcopy(
                validation_game_factory()
            )

            response_game = deepcopy(
                base_game
            )

            baseline_deal = (
                self._sample_profile_rollout(
                    base_game
                )
            )

            response_deal = (
                self._sample_response_rollout(
                    game=response_game,
                    policy=policy,
                )
            )

            baseline_total += baseline_deal
            response_total += response_deal

            baseline_sum_squares += (
                baseline_deal
                * baseline_deal
            )

            response_sum_squares += (
                response_deal
                * response_deal
            )

            improvement_sum_squares += (
                (
                    response_deal
                    - baseline_deal
                )
                ** 2
            )

        baseline_value = (
            baseline_total
            / validation_deals
        )

        response_value = (
            response_total
            / validation_deals
        )

        changed_actions = sum(
            1
            for (
                state,
                action,
            )
            in policy.items()
            if (
                initial_policy.get(
                    state
                )
                != action
            )
        )

        return SampledBestResponseResult(
            responder_seat=(
                self.responder_seat
            ),
            training_deals=deals,
            validation_deals=(
                validation_deals
            ),
            sweeps=(
                completed_sweeps
            ),
            baseline_value=(
                baseline_value
            ),
            response_value=(
                response_value
            ),
            information_states=(
                len(
                    policy
                )
            ),
            changed_actions=(
                changed_actions
            ),
            opponent_strategy_hits=(
                self._opponent_hits
            ),
            opponent_strategy_misses=(
                self._opponent_misses
            ),
            baseline_sum_squares=(
                baseline_sum_squares
            ),
            response_sum_squares=(
                response_sum_squares
            ),
            improvement_sum_squares=(
                improvement_sum_squares
            ),
            response_policy_decisions=(
                self._response_policy_decisions
            ),
            response_fallback_decisions=(
                self._response_fallback_decisions
            ),
            response_fallback_tie_decisions=(
                self._response_fallback_ties
            ),
        )

    def _sampled_response_traversal(
        self,
        *,
        game: SingleDrawGame,
        policy: PureResponsePolicy,
        action_sums: dict[
            InformationState,
            dict[
                SolverAction,
                float,
            ],
        ],
        action_counts: dict[
            InformationState,
            dict[
                SolverAction,
                int,
            ],
        ],
        legal_actions_by_state: dict[
            InformationState,
            tuple[
                SolverAction,
                ...,
            ],
        ],
    ) -> float:
        if (
            game.phase
            == GamePhase.COMPLETE
        ):
            return terminal_utility(
                game,
                seat=(
                    self.responder_seat
                ),
            )

        acting_seat = (
            game.acting_seat
        )

        if acting_seat is None:
            raise RuntimeError(
                "Non-terminal game has "
                "no acting player."
            )

        actions = (
            self._solver_actions(
                game
            )
        )

        if not actions:
            raise RuntimeError(
                "Non-terminal game has "
                "no legal solver actions."
            )

        state = (
            InformationState.from_game(
                game,
                observer_seat=(
                    acting_seat
                ),
                abstraction=(
                    self.abstraction
                ),
                postdraw_key=(
                    self._postdraw_key_for(
                        acting_seat
                    )
                ),
                draw_bucket=(
                    self._draw_bucket_for(
                        acting_seat
                    )
                ),
            )
        )

        if (
            acting_seat
            != self.responder_seat
        ):
            strategy = (
                self._opponent_strategy(
                    state=state,
                    actions=actions,
                )
            )

            sampled_action = (
                self._sample_action(
                    actions=actions,
                    strategy=strategy,
                )
            )

            next_game = (
                self._apply_action(
                    game=game,
                    action=sampled_action,
                )
            )

            return (
                self._sampled_response_traversal(
                    game=next_game,
                    policy=policy,
                    action_sums=action_sums,
                    action_counts=(
                        action_counts
                    ),
                    legal_actions_by_state=(
                        legal_actions_by_state
                    ),
                )
            )

        key = self._policy_key(
            state,
            actions,
        )

        existing_actions = (
            legal_actions_by_state.get(
                key
            )
        )

        if (
            existing_actions is not None
            and existing_actions
            != actions
        ):
            raise RuntimeError(
                "Same InformationState "
                "produced inconsistent "
                "legal actions."
            )

        legal_actions_by_state[
            key
        ] = actions

        state_sums = (
            action_sums.setdefault(
                key,
                {},
            )
        )

        state_counts = (
            action_counts.setdefault(
                key,
                {},
            )
        )

        action_values: dict[
            SolverAction,
            float,
        ] = {}

        for action in actions:
            next_game = (
                self._apply_action(
                    game=game,
                    action=action,
                )
            )

            action_value = (
                self._sampled_response_traversal(
                    game=next_game,
                    policy=policy,
                    action_sums=action_sums,
                    action_counts=(
                        action_counts
                    ),
                    legal_actions_by_state=(
                        legal_actions_by_state
                    ),
                )
            )

            action_values[
                action
            ] = action_value

            state_sums[
                action
            ] = (
                state_sums.get(
                    action,
                    0.0,
                )
                + action_value
            )

            state_counts[
                action
            ] = (
                state_counts.get(
                    action,
                    0,
                )
                + 1
            )

        chosen_action = (
            policy.get(
                key
            )
        )

        if (
            chosen_action
            not in actions
            and self._plays_profile_differently(
                game
            )
        ):
            # Unlearned under the relative postdraw key:
            # the response plays the profile in the
            # profile's own key and action space (its menu
            # actions need not be among the exact actions
            # above), so one profile action is played on.
            profile_game, _ = self._profile_step(
                game,
                sample=(
                    self.response_grouping
                    is not None
                ),
            )

            return (
                self._sampled_response_traversal(
                    game=profile_game,
                    policy=policy,
                    action_sums=action_sums,
                    action_counts=(
                        action_counts
                    ),
                    legal_actions_by_state=(
                        legal_actions_by_state
                    ),
                )
            )

        if (
            chosen_action
            not in actions
        ):
            strategy = (
                self.strategy_index
                .strategy_for_state(
                    state
                )
            )

            if self.response_grouping is not None:
                # Unlearned: the response plays the
                # profile here, whose value is the
                # profile-weighted mean of the
                # enumerated action values.
                weights = self._normalized_strategy(
                    actions=actions,
                    strategy=strategy,
                )

                return sum(
                    weights[action]
                    * action_values[action]
                    for action in actions
                )

            chosen_action = (
                self._highest_probability_action(
                    actions=actions,
                    strategy=strategy,
                )
            )

        return action_values[
            chosen_action
        ]

    def _sample_profile_rollout(
        self,
        game: SingleDrawGame,
    ) -> float:
        while (
            game.phase
            != GamePhase.COMPLETE
        ):
            acting_seat = (
                game.acting_seat
            )

            if acting_seat is None:
                raise RuntimeError(
                    "Non-terminal game has "
                    "no acting player."
                )

            # Both seats play the profile, each with the
            # profile's own key and actions (the responder's
            # exact view would miss relative postdraw states).
            game, _ = self._profile_step(
                game,
                sample=True,
            )

        return terminal_utility(
            game,
            seat=(
                self.responder_seat
            ),
        )

    def _sample_response_rollout(
        self,
        *,
        game: SingleDrawGame,
        policy: PureResponsePolicy,
    ) -> float:
        while (
            game.phase
            != GamePhase.COMPLETE
        ):
            acting_seat = (
                game.acting_seat
            )

            if acting_seat is None:
                raise RuntimeError(
                    "Non-terminal game has "
                    "no acting player."
                )

            actions = (
                self._solver_actions(
                    game
                )
            )

            state = (
                InformationState.from_game(
                    game,
                    observer_seat=(
                        acting_seat
                    ),
                    abstraction=(
                        self.abstraction
                    ),
                    postdraw_key=(
                        self._postdraw_key_for(
                            acting_seat
                        )
                    ),
                    draw_bucket=(
                        self._draw_bucket_for(
                            acting_seat
                        )
                    ),
                )
            )

            if (
                acting_seat
                == self.responder_seat
            ):
                action = (
                    policy.get(
                        self._policy_key(
                            state,
                            actions,
                        )
                    )
                )

                if (
                    action
                    not in actions
                    and self._plays_profile_differently(
                        game
                    )
                ):
                    # Fallback under the relative postdraw
                    # key: play the profile in its own key and
                    # action space.
                    game, tied = self._profile_step(
                        game,
                        sample=(
                            self.response_grouping
                            is not None
                        ),
                    )

                    self._response_fallback_decisions += 1

                    if tied:
                        self._response_fallback_ties += 1

                    continue

                if (
                    action
                    not in actions
                ):
                    strategy = (
                        self.strategy_index
                        .strategy_for_state(
                            state
                        )
                    )

                    if (
                        self.response_grouping
                        is not None
                    ):
                        action = self._sample_action(
                            actions=actions,
                            strategy=(
                                self._normalized_strategy(
                                    actions=actions,
                                    strategy=strategy,
                                )
                            ),
                        )

                    else:
                        action = (
                            self._highest_probability_action(
                                actions=actions,
                                strategy=strategy,
                            )
                        )

                    # Counting only; the action
                    # above is unchanged.
                    self._response_fallback_decisions += 1

                    if self._is_tied_fallback(
                        actions=actions,
                        strategy=strategy,
                    ):
                        self._response_fallback_ties += 1

                else:
                    self._response_policy_decisions += 1

            else:
                strategy = (
                    self._opponent_strategy(
                        state=state,
                        actions=actions,
                    )
                )

                action = (
                    self._sample_action(
                        actions=actions,
                        strategy=strategy,
                    )
                )

            game = (
                self._apply_action(
                    game=game,
                    action=action,
                )
            )

        return terminal_utility(
            game,
            seat=(
                self.responder_seat
            ),
        )

    def _opponent_strategy(
        self,
        *,
        state: InformationState,
        actions: tuple[
            SolverAction,
            ...,
        ],
    ) -> Strategy:
        strategy = (
            self.strategy_index
            .strategy_for_state(
                state
            )
        )

        if strategy is None:
            self._opponent_misses += 1
        else:
            self._opponent_hits += 1

        return (
            self._normalized_strategy(
                actions=actions,
                strategy=strategy,
            )
        )

    @staticmethod
    def _normalized_strategy(
        *,
        actions: tuple[
            SolverAction,
            ...,
        ],
        strategy: Strategy | None,
    ) -> Strategy:
        if strategy is None:
            probability = (
                1.0
                / len(
                    actions
                )
            )

            return {
                action: probability
                for action in actions
            }

        probabilities = {
            action: max(
                0.0,
                float(
                    strategy.get(
                        action,
                        0.0,
                    )
                ),
            )
            for action in actions
        }

        total = sum(
            probabilities.values()
        )

        if total <= 0.0:
            probability = (
                1.0
                / len(
                    actions
                )
            )

            return {
                action: probability
                for action in actions
            }

        return {
            action: (
                probability
                / total
            )
            for (
                action,
                probability,
            ) in probabilities.items()
        }

    def _policy_key(
        self,
        state: InformationState,
        actions: tuple[
            SolverAction,
            ...,
        ],
    ) -> Hashable:
        if self.response_grouping is None:
            return state

        return self.response_grouping(
            state,
            actions,
        )

    @staticmethod
    def _is_tied_fallback(
        *,
        actions: tuple[
            SolverAction,
            ...,
        ],
        strategy: Strategy | None,
    ) -> bool:
        """
        True when more than one action shares the
        highest probability, so max() picks the
        first legal action.
        """
        if len(actions) <= 1:
            return False

        normalized = (
            SampledBestResponse
            ._normalized_strategy(
                actions=actions,
                strategy=strategy,
            )
        )

        best = max(
            normalized.values()
        )

        return sum(
            1
            for value in normalized.values()
            if best - value <= 1e-12
        ) > 1

    @staticmethod
    def _highest_probability_action(
        *,
        actions: tuple[
            SolverAction,
            ...,
        ],
        strategy: Strategy | None,
    ) -> SolverAction:
        normalized = (
            SampledBestResponse
            ._normalized_strategy(
                actions=actions,
                strategy=strategy,
            )
        )

        return max(
            actions,
            key=lambda action: (
                normalized[
                    action
                ]
            ),
        )

    def _sample_action(
        self,
        *,
        actions: tuple[
            SolverAction,
            ...,
        ],
        strategy: Strategy,
    ) -> SolverAction:
        threshold = (
            self._random.random()
        )

        cumulative = 0.0

        for action in actions:
            cumulative += (
                strategy[
                    action
                ]
            )

            if threshold <= cumulative:
                return action

        return actions[-1]

    def _plays_profile_differently(
        self,
        game: SingleDrawGame,
    ) -> bool:
        """
        True where the profile's own key and actions differ from the
        responder's exact view: postdraw under the relative key, draw
        under the coarse draw bucket.
        """
        return uses_relative_key(
            game,
            self.postdraw_key,
        ) or (
            self.draw_bucket == "coarse"
            and game.phase.value == "draw"
        )

    def _profile_step(
        self,
        game: SingleDrawGame,
        *,
        sample: bool,
    ) -> tuple[SingleDrawGame, bool]:
        """
        One decision of the profile itself at the acting seat, in the
        profile's own key and action space: a sampled action (sample) or
        the highest-probability one. Returns the next game and whether
        the stored strategy was a tie (or missing) at the top.
        """
        acting_seat = game.acting_seat
        helper = self._opponent_action_helper
        actions = helper._solver_actions(game)

        if not actions:
            raise RuntimeError(
                "Non-terminal game has "
                "no legal solver actions."
            )

        state = InformationState.from_game(
            game,
            observer_seat=acting_seat,
            abstraction=self.abstraction,
            postdraw_key=self.postdraw_key,
            draw_bucket=self.draw_bucket,
        )
        strategy = self.strategy_index.strategy_for_state(state)

        if sample:
            action = self._sample_action(
                actions=actions,
                strategy=self._normalized_strategy(
                    actions=actions,
                    strategy=strategy,
                ),
            )
        else:
            action = self._highest_probability_action(
                actions=actions,
                strategy=strategy,
            )

        tied = self._is_tied_fallback(
            actions=actions,
            strategy=strategy,
        )

        return (
            helper._apply_action(
                game=game,
                action=action,
            ),
            tied,
        )

    def _postdraw_key_for(
        self,
        seat: int,
    ) -> str:
        if seat == self.responder_seat:
            return "exact"
        return self.postdraw_key

    def _draw_bucket_for(
        self,
        seat: int,
    ) -> str:
        if seat == self.responder_seat:
            return "standard"
        return self.draw_bucket

    def _helper_for(
        self,
        game: SingleDrawGame,
    ):
        if (
            game.acting_seat
            == self.responder_seat
        ):
            return self._action_helper
        return self._opponent_action_helper

    def _solver_actions(
        self,
        game: SingleDrawGame,
    ) -> tuple[
        SolverAction,
        ...,
    ]:
        return (
            self._helper_for(game)
            ._solver_actions(
                game
            )
        )

    def _apply_action(
        self,
        *,
        game: SingleDrawGame,
        action: SolverAction,
    ) -> SingleDrawGame:
        return (
            self._helper_for(game)
            ._apply_action(
                game=game,
                action=action,
            )
        )