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

The checkpoint schema (v3) has no field for this; the export mode is recorded
by the caller (summary file / manifest), not in the checkpoint.
"""

from __future__ import annotations

import math

from solver.strategy_index import StrategyIndex

STRATEGY_EXPORTS = (
    "average",
    "postdraw_current",
)

DEFAULT_STRATEGY_EXPORT = "average"

POSTDRAW_PHASE = "postdraw_betting"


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

    raise ValueError(
        f"Unknown strategy export {mode!r}; expected one of "
        f"{STRATEGY_EXPORTS}."
    )
