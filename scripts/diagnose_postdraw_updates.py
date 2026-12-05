"""
Postdraw update diagnostic for draw-action sampling (day78).

Trains one external-sampling run (simple averaging, fast sizing by default)
for a fixed wall-clock budget, then plays self-play deals with the average
strategy and, for every decision actually played, reads the training node:
how many regret updates (traverser visits) and average-strategy updates
(opponent visits) it received, and whether its average is still exactly
uniform. Compare runs with --draw-action-sampling 0 and 4 at the same budget.

Also counts, during training, the traverser's postdraw regret updates split
by the importance weight of the subtree they sit in (1 = no sampled draw
action above, > 1 = below a draw action kept with probability < 1).

Example:
    python -m scripts.diagnose_postdraw_updates --draw-action-sampling 4 \
        --seconds 1200 --out experiments/draw_sampling/postdraw_k4.json
"""

import argparse
import json
import statistics
import sys
import tempfile
from collections import Counter, defaultdict
from pathlib import Path
from time import perf_counter

PROJECT_ROOT = Path(__file__).resolve().parents[1]

if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from scripts.train_weighting_variant import build_trainer  # noqa: E402
from solver.cfr_trainer import CFRTrainer, GamePhase  # noqa: E402
from solver.checkpoint_evaluation import (  # noqa: E402
    _is_near_uniform,
    evaluate_coverage,
    setup_from_metadata,
)
from solver.single_draw_game import SingleDrawGame  # noqa: E402
from solver.strategy_checkpoint import load_strategy_checkpoint  # noqa: E402


def parse_args(argv=None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[1])
    parser.add_argument("--draw-action-sampling", type=int, default=0)
    parser.add_argument("--postdraw-action-sampling", type=int, default=0)
    parser.add_argument("--save-checkpoint", default=None,
                        help="Also save the trained checkpoint here.")
    parser.add_argument("--seconds", type=float, required=True,
                        help="Training wall-clock budget.")
    parser.add_argument("--chunk", type=int, default=100,
                        help="Iterations between budget checks.")
    parser.add_argument("--bet-sizing", default="fast",
                        choices=("fast", "full"))
    parser.add_argument("--deals", type=int, default=5000)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--out", required=True)
    return parser.parse_args(argv)


def phase_of(state) -> str:
    return getattr(state.phase, "value", str(state.phase))


def main(argv=None) -> None:
    args = parse_args(argv)

    trainer, config = build_trainer(argparse.Namespace(
        stack=20.0, max_draw=5, abstraction="bucket",
        bet_sizing=args.bet_sizing, seed=args.seed,
        average_mode="simple", iteration_weighting="uniform",
        draw_action_sampling=args.draw_action_sampling,
        postdraw_action_sampling=args.postdraw_action_sampling,
    ))

    # Postdraw regret updates by subtree weight (instrumentation only:
    # wraps the traverser call, does not change what it computes).
    weight_counts: Counter = Counter()
    original = CFRTrainer._external_sampling_cfr

    def instrumented(self, *, game, traversing_seat, traverser_reach,
                     sample_weight=1.0, **kwargs):
        if (game.phase == GamePhase.POSTDRAW_BETTING
                and game.acting_seat == traversing_seat):
            weight_counts["unweighted" if sample_weight == 1.0
                          else "weighted"] += 1
        return original(self, game=game, traversing_seat=traversing_seat,
                        traverser_reach=traverser_reach,
                        sample_weight=sample_weight, **kwargs)

    CFRTrainer._external_sampling_cfr = instrumented

    counter = 0

    def factory() -> SingleDrawGame:
        nonlocal counter
        counter += 1
        return SingleDrawGame(config=config, button_seat=0,
                              deck_seed=args.seed + counter)

    started = perf_counter()
    iterations = 0
    while perf_counter() - started < args.seconds:
        trainer.train(factory, iterations=args.chunk)
        iterations += args.chunk
    elapsed = perf_counter() - started
    CFRTrainer._external_sampling_cfr = original

    # Per-phase totals over every stored node.
    totals = defaultdict(lambda: Counter())
    for state, node in trainer.node_store.nodes.items():
        phase = phase_of(state)
        totals[phase]["nodes"] += 1
        totals[phase]["regret_updates"] += node.regret_update_count
        totals[phase]["strategy_updates"] += node.strategy_update_count

    if args.save_checkpoint:
        Path(args.save_checkpoint).parent.mkdir(parents=True, exist_ok=True)
        trainer.save_checkpoint(Path(args.save_checkpoint))
        loaded = load_strategy_checkpoint(Path(args.save_checkpoint))
    else:
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "diag.chk.gz"
            trainer.save_checkpoint(path)
            loaded = load_strategy_checkpoint(path)
    setup = setup_from_metadata(loaded.metadata)
    _, visits = evaluate_coverage(
        loaded.strategy_index, setup, deals=args.deals, seed=2027, top=0,
    )

    played = defaultdict(list)
    for state, count in visits.items():
        node = trainer.node_store.get(state)
        if node is None or len(node.actions) < 2:
            continue
        played[phase_of(state)].append((count, node))

    report = {
        "draw_action_sampling": args.draw_action_sampling,
        "postdraw_action_sampling": args.postdraw_action_sampling,
        "bet_sizing": args.bet_sizing,
        "iterations": iterations,
        "elapsed_s": round(elapsed, 1),
        "nodes": len(trainer.node_store),
        "postdraw_traverser_visits_by_subtree_weight": dict(weight_counts),
        "phases": {},
    }

    for phase in sorted(set(totals) | set(played)):
        rows = played[phase]
        decisions = sum(c for c, _ in rows)

        def share(pred):
            return round(sum(c for c, n in rows if pred(n))
                         / max(decisions, 1), 4)

        regret = [n.regret_update_count for c, n in rows for _ in range(c)]
        strat = [n.strategy_update_count for c, n in rows for _ in range(c)]
        report["phases"][phase] = {
            "nodes": totals[phase]["nodes"],
            "regret_updates_per_hour": round(
                totals[phase]["regret_updates"] / elapsed * 3600),
            "strategy_updates_per_hour": round(
                totals[phase]["strategy_updates"] / elapsed * 3600),
            "played_decisions": decisions,
            "played_states": len(rows),
            "played_median_regret_updates": (
                statistics.median(regret) if regret else None),
            "played_median_strategy_updates": (
                statistics.median(strat) if strat else None),
            "played_near_uniform": share(
                lambda n: _is_near_uniform(n.average_strategy())),
            "played_zero_regret_updates": share(
                lambda n: n.regret_update_count == 0),
            "played_zero_strategy_updates": share(
                lambda n: n.strategy_update_count == 0),
            "played_near_uniform_but_updated": share(
                lambda n: _is_near_uniform(n.average_strategy())
                and n.regret_update_count > 0
                and n.strategy_update_count > 0),
        }

    Path(args.out).parent.mkdir(parents=True, exist_ok=True)
    Path(args.out).write_text(json.dumps(report, indent=2) + "\n",
                              encoding="utf-8")
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
