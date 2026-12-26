"""
Write a strategy checkpoint from a saved training state (B3, day80).

A training state (`--state-output`, e.g. `solutions/<id>/training.state.gz`)
holds the whole trainer, so any checkpoint export mode can be written from it
without training again (`solver/strategy_export.py`):

- average: the average strategy everywhere; identical to the checkpoint the
  training run wrote at the same iteration count.
- postdraw_current: postdraw betting nodes with fewer than --threshold regret
  updates (default: all) use the current regret-matching strategy.
- draw_current: draw nodes whose average is still exactly uniform but whose
  current strategy moved use the current strategy (--threshold ignored).

Also writes <output>.export.json (state, iterations, mode, threshold, nodes
replaced), because the checkpoint schema (v3) has no field for the mode.

--verify-average CKPT checks that the state's average strategy equals that
checkpoint's strategies exactly (same information sets, same probabilities),
i.e. the state really is the one that checkpoint came from.

Example (laptop, the ds4 64k state):
    python -m scripts.export_checkpoint \\
        solutions/hu_d5_full_bucket_s20_e70s_ds4/training.state.gz \\
        --strategy-export postdraw_current \\
        --output experiments/postdraw_current_full/ds4_064000_postdraw_current.chk.gz \\
        --verify-average solutions/hu_d5_full_bucket_s20_e70s_ds4/strategy_064000.chk.gz
"""

from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path
from time import perf_counter

PROJECT_ROOT = Path(__file__).resolve().parents[1]

if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from solver.strategy_checkpoint import (  # noqa: E402
    load_strategy_checkpoint,
    save_strategy_checkpoint,
)
from solver.strategy_export import (  # noqa: E402
    DEFAULT_STRATEGY_EXPORT,
    STRATEGY_EXPORTS,
    export_strategy_index,
)
from solver.training_run import load_training_state  # noqa: E402


def strategy_differences(expected, actual) -> int:
    """Information sets whose strategies differ (or exist in only one)."""
    expected_map = dict(expected.strategies().items())
    actual_map = dict(actual.strategies().items())
    differing = len(set(expected_map) ^ set(actual_map))

    for state in set(expected_map) & set(actual_map):
        if expected_map[state] != actual_map[state]:
            differing += 1

    return differing


def export_summary_path(output: Path) -> Path:
    return output.with_name(output.name + ".export.json")


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(
        description=__doc__.split("\n")[1]
    )
    parser.add_argument("state", type=Path)
    parser.add_argument(
        "--strategy-export",
        choices=STRATEGY_EXPORTS,
        default=DEFAULT_STRATEGY_EXPORT,
    )
    parser.add_argument(
        "--threshold",
        type=float,
        default=math.inf,
        help="postdraw_current: replace postdraw nodes with fewer "
             "regret updates than this (default: all).",
    )
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--verify-average", type=Path, default=None)
    args = parser.parse_args(argv)

    started = perf_counter()
    state = load_training_state(args.state)
    trainer = state.trainer
    print(f"loaded {args.state}: {trainer.completed_iterations:,} "
          f"iterations, {len(trainer.node_store):,} nodes "
          f"({perf_counter() - started:.0f} s)")

    if args.verify_average is not None:
        loaded = load_strategy_checkpoint(args.verify_average)
        differing = strategy_differences(
            loaded.strategy_index,
            trainer.strategy_index(),
        )
        if (
            loaded.metadata.completed_iterations
            != trainer.completed_iterations
            or differing
        ):
            print(f"VERIFY FAILED: {args.verify_average} has "
                  f"{loaded.metadata.completed_iterations:,} iterations, "
                  f"{differing:,} information sets differ from the "
                  f"state's average strategy.")
            return 1
        print(f"verified: state average == {args.verify_average} "
              f"({len(loaded.strategy_index):,} information sets)")
        del loaded

    index, replaced = export_strategy_index(
        trainer,
        args.strategy_export,
        args.threshold,
    )
    args.output.parent.mkdir(parents=True, exist_ok=True)
    save_strategy_checkpoint(
        args.output,
        strategy_index=index,
        metadata=trainer.checkpoint_metadata(),
    )

    summary = {
        "state": str(args.state),
        "output": str(args.output),
        "iterations": trainer.completed_iterations,
        "strategy_export": args.strategy_export,
        "threshold": args.threshold,
        "information_sets": len(index),
        "nodes_replaced": replaced,
        "verified_average_against": (
            None if args.verify_average is None
            else str(args.verify_average)
        ),
        "seconds": round(perf_counter() - started, 1),
    }
    export_summary_path(args.output).write_text(
        json.dumps(summary, indent=2) + "\n",
        encoding="utf-8",
    )
    print(json.dumps(summary, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
