"""
Postdraw bucket diagnostic (B3, day79). Analysis only: changes no solver code.

Plays self-play deals with a checkpoint's average strategy and, at every
played postdraw betting decision (2+ legal actions), records the acting
player's exact final hand, the opponent's exact final hand and the public
node. Then measures how much showdown strength the 128-bucket
`PostdrawStrengthBucket` hides from the betting strategy.

Strength measure: e_L(s) = probability that exact hand s beats the
opponent's hand on postdraw line L, with the opponent's hand drawn from the
opponent hands actually seen on L in self-play (ties count 1/2; card removal
ignored). A line is the actor's position plus the postdraw betting so far
with sizes dropped (e.g. "OOP | me check, opp raise"): it conditions on how
strong the opponent has shown to be, while pooling enough samples. Pooled e
(all lines together) is also reported, but it hides the spots that matter:
against a strong range (opponent bet or raised) 7-5 and 9-6 differ a lot
even though both beat the average opponent.

Loss measures (decision-weighted over played decisions):
- within-bucket RMS of e_L: how far, on average, a hand's strength is from
  the strength of the hands it shares a strategy with on the same line;
- per bucket, the gap e_L(best hand) - e_L(worst hand).

Reference: the same number of buckets placed with equal decision mass on the
played hands (fitted on one deal set, measured on a disjoint one), to show
what a split aimed at the hands that are actually played could recover.

Example:
    python -m scripts.diagnose_postdraw_buckets \
        experiments/postdraw_sampling/ds4_pd0.chk.gz \
        --deals 100000 --out experiments/postdraw_buckets/ds4_pd0.json
"""

import argparse
import bisect
import json
import sys
from collections import Counter, defaultdict
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]

if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from solver.checkpoint_evaluation import (  # noqa: E402
    deck_seed_base,
    derive_seed,
    make_deal_factory,
    make_profile_evaluator,
    setup_from_metadata,
)
from solver.postdraw_abstraction import (  # noqa: E402
    MenuRaise,
    RelativePostdrawNode,
)
from solver.postdraw_strength_bucket import (  # noqa: E402
    POSTDRAW_BUCKET_COUNT,
    _score_to_bucket,
)
from solver.game_state import ActionType  # noqa: E402
from solver.single_draw_game import GamePhase  # noqa: E402
from solver.strategy_checkpoint import load_strategy_checkpoint  # noqa: E402

RANK_LABEL = {10: "T", 11: "J", 12: "Q", 13: "K", 14: "A"}
CATEGORY_LABEL = {0: "", 1: "pair ", 2: "two pair ", 3: "trips ",
                  4: "straight ", 5: "flush ", 6: "full house ",
                  7: "quads ", 8: "straight flush "}


def label(score: tuple) -> str:
    ranks = "-".join(RANK_LABEL.get(r, str(r)) for r in score[1:])
    return f"{CATEGORY_LABEL.get(score[0], str(score[0]))}{ranks}"


class PostdrawRecorder:
    """Observer protocol of StrategyProfileEvaluator.evaluate."""

    def __init__(self) -> None:
        # (actor score, opponent score, postdraw line) per played decision.
        self.rows: list[tuple[tuple, tuple, object]] = []
        # (actor score, line, P(raise), P(fold)) from the stored strategy.
        self.choices: list[tuple[tuple, str, float, float]] = []

    def on_deal_start(self, deal_index: int) -> None:
        pass

    def on_decision(self, *, game, information_state, actions,
                    strategy) -> None:
        if game.phase != GamePhase.POSTDRAW_BETTING or strategy is None:
            return
        if len(actions) < 2:
            return
        actor = game.acting_seat
        node = information_state.public_node
        if isinstance(node, RelativePostdrawNode):
            # Relative key (day80): entries are (seat, type[, size class]).
            tokens = [("me " if entry[0] == actor else "opp ") + entry[1]
                      for entry in node.history]
        else:
            tokens = [("me " if a.seat == actor else "opp ") + a.action_type
                      for a in node.action_history
                      if a.phase == GamePhase.POSTDRAW_BETTING.value]
        position = "BTN" if actor == node.button_seat else "BB"
        line = f"{position} | " + (", ".join(tokens) or "first")
        score = game.hands[actor].score
        self.rows.append((score, game.hands[1 - actor].score, line))
        raise_p = sum(p for a, p in strategy.items()
                      if isinstance(a, MenuRaise)
                      or getattr(a, "action_type", None) == ActionType.RAISE)
        fold_p = sum(p for a, p in strategy.items()
                     if getattr(a, "action_type", None) == ActionType.FOLD)
        self.choices.append((score, line, raise_p, fold_p))

    def on_deal_end(self, *, seat_0_utility, seat_1_utility) -> None:
        pass


def collect(index, setup, *, deals: int, seed: int, tag: str):
    recorder = PostdrawRecorder()
    evaluator = make_profile_evaluator(
        index, setup, random_seed=derive_seed(seed, tag, "policy"))
    evaluator.evaluate(
        make_deal_factory(setup.game_config,
                          first_deck_seed=deck_seed_base(seed, tag),
                          button_seat=0),
        deals=deals, observer=recorder)
    return recorder.rows, recorder.choices


class Equity:
    """e(s) = P(s beats opp) + P(tie) / 2 over a list of opponent scores."""

    def __init__(self, opponent_scores) -> None:
        self.ordered = sorted(opponent_scores)
        self.cache: dict = {}

    def __call__(self, score) -> float:
        if score not in self.cache:
            n = len(self.ordered)
            below = bisect.bisect_left(self.ordered, score)
            equal = bisect.bisect_right(self.ordered, score) - below
            # Lower score = better 2-7 hand.
            self.cache[score] = (n - below - equal + equal / 2) / n
        return self.cache[score]


def within_rms(rows, group, value) -> float:
    """
    Decision-weighted RMS distance of value from its (line, group) mean.
    Rows are (score, opp, line).
    """
    groups = defaultdict(list)
    for r in rows:
        groups[(r[2], group(r[0]))].append(value(r))
    total = 0.0
    for g in groups.values():
        m = sum(g) / len(g)
        total += sum((v - m) ** 2 for v in g)
    return (total / len(rows)) ** 0.5


def equal_mass_mapping(weights: Counter, buckets: int):
    """Split hands (best first) into `buckets` groups of equal mass."""
    ordered = sorted(weights)
    total = sum(weights.values())
    mapping, cumulative = {}, 0
    for s in ordered:
        mid = cumulative + weights[s] / 2
        mapping[s] = min(int(mid * buckets / total), buckets - 1)
        cumulative += weights[s]
    return ordered, mapping


BUCKET0_PROBES = {
    "7-5-4-3-2": (0, 7, 5, 4, 3, 2),
    "7-6-5-4-2": (0, 7, 6, 5, 4, 2),
    "8-5-4-3-2": (0, 8, 5, 4, 3, 2),
    "8-6-5-4-3": (0, 8, 6, 5, 4, 3),
    "8-7-6-5-3": (0, 8, 7, 6, 5, 3),
    "9-6-5-4-3": (0, 9, 6, 5, 4, 3),
}


def main(argv=None) -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[1])
    parser.add_argument("checkpoint")
    parser.add_argument("--deals", type=int, default=100000,
                        help="Deals per set (two disjoint sets are played).")
    parser.add_argument("--seed", type=int, default=2027)
    parser.add_argument("--min-line-decisions", type=int, default=200)
    parser.add_argument("--top", type=int, default=12)
    parser.add_argument("--out", required=True)
    args = parser.parse_args(argv)

    loaded = load_strategy_checkpoint(Path(args.checkpoint))
    setup = setup_from_metadata(loaded.metadata)
    index = loaded.strategy_index

    fit, fit_choices = collect(index, setup, deals=args.deals,
                               seed=args.seed, tag="postdraw-buckets-fit")
    test, test_choices = collect(index, setup, deals=args.deals,
                                 seed=args.seed, tag="postdraw-buckets-test")
    all_rows = fit + test

    score_to_bucket = _score_to_bucket()

    def current(score):
        return score_to_bucket[score].bucket_id

    line_counts = Counter(line for _, _, line in all_rows)
    lines = {ln for ln, c in line_counts.items()
             if c >= args.min_line_decisions}
    opponents = defaultdict(list)
    for _, opp, line in all_rows:
        if line in lines:
            opponents[line].append(opp)
    equity = {ln: Equity(opps) for ln, opps in opponents.items()}
    pooled = Equity([opp for _, opp, _ in all_rows])

    rows = [r for r in all_rows if r[2] in lines]
    test_rows = [r for r in test if r[2] in lines]

    def e_line(r):
        return equity[r[2]](r[0])

    # Within-bucket RMS for the current mapping and for references fitted
    # on `fit` and measured on `test`.
    fit_weights = Counter(s for s, _, _ in fit)
    rms = {
        "exact_hand": 0.0,
        "current_128_all": round(within_rms(rows, current, e_line), 4),
        "current_128_test": round(within_rms(test_rows, current, e_line), 4),
        "pooled_e_current_128": round(within_rms(
            [(s, o, "") for s, o, _ in all_rows], current,
            lambda r: pooled(r[0])), 4),
    }
    for n in (64, POSTDRAW_BUCKET_COUNT, 256):
        ordered, mapping = equal_mass_mapping(fit_weights, n)

        def ref(score, ordered=ordered, mapping=mapping):
            if score in mapping:
                return mapping[score]
            i = min(bisect.bisect_left(ordered, score), len(ordered) - 1)
            return mapping[ordered[i]]

        rms[f"played_equal_mass_{n}_test"] = round(
            within_rms(test_rows, ref, e_line), 4)

    # Per bucket: share, hand range, and e gap best-worst on its lines.
    by_bucket = defaultdict(list)
    for r in rows:
        by_bucket[current(r[0])].append(r)
    bucket_rows = []
    for b, brs in by_bucket.items():
        scores = Counter(s for s, _, _ in brs)
        best, worst = min(scores), max(scores)
        gaps = [equity[ln](best) - equity[ln](worst) for _, _, ln in brs]
        bucket_rows.append({
            "bucket": b,
            "share": round(len(brs) / len(rows), 4),
            "distinct_hands": len(scores),
            "best": label(best), "worst": label(worst),
            "gap_mean": round(sum(gaps) / len(gaps), 3),
            "gap_max": round(max(gaps), 3),
            "share_gap_over_0.10": round(
                sum(1 for g in gaps if g > 0.10) / len(gaps), 3),
        })
    bucket_rows.sort(key=lambda r: -r["share"])

    # Bucket 0 probes on every line, strongest opponent range first.
    probes = []
    for ln in sorted(lines, key=lambda x: equity[x].ordered[
            len(equity[x].ordered) // 2]):
        eq = equity[ln]
        b0 = sum(1 for s, _, l2 in rows if l2 == ln and current(s) == 0)
        probes.append({
            "line": ln,
            "decisions": line_counts[ln],
            "bucket0_decisions": b0,
            "opp_median": label(eq.ordered[len(eq.ordered) // 2]),
            "opp_p25": label(eq.ordered[len(eq.ordered) // 4]),
            **{k: round(eq(v), 3) for k, v in BUCKET0_PROBES.items()},
        })

    # What-if: opponent range = the best X% of the opponent hands seen in
    # self-play (a tight value range, as on raise lines near equilibrium).
    pooled_sorted = pooled.ordered
    tight = []
    for fraction in (0.01, 0.02, 0.05, 0.10, 0.20):
        top = pooled_sorted[:max(1, int(len(pooled_sorted) * fraction))]
        eq = Equity(top)
        tight.append({
            "top_fraction": fraction,
            "range_worst": label(top[-1]),
            "share_in_bucket0": round(
                sum(1 for o in top if current(o) == 0) / len(top), 3),
            **{k: round(eq(v), 3) for k, v in BUCKET0_PROBES.items()},
        })

    # Strength sensitivity: does the stored strategy's raise / fold
    # probability change with hand strength on the same line?
    def group(score):
        b = current(score)
        if b == 0:
            return "b0"
        if b <= 4:
            return "b1-4"
        if b <= 20:
            return "b5-20"
        if b < 61:
            return "b21-60"
        return "pair+"

    groups = ("b0", "b1-4", "b5-20", "b21-60", "pair+")
    sums = defaultdict(lambda: [0.0, 0.0, 0])
    for score, line, raise_p, fold_p in fit_choices + test_choices:
        cell = sums[(line, group(score))]
        cell[0] += raise_p
        cell[1] += fold_p
        cell[2] += 1
    sensitivity = []
    for ln in sorted(line_counts, key=lambda x: -line_counts[x]):
        row = {"line": ln, "decisions": line_counts[ln]}
        for g in groups:
            r, f, n = sums.get((ln, g), (0.0, 0.0, 0))
            row[g] = ({"n": n, "raise": round(r / n, 3),
                       "fold": round(f / n, 3)} if n else None)
        sensitivity.append(row)

    report = {
        "checkpoint": str(args.checkpoint),
        "deals_per_set": args.deals,
        "seed": args.seed,
        "min_line_decisions": args.min_line_decisions,
        "played_postdraw_decisions": len(all_rows),
        "distinct_hands_played": len({s for s, _, _ in all_rows}),
        "lines": len(line_counts),
        "decisions_on_measured_lines": round(len(rows) / len(all_rows), 4),
        "within_bucket_rms_e": rms,
        "buckets": bucket_rows,
        "bucket0_probes_by_line": probes,
        "bucket0_probes_vs_tight_range": tight,
        "strength_sensitivity": sensitivity,
    }

    Path(args.out).parent.mkdir(parents=True, exist_ok=True)
    Path(args.out).write_text(json.dumps(report, indent=2) + "\n",
                              encoding="utf-8")

    print(f"played postdraw decisions: {len(all_rows):,}  distinct hands: "
          f"{report['distinct_hands_played']:,}  lines: {len(line_counts)}"
          f"  on lines >= {args.min_line_decisions}: "
          f"{report['decisions_on_measured_lines']:.1%}")
    print("within-bucket RMS of e:")
    for k, v in rms.items():
        print(f"  {k}: {v}")
    print(f"{'bucket':>6} {'share':>7} {'hands':>6}  {'best':<15}"
          f"{'worst':<15}{'gap mean':>9}{'gap max':>8}{'>0.10':>7}")
    for r in bucket_rows[:args.top]:
        print(f"{r['bucket']:>6} {r['share']:>7.2%} {r['distinct_hands']:>6}"
              f"  {r['best']:<15}{r['worst']:<15}{r['gap_mean']:>9.3f}"
              f"{r['gap_max']:>8.3f}{r['share_gap_over_0.10']:>7.1%}")
    b0 = next((r for r in bucket_rows if r["bucket"] == 0), None)
    if b0:
        print(f"bucket 0: share {b0['share']:.2%}, gap mean "
              f"{b0['gap_mean']}, max {b0['gap_max']}")
    print("bucket 0 probe hands, e by line (strongest opponent range first):")
    print(f"  {'decisions':>9} {'b0':>5} {'opp p25':<14}{'opp median':<14}"
          + "".join(f"{k[:3]:>7}" for k in BUCKET0_PROBES) + "  line")
    for r in probes:
        print(f"  {r['decisions']:>9} {r['bucket0_decisions']:>5} "
              f"{r['opp_p25']:<14}{r['opp_median']:<14}"
              + "".join(f"{r[k]:>7.3f}" for k in BUCKET0_PROBES)
              + f"  {r['line']}")
    print("bucket 0 probe hands vs a tight range (best X% of opponent hands):")
    for r in tight:
        print(f"  top {r['top_fraction']:>4.0%} (worst {r['range_worst']:<12}"
              f" in bucket 0: {r['share_in_bucket0']:.0%})"
              + "".join(f"{r[k]:>7.3f}" for k in BUCKET0_PROBES))
    print("strength sensitivity: mean P(raise) / P(fold) of the stored "
          "strategy by hand group (b = PostdrawStrengthBucket id)")
    print(f"  {'decisions':>9}  " + "".join(f"{g:>13}" for g in groups)
          + "  line")
    for row in sensitivity:
        cells = "".join(
            f"{row[g]['raise']:>7.2f}/{row[g]['fold']:<5.2f}" if row[g]
            else f"{'-':>13}" for g in groups)
        print(f"  {row['decisions']:>9}  {cells}  {row['line']}")


if __name__ == "__main__":
    main()
