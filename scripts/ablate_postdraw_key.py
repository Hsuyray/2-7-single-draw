"""
Postdraw abstract-key ablation (B3, day80). Analysis only.

For the stored postdraw information sets of a checkpoint, counts how many
distinct keys (public part, and public part + hand bucket) remain under each
candidate abstract key of docs/proposals/ABSTRACTION-postdraw-key.md. No
self-play; static counts only. Every candidate keeps position, the
stack-to-pot band (5 bands) and both draw counts. Parts that differ:

- hist: the postdraw history before this decision, as
  types (fold/check/call/raise only), classes (raises as small <= 0.33 pot,
  medium <= 0.66, large > 0.66, all-in) or slots (the exact policy fraction);
- legal: the node's legal action slots (needed unless actions are translated,
  because one information set must have one action set);
- aggr: who made the last predraw raise.

Example:
    python -m scripts.ablate_postdraw_key experiments/postdraw_key/full_4k.chk.gz \\
        --out experiments/postdraw_key/ablation_full_4k.json
"""

import argparse
import json
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]

if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from scripts.decompose_postdraw_public_nodes import (  # noqa: E402
    POSTDRAW,
    draws,
    last_predraw_raiser,
    legal_slots,
    position,
    post_actions,
    postdraw_slots,
    spr_band,
)
from solver.strategy_checkpoint import load_strategy_checkpoint  # noqa: E402


def size_class(slot) -> str:
    if slot == "all_in":
        return "A"
    if slot == "other":
        return "L"
    if slot <= 0.33:
        return "S"
    if slot <= 0.66:
        return "M"
    return "L"


def history(node, fractions, mode: str) -> tuple:
    if mode == "types":
        return post_actions(node, with_sizes=False)
    steps = postdraw_slots(node, fractions)
    if mode == "slots":
        return steps
    return tuple(
        step[:2] + (size_class(step[2]),) if len(step) == 3 else step
        for step in steps
    )


VARIANTS = (
    # (name, history mode, legal set, aggressor)
    ("types", "types", False, False),
    ("types_legal", "types", True, False),
    ("types_legal_aggr", "types", True, True),
    ("classes", "classes", False, False),
    ("classes_legal", "classes", True, False),
    ("classes_legal_aggr", "classes", True, True),
    ("slots_legal", "slots", True, False),
    ("slots_legal_aggr", "slots", True, True),
)


def abstract_key(state, actions, fractions, mode, legal, aggr) -> tuple:
    node = state.public_node
    key = (position(node), spr_band(node), draws(node),
           history(node, fractions, mode))
    if legal:
        key += (legal_slots(node, actions, fractions),)
    if aggr:
        key += (last_predraw_raiser(node),)
    return key


def main(argv=None) -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[1])
    parser.add_argument("checkpoint")
    parser.add_argument("--out", required=True)
    args = parser.parse_args(argv)

    loaded = load_strategy_checkpoint(Path(args.checkpoint))
    fractions = tuple(loaded.metadata.bet_pot_fractions or ())
    stored = {
        state: tuple(strategy)
        for state, strategy in loaded.strategy_index.strategies().items()
        if state.public_node.phase == POSTDRAW
    }
    public_nodes = len({state.public_node for state in stored})

    results = {}
    for name, mode, legal, aggr in VARIANTS:
        keys = {}
        for state, actions in stored.items():
            keys[state] = abstract_key(state, actions, fractions,
                                       mode, legal, aggr)
        public = len(set(keys.values()))
        info_sets = len({(k, s.own_hand_key) for s, k in keys.items()})
        results[name] = {
            "public_keys": public,
            "public_merge": round(public_nodes / public, 2),
            "info_sets": info_sets,
            "info_set_merge": round(len(stored) / info_sets, 2),
            "needs_action_translation": not legal,
        }

    report = {
        "checkpoint": str(args.checkpoint),
        "stored_postdraw_public_nodes": public_nodes,
        "stored_postdraw_info_sets": len(stored),
        "variants": results,
    }
    Path(args.out).parent.mkdir(parents=True, exist_ok=True)
    Path(args.out).write_text(json.dumps(report, indent=2) + "\n",
                              encoding="utf-8")

    print(f"stored postdraw public nodes {public_nodes:,}, "
          f"info sets {len(stored):,}")
    print(f"{'variant':<22}{'public keys':>12}{'merge':>8}"
          f"{'info sets':>12}{'merge':>8}  translation")
    for name, r in results.items():
        print(f"{name:<22}{r['public_keys']:>12,}{r['public_merge']:>8}"
              f"{r['info_sets']:>12,}{r['info_set_merge']:>8}  "
              f"{'needed' if r['needs_action_translation'] else '-'}")


if __name__ == "__main__":
    main()
