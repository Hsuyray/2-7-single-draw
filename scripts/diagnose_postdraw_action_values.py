"""
Postdraw action values under a checkpoint's stored profile (B3, day79).

Plays self-play deals; at each played postdraw decision with at most one
earlier postdraw action, computes the exact value to the actor of every legal
action, given both players' actual final hands and both players following the
stored average strategy afterwards (the postdraw tree has no chance nodes).
Averages by line and hand group. Values are total utility from the start of
the deal, so fold = minus the chips already invested.

Shows whether the stored strategy is a sensible response to the profile:
e.g. a strong hand that folds while calling is worth far more.

Example:
    python -m scripts.diagnose_postdraw_action_values \
        experiments/postdraw_sampling/ds4_pd0.chk.gz 6000
"""
import sys
from collections import defaultdict
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from solver.checkpoint_evaluation import setup_from_metadata, make_profile_evaluator, make_deal_factory, deck_seed_base, derive_seed
from solver.strategy_checkpoint import load_strategy_checkpoint
from solver.postdraw_strength_bucket import _score_to_bucket
from solver.information_state import InformationState
from solver.single_draw_game import GamePhase
from solver.game_state import ActionType
from solver.terminal_utility import terminal_utility
s2b=_score_to_bucket()
ck=sys.argv[1]; deals=int(sys.argv[2]) if len(sys.argv)>2 else 6000
L=load_strategy_checkpoint(Path(ck)); setup=setup_from_metadata(L.metadata)
ev=make_profile_evaluator(L.strategy_index,setup,random_seed=derive_seed(2027,"av","policy"))
def policy(game):
    actions=ev._solver_actions(game); seat=game.acting_seat
    st=InformationState.from_game(game,observer_seat=seat,abstraction=ev.abstraction)
    s=ev.strategy_index.strategy_for_hand(public_node=st.public_node,observer_seat=seat,hand_key=st.own_hand_key)
    return actions, (ev._normalized_strategy(actions=actions,strategy=s) if s else ev._uniform_strategy(actions))
def value(game, seat):
    if game.phase==GamePhase.COMPLETE: return terminal_utility(game,seat=seat)
    actions,st=policy(game)
    return sum(p*value(ev._apply_action(game=game,action=a),seat) for a,p in st.items() if p>0)
def group(score):
    b=s2b[score].bucket_id
    return "b0" if b==0 else "b1-4" if b<=4 else "b5-20" if b<=20 else "b21-60" if b<61 else "pair+"
def kind(a):
    t=getattr(a,"action_type",None)
    return "check" if t==ActionType.CHECK else "fold" if t==ActionType.FOLD else "call" if t==ActionType.CALL else "raise"
acc=defaultdict(lambda: defaultdict(lambda:[0.0,0]))
class Obs:
    def on_deal_start(s,deal_index): pass
    def on_deal_end(s,**k): pass
    def on_decision(s,*,game,information_state,actions,strategy):
        if game.phase!=GamePhase.POSTDRAW_BETTING or strategy is None or len(actions)<2: return
        node=information_state.public_node; actor=game.acting_seat
        hist=[a for a in node.action_history if a.phase=="postdraw_betting"]
        if len(hist)>1: return
        pos="BB" if actor!=node.button_seat else "BTN"
        line=pos+" | "+(", ".join(("me " if a.seat==actor else "opp ")+a.action_type for a in hist) or "first")
        g=group(game.hands[actor].score)
        _,st=policy(game)
        vals={a:value(ev._apply_action(game=game,action=a),actor) for a in actions}
        raises=sorted((a for a in actions if kind(a)=="raise"), key=lambda a:a.raise_to)
        labels={a:("raise%d"%i if kind(a)=="raise" else kind(a)) for a in actions for i in [raises.index(a) if a in raises else 0]}
        cell=acc[(line,g)]
        for a,v in vals.items():
            cell[labels[a]][0]+=v; cell[labels[a]][1]+=1
            cell["P "+labels[a]][0]+=st[a]; cell["P "+labels[a]][1]+=1
        cell["policy"][0]+=sum(st[a]*vals[a] for a in actions); cell["policy"][1]+=1
o=Obs()
ev.evaluate(make_deal_factory(setup.game_config,first_deck_seed=deck_seed_base(2027,"av"),button_seat=0),deals=deals,observer=o)
for (line,g),c in sorted(acc.items()):
    n=c["policy"][1]
    acts=sorted(k for k in c if not k.startswith("P ") and k!="policy")
    print(f"{line} {g} n={n} EV policy={c['policy'][0]/n:+.2f}")
    print("   "+"  ".join(f"{k}: EV {c[k][0]/c[k][1]:+.2f} p {c['P '+k][0]/c['P '+k][1]:.2f}" for k in acts))
