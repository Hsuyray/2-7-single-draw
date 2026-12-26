# CLAUDE.md: 2-7 Single Draw CFR Solver

Read this fully before touching code. The repo is authoritative: if the code disagrees with this file, say so and trust the code.

**Work is split into workstreams (WS A0..E3). Read `docs/WORKSTREAMS.md` first, find your WS, and stay inside the files that WS owns.** Other docs: `docs/AUDIT.md` (code audit), `docs/EXPERIMENT_LOG.md` (results), `docs/PARALLEL_TRAINING_DESIGN.md`, `docs/game_rules.md`, `docs/architecture_v1.md`, `RUN_INSTRUCTIONS.md`.

When reporting, separate: confirmed bug / evidence / likely cause / hypothesis / speculation.

## 1. Project

A Python solver for **2-7 Single Draw poker** using **Counterfactual Regret Minimization (CFR)**.

- A computational game-theory project on an imperfect-information extensive-form game. Not a poker bot, not standard RL (not value-based, not policy-gradient, not an MDP solve).
- **Product goal:** strategies usable by professional players, in the style of GTO Wizard. Train offline once, save checkpoints, let users query them repeatedly (Hand Mode / Range Mode) without retraining.
- **Game:** predraw betting -> draw -> postdraw betting (`predraw_betting`, `draw`, `postdraw_betting`; there is no preflop/postflop). Configurable stacks, blinds, antes. Zero-sum utilities with exact chip conservation.
- **Rules fact:** full 2-7 Single Draw allows discarding **0 to 5 cards**. `max_draw=1` is a rules-incomplete simplification. Any serious checkpoint must use `max_draw=5`.
- The trainer supports heads-up games only.

## 2. Environment and workflow

- Windows, PowerShell, Python 3.12 virtualenv. Install: `python -m pip install -r requirements.txt`.
- All scripts run as modules from the repo root: `python -m scripts.<name>`. Tests: `python -m pytest tests -q`.
- Hardware: i7-12700H (14 cores / 20 threads), 16 GB RAM. Training is single-threaded.
- Git: day-numbered commit messages (`day33`, `day34`, ...). Push through the **`Hsuyray`** GitHub account (not `ray-askew`). Pushing to the session's working branch is approved (user, day56); the user opens and merges PRs.
- Working loop: run a script, read the full output, pick **one** highest-priority next step, change code only when diagnostics show a clear need.
- Long runs (training, standard benchmark reports, multi-hour experiments) are run by the user on the laptop: hand over complete code and exact commands; quick checks may run in the cloud session. **`docs/PENDING_RUNS.md` is the ordered list of runs waiting for the laptop**: add to it when handing over a run, remove an item once its results are committed.
- When giving code or diffs, label each as **new file** or **overwrite existing file**.

### Key files (paths verified)
`solver/game_state.py`, `solver/cfr_trainer.py`, `solver/cfr_node.py`, `solver/node_store.py`, `solver/strategy_checkpoint.py`, `solver/hand_strategy_resolver.py`, `solver/postdraw_strength_bucket.py`, `solver/best_response.py`, `solver/bet_sizing.py`, `solver/memory_guard.py`, `scripts/save_training_checkpoint.py` (production training entry point), `scripts/profile_memory.py`, `scripts/inspect_*.py`, `scripts/evaluate_strategy_profile.py`.

Evaluation (A2 benchmark): `scripts/evaluate_checkpoint.py` (single entry point; `--compare`, `--gates`), `solver/checkpoint_evaluation.py`, `solver/benchmark_gates.py`, `solver/response_grouping.py`, `solver/exploitability_power.py`, `scripts/inspect_state_convergence.py`. Design and results: `docs/A2_DESIGN.md`.

Hand classes (D3: postdraw strength classes kept; draw classification moving to solver-strategy + conditioned-range cells, day68; exact draw outcomes in `draw_outcome_counts`): `solver/hand_classes.py`, `docs/HAND_TAXONOMY.md`.

Query API (D1, slice 1 implemented day69): `product/api/` (`paths.py`, `service.py`, `app.py` FastAPI, `hand_data.py`), `docs/API.md` (section 10), mock responses in `product/api/mock/`.

Training and solution library (C1): `solver/training_run.py`, `solver/solution_library.py`, `scripts/solve_library.py`, `solutions/manifest.json`. Design and results: `docs/C1_DESIGN.md`.

## 3. State (see `docs/EXPERIMENT_LOG.md` and `docs/WORKSTREAMS.md` section 1 for numbers; updated day56)

- **Engine all-in rule fixed (day70):** until day69 a player facing an all-in never got to call or fold (fixed bug 4 below). **Every checkpoint trained before day70 (v1, v2, C1 `hu_d5_full_bucket_s20` 8k / 16k) is on the old rule**: keep them for comparison only. C1 retrains from 0 as `hu_d5_full_bucket_s20_e70` (`docs/PENDING_RUNS.md`). The `full` public tree grows from 2,031,912 to 2,761,377 info sets (upper bound); `none` sizing is unchanged.
- Checkpoint schema: v3 (`CHECKPOINT_FORMAT_VERSION`); v4 only for `--postdraw-key relative` checkpoints (day80). Checkpoints hold the average strategy only (no regrets). C1 training states (`--state-output`, `solutions/<id>/training.state.gz`) hold the whole trainer: training resumes from them (`--resume`) and `scripts/inspect_state_convergence.py` measures current-vs-average from them. Only the latest state is kept, so run it at each milestone before training further.
- **Solution library (C1):** `python -m scripts.solve_library` with `solutions/manifest.json`. `hu_d5_full_bucket_s20` (`max_draw=5`, `full`, bucket, seed 42; old all-in rule): 8k (= v2) and 16k (1,332,829 info sets) trained, kept for comparison only. Its replacement `hu_d5_full_bucket_s20_e70` (same settings, day70 engine): 8k (day71: 1,342,329 info sets; coverage 92.35%; SBR lower bound +2.38) 16k (day72: coverage 95.65%; SBR lower bound +1.76) and 32k (day73: 2,047,494 info sets; coverage 97.71%; SBR mean +1.77, lower bound +0.45; FAIL only Q3 (draw 21%, postdraw 10.4%) and Q6) trained and evaluated. The draw phase is the bottleneck (median 7 regret updates vs 23 in betting). The stopping rule's day73 "plateaued" advice was a false stop; the rule now needs positive evidence of a plateau (day74, `docs/C1_DESIGN.md` 8.12). Long training is paused (user, day74) while the training logic is improved.
- **Benchmark (A2):** `python -m scripts.evaluate_checkpoint <checkpoint>` (preset `standard`, seed 2027) writes a JSON / text report to `experiments/eval/` with gates (v2: hard H1-H4, quality Q1-Q6). Reports are bit-identical across runs and across platforms (Linux / Python 3.13 vs Windows / Python 3.12). Cost on the laptop: v1 ~26 min / 2 GB, v2 ~3.1 h / 8.1 GB.
- v1 `production_v1.chk.gz`: `max_draw=1` (rules-incomplete), 20,000 iters, bucket, `full` sizing, 305,175 info sets. Coverage 96.8%; played decisions on a near-uniform strategy 11-23% by phase; grouped-SBR exploitability lower bound +1.57 chips/deal. Gates: FAIL (Q1, Q3, Q6).
- v2 `production_v2_maxdraw5.chk.gz` is the 8k run: `max_draw=5`, `full` sizing, 1,068,645 info sets. Coverage 92.8%; near-uniform when played 19 / 46 / 27% (predraw / draw / postdraw); lower bound +2.47 chips/deal. Gates: FAIL (Q1, Q2, Q3, Q6). The other file, `production_v2_maxdraw5_v2.chk.gz`, could not be loaded within memory; its contents are unknown.
- Earlier "~98% / ~94% coverage" figures are superseded: the old checkpoint coverage script alternated the button seat (fixed day45).
- **Average-strategy weighting (day74-75):** external sampling accumulated the average with the traverser's reach, whose expectation also carries the opponent's reach. `CFRTrainer.average_mode` / `--average-mode simple` (Lanctot et al. simple averaging) fixes it; default stays `reach` (fingerprints unchanged). On an 8k cloud run, simple was less uniform in every phase and better against fixed baselines; SBR and head-to-head showed no difference. Adopted (user, day75). C1 retrain `hu_d5_full_bucket_s20_e70s` (e70 + simple) 8k trained day76: same 1,342,329 info sets as e70 8k, near-uniform when played 13.8 / 33.4 / 21.9% (e70: 21.2 / 45.0 / 29.3%), vs uniform +1.77 (e70 +1.32), SBR 3.49 vs 3.63 (no difference); gates FAIL Q1-Q3, Q6. Head-to-head e70s 8k vs e70 8k (day79): +0.55 ± 0.14 for simple (~4 SE). `docs/proposals/CFR-average-weighting.md` section 10.
- **Linear CFR (day75):** `--iteration-weighting linear` (external sampling only; default `uniform`, fingerprints unchanged). On an 8k cloud run with simple averaging it showed no detectable difference from uniform (near-uniform, SBR, head-to-head, baselines all within noise): not adopted. `docs/proposals/CFR-linear-weighting.md` section 7.
- **Draw-action sampling (day76):** `--draw-action-sampling k` (default 0, fingerprints unchanged; needs external sampling + simple averaging) expands each discard at the traverser's draw nodes with probability min(1, max(0.05, k·σ)), importance-weighted. Fast-sizing cloud run, k=4: ~5.8× faster per iteration; at equal (less) wall-clock vs k=0 8k, draw near-uniform 26% → 9%, coverage 94.7 → 98.1%, SBR 3.76 → 2.22, h2h and vs uniform within noise, vs call_station −0.37 (~1.8 SE, watch). Adopted (user, day76). `full` sizing, first 300 iterations in the cloud: 56 s vs 384 s (~6.9×). C1 `hu_d5_full_bucket_s20_e70s_ds4` (e70s + k=4) 32k (day77, laptop): ~3.5× faster per iteration at `full` sizing (32k in 23,374 s, e70 32k 80,143 s); 1,242,223 info sets; coverage 97.03%, near-uniform when played 5.2 / 13.5 / 22.9%, SBR mean 2.58, gates FAIL Q3 and Q6 only. Beats e70s 8k (less time) except postdraw (unchanged) and head-to-head (+0.13 ± 0.14); loses to e70 32k (−1.08 ± 0.14, 3.4× the time). Postdraw is now the lagging phase. 64k (day78, laptop; 51,180 s cumulative; 1,602,603 info sets): coverage 98.53%, near-uniform when played 3.1 / 7.9 / 11.8%, gates FAIL Q3 (postdraw 11.8%) and Q6; h2h vs e70 16k +0.10 ± 0.14, vs ds4 32k +0.29 ± 0.14; SBR mean 2.58 → 3.54 at seed 2027 was noise: a seed-2028 re-run reverses it and the pooled means are equal (64k 3.05, 32k 3.00; day79). The same checkpoint moves ~1 chip/deal in SBR between seeds, more than the report's "± se over repeats" (~0.2) suggests. `docs/proposals/CFR-draw-action-sampling.md` sections 6 and 10.
- **Postdraw-action sampling (day78):** `--postdraw-action-sampling k` (default 0, fingerprints unchanged; trainer and `scripts/train_weighting_variant.py` only) applies the same estimator at the traverser's postdraw betting nodes. Fast-sizing cloud runs, 3,600 s each on top of draw k=4: only 1.33-1.41× more iterations and postdraw regret updates per hour unchanged (+0.2% k=2, +3.5% k=1), so the mechanism is falsified; k=1 worsens postdraw near-uniform (9.3 → 11.8%); k=2 h2h +0.32 ± 0.14 (single run). Not adopted. `docs/proposals/CFR-postdraw-action-sampling.md` section 6.
- **Postdraw current-strategy export (day80):** `scripts/export_postdraw_current_strategy.py` (analysis script; trainer unchanged) writes, from one trainer, the average checkpoint and one whose postdraw nodes use the current regret-matching strategy. Fast 40k cloud run: h2h +0.39 ± 0.14 (2.7 SE) for current, strong hands' fold to a bet 0.07-0.20 → 0.01-0.07, SBR (2.95 vs 2.88) and baselines not worse; no falsification rule triggered. Single run at fast sizing. Pipeline hook (day80): `solver/strategy_export.py`, `save_training_checkpoint.py --strategy-export {average,postdraw_current}` (default `average`, fingerprint-identical; not a training setting) and `scripts/export_checkpoint.py` (checkpoint from a training state, any mode, `--verify-average`). The mode is not in the checkpoint schema (v3 frozen); it is recorded in `<output>.export.json`. `full` repeat from the ds4 64k state (day80, laptop): strong-hand folds 0.09-0.21 → 0.00-0.07, SBR pooled 2.44 vs 3.05, baselines not worse, but h2h +0.18 ± 0.15 (1.2 SE) < +2 SE: **not adopted as default** (pre-registered rule); the option stays, no manifest field. `docs/proposals/CFR-postdraw-current-strategy.md` sections 6-8.
- Main bottleneck: under-training. 70-93% of stored strategies are near-uniform, and the correctness checks (action-space consistency, zero-sum, draw mapping, draw_count encoding, reproducibility) pass. Because those checks were done first (principle 4.1), longer and resumable training (workstream C1) is now the justified next step; it is still not a substitute for diagnosing any new failure.
- `PostdrawStrengthBucket` bucket 0 holds every postdraw hand from 7-5 up to part of 9-6 (confirmed structurally, D3 day66): postdraw betting cannot tell the nut 7-5-4-3-2 from a 9-6. B3 day79 (`docs/B3_POSTDRAW_BUCKETS.md`, `scripts/diagnose_postdraw_buckets.py`, fast checkpoint): buckets match the played distribution (~1% of decisions each) and bucket 0 costs little under current strategies, but **postdraw betting barely tracks hand strength** (BB lead 0.76 with bucket 0 vs 0.70 with a pair), which the near-uniform metric cannot see. Reproduced on e70 32k and ds4 64k (BB lead 0.87-0.90 with bucket 0 vs 0.76-0.81 with a pair). Not a regret bug (day79): fold regrets are correctly signed and the current strategy almost never folds strong hands, but postdraw nodes get 1-5 regret updates, so the average strategy stays near its early uniform-ish iterations (strong hands still fold ~10% to a bet). Cause: postdraw information sets too fragmented. Decomposition (`scripts/decompose_postdraw_public_nodes.py`): fast has ~90 hand buckets per public node × 36 draw-count pairs; at `full` (ds4 64k: 18,716 public nodes, 235 postdraw size sequences) bet sizes are the largest multiplier (dropping sizes + pot bands 14.45×, every other single coarsening ~2×). The current strategy already avoids the worst errors (strong-hand fold 0.011 vs average 0.39), so a current-strategy export for low-update nodes is a candidate alongside coarser abstractions. Bucket 0's merge is not the current problem. Proposal (day80, approved; phase 1 implemented): `docs/proposals/ABSTRACTION-postdraw-key.md`, a relative postdraw key (position, stack-to-pot band, draw counts, postdraw history with size classes) plus a fixed action menu with clamping; static ablation (`scripts/ablate_postdraw_key.py`, `full` 4k) merges postdraw public nodes 7.1× (21.4× with types only), while any key that keeps the per-node legal size set merges at most ~4-7×. Phase 1 (day80): `--postdraw-key relative` in the trainer, checkpoint v4 (relative only; exact stays v3) and A2 evaluation; default `exact`, fingerprint-identical; query API / range tools not wired (phase 2). Cloud 3k vs exact (same settings): postdraw info sets 2.31× fewer, regret updates mean 0.50 → 1.74 (mechanism rule passes), postdraw coverage 53 → 91%, h2h +1.11 ± 0.13, strong-hand folds to a bet 0.26-0.37 → 0.03-0.10; ~1.8× time per iteration; part of the h2h gain is exact's missing nodes at 3k. Laptop (day81): relative 16k trained (18,521 s, 1.80× ds4 16k; 437,435 nodes vs 908,799); baseline ds4 16k SBR pooled 3.45 (seeds 2027 / 2028: 3.84 / 3.05), vs uniform +1.79; ds4 64k ablation: size-class key merges postdraw info sets 5.32× (4k: 3.08×). Relative 16k evaluation (day81): h2h +1.35 ± 0.15 vs ds4 16k (+1.18 vs ds4 32k), vs uniform +3.00 vs +1.79, postdraw near-uniform when played 7.0%, strong-hand fold to a bet 0.21 → 0.01, SBR pooled 4.63 vs 3.45 looked like a fail, but **that SBR number is invalid** (confirmed bug, day81): the responder seat played the profile with the exact key, so on relative checkpoints its baseline and fallback play were uniform in postdraw (baseline summed over seats −2.83 instead of 0). Fixed (bug 5); re-run (day82): SBR pooled 3.14 vs 3.45 (passes). All pre-registered rules pass except half of the strength rule (BB first-to-act lead still does not separate b0 from pairs: 0.89 / 0.82); **adopted (user, day82)**: trainer default stays `exact` (fingerprints unchanged), production C1 solutions are to use `--postdraw-key relative`; solution library supports it (day82: `solve_library add --postdraw-key relative`); still needed: query API / range tools (phase 2). C1 `hu_d5_full_bucket_s20_e70s_ds4_rel` (ds4 + relative) 32k (day83, laptop; 40,270 s cumulative, 574,701 nodes): coverage 97.67%, near-uniform when played 5.1 / 13.9 / 2.9%, SBR pooled 2.56 (ds4 32k 3.00), vs uniform +3.14, h2h vs ds4 32k +1.34 ± 0.15; gates FAIL Q3 (draw only) and Q6. Draw is now the lagging phase. BB first-to-act lead is a separate open problem.
- Training only uses `button_seat=0`, and `PublicNodeKey` stores the absolute button seat: every button-1 lookup misses (0% coverage). The game is seat-symmetric, and the D1 query API already solves this in the query layer: it exposes positions (BTN / BB) only and always looks them up as seats 0 / 1 of a button-0 game (`docs/API.md` decision 3). The A2 button-1 diagnostic stays at 0% by construction; only tools that query with absolute seat numbers on button-1 games are affected.
- 40k-iteration memory (A1, done): a large state space (`full` cap 2,031,912 info sets on the old all-in rule; 2,761,377 since day70) plus fat nodes, not a leak or float fragmentation. Node interning is merged (PR #6); `full` 40k is estimated at ~4 GiB peak and ~14 h single-threaded. Training has an RSS guard (`--max-rss-gb`, default 3, 0 disables).
- Measured (1,000 iters, `max_draw=5`, bucket, fast, seed 42): 114,110 nodes, ~0.59 s/iter, RSS 0.465 GB.

### Fixed bugs (do not regress; covered by `tests/test_regression_fixed_bugs.py`)
1. Exact floating-point equality in `game_state.py` caused infinite betting loops and `RecursionError` under `full` bet sizing. **Never use exact float equality for chip/bet logic** (use `CHIP_EPSILON`).
2. `hand_strategy_resolver.py` used the wrong bucket type for postdraw lookups (must be `PostdrawStrengthBucket`).
3. Type-check error in the postdraw strength bucket inspection script.
4. (day70) `BettingState._is_betting_round_complete` ended the round when at most one player was neither folded nor all-in, even if that player still owed chips: a player facing an all-in never got to call or fold. Now the round ends only when that player has matched the bet, and no raise is legal unless another player can still respond (`BettingState.legal_actions`, which `legal_actions._raise_is_legal` follows). `docs/proposals/ENGINE-all-in-round.md`.
5. (day81) `SampledBestResponse` let the responder seat play the profile (held-out baseline, unlearned fallback) with the exact key on `--postdraw-key relative` checkpoints: every postdraw lookup missed and it played uniform, so the baseline was not profile-vs-profile and the SBR gain was inflated. The responder now plays the profile in the profile's own key and menu actions (`_profile_step`); its learned response still uses exact keys and actions. Exact checkpoints are unchanged (fixed-seed SBR identical).

### Known limitations (do not "fix" without a new plan)
- SampledBestResponse (SBR) oscillates because action values reset every sweep. A cross-sweep accumulation fix was tried, made results worse, and was **reverted. Do not retry it.**
- The original per-information-set SBR is sample-starved (~0.5 visits per learned state per sweep) and failed the power test. The benchmark uses **grouped SBR** (`response_grouping=coarse_grouping`, approved day51 as an exception to A2's "non-algorithmic changes only" rule), which passed the power test for both seats. It is a **lower bound** on exploitability and grows with the response budget, so SBR numbers are comparable only at the same preset. It cannot detect leaks much smaller than ~0.4 chips/deal at the standard validation size.

## 4. Non-negotiable engineering principles

1. Correctness before scale. Root-cause diagnosis before adding iterations. "Train longer" is not a fix.
2. Incremental, testable changes. No large refactors without a stated reason. Preserve the working architecture.
3. Preserve reproducibility (fixed seeds, deterministic benchmarks) and existing diagnostic/logging scripts.
4. One major variable per experiment.
5. No performance optimization before correctness, and **every optimization must reproduce identical results under a fixed seed** (same node count, same strategies) versus the baseline.
6. Technical substance over cosmetics. Do not reformat or restyle code.
7. If the user proposes an incorrect interpretation, say so directly.

For **every** proposed fix state: the failure mode it addresses, why it should work, how to test it, and what result would falsify it.

## 5. CFR correctness checklist (keep true at all times)

- Info-set keys are deterministic; identical information states give identical keys. Strategically equivalent states merge; distinct ones do not.
- Regrets update for the correct acting player. Counterfactual reach uses opponent reach and chance reach correctly.
- Strategies sum to 1, no NaN or inf. Regret matching handles negative regrets.
- Average-strategy accumulation uses the intended weighting at the correct info sets. Strategy-sum weights are nonnegative.
- Terminal utilities are zero-sum. Pot and commitments reconcile.
- Legal actions are identical in training and evaluation for equivalent states, and nonempty at nonterminal decision nodes.
- Betting and draw histories are encoded consistently across modules.
- Raise sizes are legal (pot, stack, call, commitment constraints).

### Fragmentation watch-list
Floating-point pots/stacks/bets (`PublicNodeKey` holds raw floats), inconsistent chip rounding, history-encoding differences, action-label changes, legal-action ordering, abstraction/bucket differences, draw-history representation, absolute vs player-relative positions, eval keys differing from training keys. Investigate these **before** blaming too few iterations.

## 6. Frozen interfaces (change only via the owning workstream, with a version bump)

- `InformationState` / `PublicNodeKey` key format and the checkpoint schema (v3): changing either invalidates every checkpoint and requires retraining.
- Query API JSON format (owned by WS D1) and hand-class taxonomy (owned by WS D3).

## 7. Experiment logging standard

Every experiment records: configuration (`max_draw`, bet sizing profile, bucket config, iterations), seed(s), training time, node count, peak RSS, coverage by phase, missing-state distribution, current-vs-average diagnostics, a convergence metric, a policy performance metric. Fixed seeds and identical game configs for comparisons; repeat runs where practical. Results go in `docs/EXPERIMENT_LOG.md`; raw profiling output in `experiments/memory_profile/`.

## 8. Hard rules for code changes

- Inspect existing code before changing anything.
- No unrelated refactors, renames, or reformatting.
- Keep the existing architecture unless the user approves otherwise.
- Every change ships with a diagnostic or test and a stated expected output.
- After any behavior-preserving change, prove equivalence with a fixed-seed before/after comparison (node count, strategies).
- Never use exact float equality for chips/bets.
- Multi-core training: propose options and trade-offs first (`docs/PARALLEL_TRAINING_DESIGN.md`); do not implement without approval.
- End every task with a summary: what changed, why, how it was tested, the result.
- Commit with the next day-numbered message and push to the session's working branch (approved day56). Never rewrite history, never delete tracked files without being asked.
