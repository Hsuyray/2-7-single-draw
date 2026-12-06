"""
Postdraw fold regrets vs stored strategies in a fresh training run (B3, day79).

Trains a fast-sizing external-sampling run (simple averaging, seed 42) and,
for every postdraw node where folding is legal, compares the cumulative fold
regret, the current (regret-matching) P(fold) and the average P(fold), by
hand group and by number of regret updates. Correct regrets: strong hands
have strongly negative fold regret and current P(fold) near 0.

Usage: python -m scripts.check_postdraw_fold_regrets ITERATIONS DRAW_SAMPLING_K
"""
import sys, argparse
from collections import defaultdict
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from scripts.train_weighting_variant import build_trainer
from solver.single_draw_game import SingleDrawGame
from solver.game_state import ActionType
from solver.postdraw_strength_bucket import POSTDRAW_BUCKET_COUNT
it=int(sys.argv[1]); ds=int(sys.argv[2])
tr,config=build_trainer(argparse.Namespace(stack=20.0,max_draw=5,abstraction="bucket",bet_sizing="fast",seed=42,average_mode="simple",iteration_weighting="uniform",draw_action_sampling=ds,postdraw_action_sampling=0))
c=0
def f():
    global c; c+=1
    return SingleDrawGame(config=config,button_seat=0,deck_seed=42+c)
tr.train(f,iterations=it)
rows=defaultdict(list)
for st,node in tr.node_store.nodes.items():
    if getattr(st.phase,"value",st.phase)!="postdraw_betting": continue
    fold=[a for a in node.actions if getattr(a,"action_type",None)==ActionType.FOLD]
    if not fold: continue
    hk=st.own_hand_key
    rows[str(hk)[:60]].append(1)
    # find bucket id
    b=getattr(hk,"bucket_id",None)
    if b is None:
        try: b=hk[-1].bucket_id
        except Exception: b=None
    if b is None: continue
    g="b0-4" if b<=4 else "b5-60" if b<61 else "pair+"
    a=fold[0]
    cur=node.current_strategy()[a] if callable(getattr(node,"current_strategy",None)) else None
    avg=node.average_strategy()[a]
    rows[g].append((node.regret_update_count, node.regret_sum[a], cur, avg))
for g in ("b0-4","b5-60","pair+"):
    r=rows[g]
    if not r: print(g,"none"); continue
    for lo,hi in ((1,5),(5,20),(20,100),(100,10**9)):
        sel=[x for x in r if lo<=x[0]<hi]
        if not sel: continue
        n=len(sel)
        print(f"{g:6} updates {lo}-{hi}: n={n} mean fold regret_sum={sum(x[1] for x in sel)/n:+.1f}  current P(fold)={sum(x[2] for x in sel)/n:.3f}  average P(fold)={sum(x[3] for x in sel)/n:.3f}")
