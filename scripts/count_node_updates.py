"""
Regret / strategy update counts per phase from training states (B3, day80).

Mechanism check for the relative postdraw key
(`docs/proposals/ABSTRACTION-postdraw-key.md` section 7): with the same
iterations, the relative key should raise the median number of regret updates
per postdraw information set by at least 3x over the exact key. Reads one or
more `--state-output` files and prints, per phase: information sets, median and
mean regret updates, share below 3 updates, and the visit-weighted median
(the update count at the information set a random visit lands in, which tracks
the decisions actually played better than the plain median).

    python -m scripts.count_node_updates exact.state.gz relative.state.gz
"""

from __future__ import annotations

import argparse
import json
from collections import defaultdict
from pathlib import Path
from statistics import median

from solver.strategy_export import phase_of
from solver.training_run import load_training_state

LOW_UPDATES = 3


def weighted_median(pairs: list[tuple[int, int]]) -> float:
    """Median of value under weight; pairs are (value, weight)."""
    total = sum(weight for _, weight in pairs)

    if total <= 0:
        return 0.0

    running = 0

    for value, weight in sorted(pairs):
        running += weight

        if 2 * running >= total:
            return float(value)

    return float(sorted(pairs)[-1][0])


def phase_counts(trainer) -> dict:
    by_phase: dict[str, list] = defaultdict(list)

    for state, node in trainer.node_store.nodes.items():
        by_phase[phase_of(state)].append(node)

    result = {}

    for phase, nodes in sorted(by_phase.items()):
        updates = [node.regret_update_count for node in nodes]
        result[phase] = {
            "info_sets": len(nodes),
            "regret_updates_median": median(updates),
            "regret_updates_mean": sum(updates) / len(updates),
            f"share_below_{LOW_UPDATES}": (
                sum(1 for value in updates if value < LOW_UPDATES)
                / len(updates)
            ),
            "regret_updates_visit_weighted_median": weighted_median(
                [
                    (node.regret_update_count, node.visit_count)
                    for node in nodes
                ]
            ),
            "visits_total": sum(node.visit_count for node in nodes),
        }

    return result


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[1])
    parser.add_argument("states", nargs="+")
    parser.add_argument("--out", default=None)
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    report = {}

    for path in args.states:
        state = load_training_state(path)
        trainer = state.trainer
        report[path] = {
            "iterations": trainer.completed_iterations,
            "postdraw_key": getattr(trainer, "postdraw_key", "exact"),
            "phases": phase_counts(trainer),
        }

    for path, entry in report.items():
        print(
            f"{path}  iterations={entry['iterations']:,}  "
            f"postdraw_key={entry['postdraw_key']}"
        )
        print(
            f"  {'phase':<18}{'info sets':>11}{'median':>8}{'mean':>8}"
            f"{'<3':>8}{'visit-wtd med':>15}"
        )

        for phase, row in entry["phases"].items():
            print(
                f"  {phase:<18}{row['info_sets']:>11,}"
                f"{row['regret_updates_median']:>8.1f}"
                f"{row['regret_updates_mean']:>8.2f}"
                f"{row[f'share_below_{LOW_UPDATES}']:>8.1%}"
                f"{row['regret_updates_visit_weighted_median']:>15.1f}"
            )

    if args.out:
        Path(args.out).write_text(
            json.dumps(report, indent=2), encoding="utf-8"
        )


if __name__ == "__main__":
    main()
