"""
Postdraw current-strategy export experiment (B3, day79).

Failure mode: postdraw information sets get 1-5 regret updates, so the
average strategy stays close to its early near-uniform iterations (strong
hands still fold ~0.39 to a bet), while the current regret-matching strategy
already avoids those errors (fold ~0.01) (`docs/B3_POSTDRAW_BUCKETS.md` 4.2).

This trains one run and saves, from the same trainer, two checkpoints that
differ only in the postdraw strategies written out:

- <out>/average.chk.gz: the normal checkpoint (average strategy everywhere);
- <out>/postdraw_current.chk.gz: postdraw betting nodes whose regret update
  count is below --threshold use the current (regret-matching) strategy;
  every other node keeps its average strategy.

No trainer code changes; the training run is identical for both. Compare the
two with A2 (head-to-head via --previous) and the postdraw diagnostics.

Example:
    python -m scripts.export_postdraw_current_strategy --iterations 40000 \
        --out experiments/postdraw_current
"""

import argparse
import json
import sys
from pathlib import Path
from time import perf_counter

PROJECT_ROOT = Path(__file__).resolve().parents[1]

if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from scripts.train_weighting_variant import build_trainer  # noqa: E402
from solver.single_draw_game import SingleDrawGame  # noqa: E402
from solver.strategy_checkpoint import save_strategy_checkpoint  # noqa: E402
from solver.strategy_index import StrategyIndex  # noqa: E402

POSTDRAW = "postdraw_betting"


def phase_of(state) -> str:
    return getattr(state.phase, "value", str(state.phase))


def hybrid_strategies(trainer, threshold: float) -> tuple[dict, int]:
    """Average strategies, with low-update postdraw nodes replaced."""
    strategies = trainer.average_strategies()
    replaced = 0
    for state, node in trainer.node_store.nodes.items():
        if phase_of(state) != POSTDRAW:
            continue
        if node.regret_update_count >= threshold:
            continue
        if state not in strategies:
            continue
        strategies[state] = node.current_strategy()
        replaced += 1
    return strategies, replaced


def main(argv=None) -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[1])
    parser.add_argument("--iterations", type=int, required=True)
    parser.add_argument("--threshold", type=float, default=float("inf"),
                        help="Replace postdraw nodes with fewer regret "
                             "updates than this (default: all).")
    parser.add_argument("--bet-sizing", default="fast",
                        choices=("fast", "full"))
    parser.add_argument("--draw-action-sampling", type=int, default=4)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--out", required=True)
    args = parser.parse_args(argv)

    trainer, config = build_trainer(argparse.Namespace(
        stack=20.0, max_draw=5, abstraction="bucket",
        bet_sizing=args.bet_sizing, seed=args.seed,
        average_mode="simple", iteration_weighting="uniform",
        draw_action_sampling=args.draw_action_sampling,
        postdraw_action_sampling=0,
    ))

    counter = 0

    def factory() -> SingleDrawGame:
        nonlocal counter
        counter += 1
        return SingleDrawGame(config=config, button_seat=0,
                              deck_seed=args.seed + counter)

    started = perf_counter()
    trainer.train(factory, iterations=args.iterations)
    elapsed = perf_counter() - started

    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    trainer.save_checkpoint(out / "average.chk.gz")
    strategies, replaced = hybrid_strategies(trainer, args.threshold)
    save_strategy_checkpoint(
        out / "postdraw_current.chk.gz",
        strategy_index=StrategyIndex.from_strategies(strategies),
        metadata=trainer.checkpoint_metadata(),
    )

    postdraw_nodes = sum(1 for s in trainer.node_store.nodes
                         if phase_of(s) == POSTDRAW)
    summary = {
        "iterations": args.iterations,
        "bet_sizing": args.bet_sizing,
        "draw_action_sampling": args.draw_action_sampling,
        "seed": args.seed,
        "threshold": args.threshold,
        "train_seconds": round(elapsed, 1),
        "nodes": len(trainer.node_store),
        "postdraw_nodes": postdraw_nodes,
        "postdraw_nodes_replaced": replaced,
    }
    (out / "summary.json").write_text(json.dumps(summary, indent=2) + "\n",
                                      encoding="utf-8")
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
