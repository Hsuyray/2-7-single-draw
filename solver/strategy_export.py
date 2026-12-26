"""
Which strategy a checkpoint stores (B3, day80).

A checkpoint normally stores the trainer's average strategy at every
information set ("average"). "postdraw_current" stores the current
regret-matching strategy at postdraw betting nodes whose regret update count
is below a threshold (default: every postdraw node) and the average strategy
everywhere else. Training is unchanged: this only decides what is written out,
so it is not a training setting and a resume may change it.

Why: postdraw nodes get 1-5 regret updates, so their average strategy stays
near its early, near-uniform iterations, while the current strategy already
avoids the worst errors (`docs/B3_POSTDRAW_BUCKETS.md` 4.2). Fast 40k cloud run:
head-to-head +0.39 +- 0.14 for postdraw_current
(`docs/proposals/CFR-postdraw-current-strategy.md` section 6).

"draw_current" (day83) stores the current strategy at draw nodes whose
average strategy is still exactly uniform (within NEAR_UNIFORM_TOLERANCE, the
A2 Q3 test) while the current strategy has moved off uniform, and the average
everywhere else. There the average carries no information: under simple
averaging every opponent visit came before the regrets moved, so the current
strategy is the only learned signal (`scripts/diagnose_draw_phase.py`, case
(c): 48% of the near-uniform played draw decisions at 32k;
`docs/proposals/CFR-draw-current-strategy.md`).

The checkpoint schema (v3) has no field for this; the export mode is recorded
by the caller (summary file / manifest), not in the checkpoint.
"""

from __future__ import annotations

import math

from solver.strategy_index import StrategyIndex

STRATEGY_EXPORTS = (
    "average",
    "postdraw_current",
    "draw_current",
)

DEFAULT_STRATEGY_EXPORT = "average"

POSTDRAW_PHASE = "postdraw_betting"

DRAW_PHASE = "draw"

# Same as solver.checkpoint_evaluation.NEAR_UNIFORM_TOLERANCE (tested).
NEAR_UNIFORM_TOLERANCE = 1e-6


def phase_of(state) -> str:
    return getattr(state.phase, "value", str(state.phase))


def postdraw_current_strategies(
    trainer,
    threshold: float = math.inf,
) -> tuple[dict, int]:
    """
    The trainer's average strategies, with every postdraw betting node whose
    regret update count is below threshold replaced by its current strategy.
    Returns (strategies, number of nodes replaced).
    """
    strategies = trainer.average_strategies()
    replaced = 0

    for state, node in trainer.node_store.nodes.items():
        if phase_of(state) != POSTDRAW_PHASE:
            continue

        if node.regret_update_count >= threshold:
            continue

        if state not in strategies:
            continue

        strategies[state] = node.current_strategy()
        replaced += 1

    return strategies, replaced


def is_uniform(strategy: dict) -> bool:
    uniform = 1.0 / len(strategy)
    return all(
        abs(float(value) - uniform) <= NEAR_UNIFORM_TOLERANCE
        for value in strategy.values()
    )


def draw_current_strategies(trainer) -> tuple[dict, int]:
    """
    The trainer's average strategies, with every draw node whose average is
    still uniform but whose current strategy is not replaced by its current
    strategy. Returns (strategies, number of nodes replaced).
    """
    strategies = trainer.average_strategies()
    replaced = 0

    for state, node in trainer.node_store.nodes.items():
        if phase_of(state) != DRAW_PHASE or state not in strategies:
            continue

        if len(node.actions) < 2 or not is_uniform(strategies[state]):
            continue

        current = node.current_strategy()

        if is_uniform(current):
            continue

        strategies[state] = current
        replaced += 1

    return strategies, replaced


def export_strategy_index(
    trainer,
    mode: str = DEFAULT_STRATEGY_EXPORT,
    threshold: float = math.inf,
) -> tuple[StrategyIndex, int]:
    """
    The strategy index a checkpoint stores under this export mode, and the
    number of nodes not on their average strategy. "average" is exactly
    trainer.strategy_index().
    """
    if mode == "average":
        return trainer.strategy_index(), 0

    if mode == "postdraw_current":
        strategies, replaced = postdraw_current_strategies(
            trainer,
            threshold,
        )
        return StrategyIndex.from_strategies(strategies), replaced

    if mode == "draw_current":
        strategies, replaced = draw_current_strategies(trainer)
        return StrategyIndex.from_strategies(strategies), replaced

    raise ValueError(
        f"Unknown strategy export {mode!r}; expected one of "
        f"{STRATEGY_EXPORTS}."
    )
