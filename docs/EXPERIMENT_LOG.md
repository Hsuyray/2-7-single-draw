# Experiment log

Standard fields per run (from the handoff): configuration (`max_draw`, bet sizing, abstraction/bucket config, iterations), seed(s), training time, node count, peak RSS, coverage by phase, missing-state distribution, current-vs-average diagnostics, a convergence metric, and a policy-performance metric.

Raw profiling output from `scripts/profile_memory.py` goes to `experiments/memory_profile/` (CSV + `_report.txt`).

## Historical results (historical, superseded by newer runs)

These numbers come from earlier notes, not from runs in this repository's current state. Blank cells mean "not recorded". They were **not** re-verified.

**Superseded (day56):** the v1 "~98%" and v2 "~94%" coverage figures and the v1 / v2 file attributions below are replaced by the A2 benchmark reports ("A2 benchmark reports, report v2 (day55)" below): v1 96.8%, v2 92.8%, and `production_v2_maxdraw5.chk.gz` is the 8k run.

| ID | max_draw | Abstraction | Bet sizing | Train seed | Eval seed | Iterations | CFR nodes | Train time | Peak RSS | Coverage (overall) | Coverage by phase | Notes |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| H1 | 1 | bucket | fast | 42 | 100000 | 1,000 | 27,912 | 138.790 s | | 74.20% | predraw 76.74%, draw 64.40%, postdraw 90.98% | 957 of 3,710 evaluated decisions missing. Largest missing group: 226 at predraw, seat 0, pot 4.5, current bet 2.0, history length 0. |
| H1-cva | 1 | bucket | fast | 42 | | 1,000 | | | | | | Current-vs-average diagnostic (min visits 100, min updates 20): 574 nodes considered, 64 passed filters, 19 with zero strategy weight, 43 with L1 >= 0.5, 32 with L1 >= 1.0. One node: current = 100% fold vs average = 100% call. |
| v1 | 1 | [unknown] | full | [unknown] | | 20,000 | | | | ~98% | | `max_draw=1` is rules-incomplete. File presumably `checkpoints/production_v1.chk.gz` (not verified). |
| v2 | 5 | bucket | full (pot fractions 0.2/0.33/0.5/0.66/0.9/1.0/1.25, all-in, increment 0.1) | [unknown] | | 8,000 | 1,068,645 info sets | | | ~94% | | Rules-complete setting. Metadata read from `checkpoints/production_v2_maxdraw5.chk.gz` (stack 20, external sampling, schema v3). Hard cap for this config is 2,031,912 info sets (A1). The other v2 file (`..._v2.chk.gz`) was not read: the loader was killed by the container memory limit. |
| 40k | 5 | bucket | full (per user recollection, not verified) | [unknown] | | 40,000 (target) | | | > ~2 GB (reported) | | | **Killed for memory**; machine severely degraded. `checkpoints/production_v2_maxdraw5_40k.chk.gz.tmp` (52.9 MB) was left behind, i.e. the process died during a checkpoint write. Reported config: stack 20, bucket, full sizing. If so, the A1 hard cap is 2,031,912 info sets (~7.7 GB at 4 KB/node); see `docs/A1_REPORT.md`. |

Observation on H1: the pot 4.5 / current bet 2.0 group matches the blinds hard-coded in `scripts/save_training_checkpoint.py` (SB 1.0 + BB 2.0 + BB ante 1.5). Predraw, seat 0, history length 0 is the first decision of the hand, so 226 missing decisions there most likely means the evaluation reached first-decision hand buckets that 1,000 training deals never sampled. Hypothesis only.

## New runs (to be filled in by the user)

Use the same seed and game config when comparing runs. Record peak RSS from the profile CSV (`rss_gb` column max) or the training log (`process_rss=` lines).

| ID | Date | Command | max_draw | Abstraction | Bet sizing | Seed | Iterations | CFR nodes | Train time | Peak RSS | tracemalloc on? | Coverage (overall / by phase) | Notes |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| P0-tiny | | `python -m scripts.profile_memory --iterations 50 --sample-every 10` | 5 | bucket | fast | 42 | 50 | | | | yes | | |
| P0-small-rss | | `python -m scripts.profile_memory --iterations 1000 --sample-every 50 --no-tracemalloc` | 5 | bucket | fast | 42 | 1,000 | | | | no | | |
| P0-small-trace | | `python -m scripts.profile_memory --iterations 1000 --sample-every 50` | 5 | bucket | fast | 42 | 1,000 | | | | yes | | |
| (blank) | | | | | | | | | | | | | |
| (blank) | | | | | | | | | | | | | |
| (blank) | | | | | | | | | | | | | |

## A1 measurements (day35)

| Item | Config | Result | Source |
|---|---|---|---|
| Public tree | fast, stack 20, `max_draw=5` | 12 / 133 / 2,016 public nodes (predraw / draw / postdraw); info-set cap 346,353 | `scripts/enumerate_public_tree.py` |
| Public tree | full, stack 20, `max_draw=5` | 48 / 504 / 13,248; info-set cap 2,031,912 | same |
| Float fragmentation test | both | rounding to 6 dp merges 0 nodes | same |
| Node census | fast, 60 iters, Python 3.11 | 13,209 nodes, 3,997 B/node, 71% of bytes are equal-valued duplicate objects | `scripts/inspect_memory_model.py` |
| Profile (user) | fast, 1,000 iters | 114,110 nodes, 0.465 GB RSS, 590.8 s | `experiments/memory_profile/p0_small_rss.csv` |
| Profile (user) | fast, 300 iters, tracemalloc | 52,287 nodes, 0.569 GB RSS, 1065.8 s | `experiments/memory_profile/p0_trace300.csv` |

| Node census | fast, 100 iters, Python 3.12.9 (user) | 21,487 nodes, 3,881 B/node, 74% shareable, 1,026 B after sharing | `scripts/inspect_memory_model.py` |
| Node census | full, 100 iters, Python 3.12.9 (user) | 51,514 nodes, 3,788 B/node, 73% shareable, 1,024 B after sharing; 130.3 s | same |
| Profile (user) | full, stack 20, bucket, seed 42, 2,000 iters | 562,244 nodes (draw 53,181 / postdraw 495,860 / predraw 13,203); training 2,534 s; RSS after save 2.447 GB; **process peak 3.666 GB** | `scripts/profile_memory.py`, `experiments/memory_profile/a1_full_2k.csv` (local) |

Growth of the `full` configuration (cap 2,031,912 info sets): 100 iters 51,514 (2.5%), 2,000 iters 562,244 (27.7%), 8,000 iters 1,068,645 (52.6%, `production_v2_maxdraw5.chk.gz`). See `docs/A1_REPORT.md` section 8 for the memory projections.
| Node census after interning | fast, 60 iters, Python 3.11 | 13,209 nodes (unchanged), 1,161 B/node (was 3,997), fingerprints before/after identical | `scripts/inspect_memory_model.py`, `scripts/fingerprint_node_store.py` |

| Profile with interning (user) | full, stack 20, bucket, seed 42, 2,000 iters, Python 3.12 | 562,244 nodes (identical at all 20 samples); RSS before save 0.618 GiB (was 2.097), after save 0.667 GiB (was 2.447), **process peak 1.381 GiB (was 3.666)**; iters 1,000-2,000 took 1,264 s (was 1,245 s). Total time 13,587 s inflated by stalls at iters 500-900 (machine sleep/load, not interning) | `experiments/memory_profile/a1_full_2k_interned.csv` (local) |

Fingerprint comparison on Python 3.12 (user, day42): before/after identical (`Compare-Object` and `git diff --no-index` printed nothing).

## A2 baseline evaluation reports (day46)

`python -m scripts.evaluate_checkpoint <checkpoint>` (preset `standard`, seed 2027, button 0, deck seeds >= 1e9 so never training deals). Run in the cloud container (Python 3.13, 4 cores); times on the laptop will differ. Full reports: `experiments/eval/*.json` / `.txt`. Each checkpoint was evaluated twice; `--compare` reported the two JSON reports identical outside `timing` / `environment`.

| Metric | v1 `production_v1` | v2 `production_v2_maxdraw5` |
|---|---|---|
| Config | max_draw 1, bucket, full sizing, 20,000 iters | max_draw 5, bucket, full sizing, 8,000 iters |
| Strategies (info sets) | 305,175 | 1,068,645 |
| Invalid strategies / action-space mismatches / max zero-sum error | 0 / 0 / 8.9e-15 | 0 / 0 / 8.9e-15 |
| Stored strategies near-uniform (pre / draw / post) | 78% / 86% / 70% | 82% / 93% / 81% |
| Coverage overall (20k deals) | 96.83% ± 0.06 | 92.78% ± 0.08 |
| Coverage pre / draw / post | 97.28 / 94.79 / 99.81% | 94.55 / 87.25 / 97.76% |
| Played decisions near-uniform (pre / draw / post) | 10.8 / 23.1 / 18.1% | 19.3 / 46.1 / 27.3% |
| Deals with any missing decision | 9.27% | 22.41% |
| First miss: pre / draw / post (deals) | 995 / 841 / 18 | 2,110 / 2,202 / 171 |
| Largest missing public node | root (pot 4.5, bet 2): 378 | root: 790 |
| Button-1 coverage (diagnostic) | 0.00% | 0.00% |
| Self-play seat 0 (chips/deal) | +1.20 ± 0.07 | +0.73 ± 0.07 |
| vs uniform (duplicate, 5k pairs) | +1.86 ± 0.08 | +1.12 ± 0.09 |
| vs call_station | +1.15 ± 0.09 | **+0.06 ± 0.11** |
| SBR gain seat 0 / seat 1 (mean of 5, sd) | -0.49 (0.31) / +0.70 (0.36) | -0.42 (0.43) / -0.17 (0.40) |
| SBR mean over seats (se over repeats) | +0.11 ± 0.09 | -0.30 ± 0.10 |
| SBR per-run gain se | 0.34-0.37 | 0.41-0.43 |
| Load time / total time / peak RSS | 33 s / 14 min / 2.0 GB | 147 s / 49 min / 8.2 GB |

Reading (confirmed = measured above; the rest is hypothesis):
- Confirmed: the old ~94-98% coverage numbers overstate training. A large share of decisions that "hit" a stored strategy hit a uniform one (v2 draw: 46%). Draw is the weakest phase in both.
- Confirmed: v2 vs call_station is +0.06 ± 0.11 (v1: +1.15). Corrected reading (day49): this is **not** a failure by itself. In this two-player zero-sum game, in the seat-swapped duplicate format, an equilibrium strategy guarantees at least the game value 0 against any opponent; it does not promise to beat a weak opponent by much, and a larger margin does not mean closer to equilibrium (a maximally exploitative strategy would win more). Only a significant **loss** would prove the profile exploitable. The result is consistent with that guarantee and gives no evidence either way about convergence. Gate Q4 was changed to "does not lose" accordingly (`solver/benchmark_gates.py`).
- Confirmed: at this budget (100 response deals, 3 sweeps) SBR does not find a response better than the profile on held-out deals (v2 mean -0.30; v1 seat 0 negative in all 5 repeats; every run used all 3 sweeps). It cannot detect exploitability at this size and is not usable as a gate yet. Two hypotheses (A2_DESIGN section 11): (a) overfitting to 100 deals; (b) **fallback bias**, confirmed in code: on validation states the response never learned, it plays the profile's argmax, and for a uniform or missing strategy that is the first legal action, i.e. FOLD when facing a bet and stand pat on the draw. Experiment: `scripts/inspect_sbr_budget.py` (results below once run).
- Confirmed: `production_v2_maxdraw5.chk.gz` is the 8k run. `production_v2_maxdraw5_v2.chk.gz` still could not be loaded (killed), iteration count unknown.

## A2 SBR budget experiment (day50)

`python -m scripts.inspect_sbr_budget checkpoints/production_v1.chk.gz --check-report experiments/eval/production_v1__9069fb8b__standard__s2027.json` (user's laptop; budgets 100/300/1,000, 3 repeats, validation 1,000, sweeps <= 3, seed 2027). `CHECK OK`: the 100-deal production gains equal the standard report exactly.

| Budget | Seat | Argmax gain (sd) | Sample-fallback gain (sd) | Fallback share | Tied fallback | States learned |
|---|---|---|---|---|---|---|
| 100 | 0 | -0.36 (0.36) | -0.52 (0.44) | 66.8% | 22.8% | ~8.5k |
| 100 | 1 | +0.48 (0.20) | +0.01 (0.02) | 82.9% | 22.0% | ~7.2k |
| 300 | 0 | -0.67 (0.56) | -0.73 (0.16) | 43.6% | 19.9% | ~21.3k |
| 300 | 1 | +0.27 (0.10) | -0.22 (0.16) | 62.2% | 20.8% | ~17.3k |
| 1,000 | 0 | -0.43 (0.37) | -0.41 (0.41) | 21.6% | 13.0% | ~50k |
| 1,000 | 1 | +0.48 (0.50) | -0.25 (0.29) | 34.5% | 16.2% | ~40.5k |

Per-run gain se 0.34-0.39 throughout. Time per run: ~45 s (100), ~110 s (300), ~320-590 s (1,000).

Follow-up measurement (container, v1, seat 0, 1 repeat, validation 200): responder-state visits per learned state per sweep: **0.44** at 100 deals (97% of states <= 1 visit per sweep), **0.53** at 300 deals (94%).

Reading:
- Confirmed: (a) overfitting is falsified. Mean gain over seats is +0.06 / -0.20 / +0.02 for 100 / 300 / 1,000 deals: no rise over a 10x budget, although the fallback share fell from 67-83% to 22-35%.
- Confirmed: (b) the fallback bias is falsified, in the opposite direction. Sampling the profile on unlearned states is not better than the argmax: equal for seat 0 (mean difference -0.07 over 9 runs) and worse for seat 1 in all 9 runs (mean -0.57). Likely cause (hypothesis): folding / standing pat is cheaper than playing a uniform strategy that includes large raises with any hand.
- Confirmed: (c) SBR is sample-starved by construction. Learned states grow about linearly with deals (40-84 new states per deal), so each state's pure action is picked from roughly one sampled value per action, and values reset every sweep. More deals add states, not samples per state. The gain therefore measures replacing the profile's mixed strategy with noise-picked pure actions, which can be negative. **At any affordable budget the current SBR cannot estimate exploitability.** It stays ungated and is marked inconclusive in reports.
- Not retried: cross-sweep value accumulation (reverted earlier, CLAUDE.md).

## A2 SBR power test, first v1 run (day52)

`python -m scripts.inspect_sbr_power checkpoints/production_v1.chk.gz` (user's laptop, day51 code; leaks 0 / 0.1 / 0.3 / 1, response 300, validation 1,000, sweeps <= 3, 2 repeats, seed 2027). Gain = mean of 2 runs ± mean per-run se.

| Responder | Mode | Leak 0 | 0.1 | 0.3 | 1 | Verdict |
|---|---|---|---|---|---|---|
| seat 0 | reference exploit | -1.94 | -0.51 | -0.38 | +0.75 ± 0.11 | |
| seat 0 | per_state | -0.20 ± 0.35 | -0.19 | -0.29 | +0.38 ± 0.17 | PASS (51% of reference) |
| seat 0 | grouped | +0.51 ± 0.36 | +0.43 | -0.15 | **+1.70 ± 0.22** | PASS |
| seat 1 | reference exploit | -1.02 | -0.01 | +0.18 | +0.095 ± 0.05 | |
| seat 1 | per_state | +0.23 | +0.53 | +0.31 | -0.03 ± 0.04 | (invalid test, see below) |
| seat 1 | grouped | +0.36 | +0.08 | +0.69 | +0.07 ± 0.04 | (invalid test, see below) |

Fallback share: grouped 2-8% (except seat 1 leak 1), per_state 38-70%. Policy keys: grouped ~6-7k vs per_state ~17-22k at 300 deals.

Reading:
- Confirmed: with the leak in seat 1, grouped SBR finds the full leak at +1.70 ± 0.22, more than the hand-written exploit (+0.75); the original per-state SBR finds only +0.38 ± 0.17. Grouped is the clearly stronger detector.
- Confirmed: the seat 1 rows are a **test-design error**, not an estimator failure. The day51 leak applied to every state with FOLD, including seat 0's first decision facing the big blind. At leak 1 seat 0 folds every hand at once, so seat 1 never acts: reference exploit +0.095, SBR runs took 6-8 s with 108-289 policy keys and 88-100% fallback.
- Fix (day52): the leak applies only when the opponent's last public action is a voluntary raise; a P0 check marks a test "INVALID" when the reference exploit itself is not significant. On v1, all 79,010 seat-1 FOLD states face a voluntary raise (0 differ), so the seat-0 responder results above are unchanged by the fix; 1,348 seat-0 root FOLD states are now excluded.
- Not yet shown: power for small leaks (0.1, 0.3). Per-run se ~0.35 at 1,000 validation deals is larger than those leaks' effect; the hand-written reference does not gain there either.
- Pending: rerun with `--responder-seats 1` on the day52 code.

## A2 SBR power test, seat 1 rerun (day53)

`python -m scripts.inspect_sbr_power checkpoints/production_v1.chk.gz --responder-seats 1 --out-dir experiments/eval/power_seat1` (user's laptop, day52 code: leak only after a voluntary raise). Leak 0 rows are bit-identical to the day51 run (same seeds; the rule change does not touch leak 0).

| Responder | Mode | Leak 0 | 0.1 | 0.3 | 1 | Verdict |
|---|---|---|---|---|---|---|
| seat 1 | reference exploit | -1.02 | -1.13 | -0.19 | **+1.98 ± 0.22** | P0 ok |
| seat 1 | per_state | +0.23 ± 0.36 | +0.24 | -0.21 | +0.31 ± 0.22 | **FAIL** (16% of reference) |
| seat 1 | grouped | +0.36 ± 0.38 | +0.55 | +0.36 | **+3.13 ± 0.24** | **PASS** |

Combined with day52 (seat 0): grouped SBR passes P0-P3 for both seats and beats the hand-written exploit at full leak in both (+1.70 vs +0.75, +3.13 vs +1.98); per-state SBR passes seat 0 only marginally (51%) and fails seat 1 (16%). Neither detects the 0.1 / 0.3 leaks at 1,000 validation deals (per-run se ~0.35-0.39; the reference does not gain there either).

Decision (day53): grouped SBR (`coarse`) replaces per-state SBR in `scripts/evaluate_checkpoint.py` (report version 2). The day46-48 v1 / v2 reports (version 1) remain valid for every section except SBR. No-leak grouped gain on v1 at 300 response deals: seat 0 +0.51 ± 0.36, seat 1 +0.36 ± 0.38 (not significant individually); this is the first plausible lower-bound reading for v1, pending the grouped budget curve.

## A2 grouped SBR budget curve, v1 (day54)

`python -m scripts.inspect_sbr_budget checkpoints/production_v1.chk.gz --grouping coarse` (user's laptop, day53 code; budgets 100/300/1,000, 3 repeats, validation 1,000, sweeps <= 3, seed 2027). No leak planted.

| Response deals | Seat 0 gain (sd) | Seat 1 gain (sd) | Mean over seats | Fallback | Policy keys | Time per run |
|---|---|---|---|---|---|---|
| 100 | +0.13 (0.34) | -0.26 (0.26) | -0.07 | 8-14% | ~3.9k | ~110 s |
| 300 | +0.09 (0.35) | +0.16 (0.48) | +0.12 | 3-5% | ~6.7k | ~290 s |
| 1,000 | **+1.21 (0.79)** | **+1.36 (0.35)** | **+1.28** | 0.5-1% | ~9.9k | ~780-930 s |

Per-run gain se 0.36-0.40 throughout.

Reading:
- Confirmed: at 1,000 response deals all 6 runs are positive (+0.45 to +2.02) on held-out validation deals. **v1 is exploitable by at least ~1.3 chips per deal per seat (~0.64 BB/hand, ~640 mbb/hand).** This is a lower bound; the gain is still rising with the budget, so the true value is higher.
- Confirmed: grouped SBR has no power at 100 deals (the previous standard preset) and little at 300. The standard preset now uses 1,000 response deals x 2 repeats per seat.
- Confirmed: no significantly negative gain at any budget (validity, P3).
- Measurement bug (script only, fixed day54): in grouped mode the "sample" probe looked up learned actions by raw state instead of group key, so it never found one and played the profile against itself; that column (mean about -0.04 over 18 runs) is a noise check, not a fallback comparison. The "visits/state" column counted states, not groups. The production gains above are unaffected.
- Because the lower bound grows with the response budget, SBR numbers are comparable only at the same preset.

## A2 benchmark reports, report v2 (day55)

`python -m scripts.evaluate_checkpoint <checkpoint>` (user's laptop, Windows 11, Python 3.12.9, preset standard, seed 2027, grouped SBR 1,000 response deals x 2 repeats per seat).

| Metric | v1 `production_v1` | v2 `production_v2_maxdraw5` |
|---|---|---|
| Gates v1 verdict | FAIL (Q1, Q3) | FAIL (Q1, Q2, Q3) |
| **Grouped SBR lower bound, mean over seats** | **+1.57 chips/deal** (4 runs +1.14 to +2.02, per-run se ~0.37) | **+2.47 chips/deal** (4 runs +2.11 to +2.80, per-run se ~0.47) |
| SBR fallback share | 0.3-1.4% | 1.0-1.2% |
| Policy keys learned per run | ~9.5-10k | ~60-66k |
| SBR time (4 runs) | 1,395 s | 10,841 s |
| Total time / peak RSS | ~26 min / 1.98 GB | ~3.1 h / 8.14 GB |

Reading:
- Confirmed: **reproducible across platforms.** The new v1 report (Windows, Python 3.12.9) is identical to the day46 report (Linux container, Python 3.13.17) in every section except SBR (checkpoint, setup, static, coverage, button-1 diagnostic, baselines, current_vs_average compared as JSON). The v2 summary numbers outside SBR also match the day46 v2 report. The four v1 SBR gains equal the same-seed runs of the grouped budget curve exactly.
- Confirmed: both checkpoints are clearly exploitable; every SBR run is positive and far above its se. v2's lower bound (+2.47) is higher than v1's (+1.57), but they are different games (max_draw 5 vs 1), so the numbers are not a like-for-like ranking.
- v2 needs ~3 h and 8 GB for a standard report on the laptop; SBR is 95% of that.

## B2 draw-decision analysis (day57-59)

`python -m scripts.inspect_draw_decisions <checkpoint>` (20,000 self-play deals, seed 2027, same deals as the benchmark coverage section). Avoidable mistakes = breaking a made 7-low or keeping a pair when the state has an action free of it.

| | v1 (`max_draw=1`, 6 draw actions) | v2 (`max_draw=5`, 32 draw actions) |
|---|---|---|
| Draw decisions | 30,086 | 30,168 |
| Avoidable mistake probability, all / trained | 15.1% / 8.5% | 11.5% / 4.0% |
| Missing + near-uniform share of draw decisions | 27% | 53% |
| Expected cards drawn, trained (uniform) | 0.76 (0.83) | 2.35 (2.50) |
| Made 8 / 9, trained, expected cards drawn | 0.51 | 2.27 |

Reading:
- Confirmed: the discard mapping and draw_count encoding are correct (`tests/test_draw_mapping_properties.py`).
- Confirmed: draw quality is dominated by under-training. In v2 even "trained" states (not within 1e-6 of uniform) are close to uniform: made 8 / 9 hands, which should mostly stand pat, draw 2.27 cards on average.
- The 1e-6 near-uniform test (A2 Q3) understates how untrained a checkpoint is; a distance-from-uniform metric is proposed to A2.
- v1 and v2 mistake rates are not comparable (different action sets).
- Details and proposals: `docs/proposals/B2-draw-analysis.md`.

## C1 resumable training, step 1 verification (day59)

`save_training_checkpoint.py --state-output / --resume` (training state file, `solver/training_run.py`; v3 checkpoint unchanged). Windows, Python 3.12.

| Check | Config | Result |
|---|---|---|
| Resume = uninterrupted (cross-process) | bucket, `max_draw=5`, fast, seed 42, 30 + 30 vs 60 | 13,209 nodes, identical sha256 node fingerprint |
| Resume = uninterrupted (tests) | exact / sequential, exact / fixed, bucket / `max_draw=5`; 4 -> 7 -> 10 vs 10; RSS-guard stop at 2 -> 6 vs 6 | identical fingerprints and checkpoints |
| No new flags, before vs after the change | bucket / `max_draw=5` / fast / 40 iters; exact / `max_draw=1` / full / fixed seed 7 / 30 iters | identical strategies (8,916 / 1,882); metadata differs only in `created_at_utc` |
| Full test suite | | 874 passed |


T5 (day60, laptop): `full`, bucket, `max_draw=5`, seed 42, 2,000 iterations, batch 500, RSS guard off.

| Item | Value |
|---|---|
| Nodes at 500 / 1,000 / 1,500 / 2,000 | 213,501 / 356,412 / 471,899 / 562,244 |
| Wall time | 3,063 s (batch 4 took 1,010 s vs ~620-675 s for batches 1-3; not investigated) |
| File sizes | `.chk.gz` 5.6 MB, `.state.gz` 16.4 MB |
| Stored `peak_rss_gb` (read before the state write) | 1.42 GB at 2,000 |
| Reload of the 2k state, then save both files | load 7.0 s, RSS 1.05 GB; checkpoint save 18.9 s, peak 1.535 GB; state save 13.8 s, peak unchanged |

Reading: confirmed that saving the state does not raise the peak above the checkpoint save, so the 5-7 GiB concern in `docs/C1_DESIGN.md` 2.5 is refuted. The stored peak missed the state write itself; the script now also prints the peak after each state save.

## C1 first library solution, 8k (day63)

`python -m scripts.solve_library train hu_d5_full_bucket_s20 --until 8000` on the laptop: `full`, bucket, `max_draw=5`, seed 42 sequential, batch 500, RSS guard 10 GB. One segment, no interruption.

| Item | Value |
|---|---|
| Nodes at 500 / 2,000 / 4,000 / 8,000 | 213,501 / 562,244 / 800,762 / 1,068,645 |
| Wall time | 27,003 s (~7.5 h); 1,420-1,790 s per 500-iteration batch |
| RSS | 1.39 GB while training; peak 2.88 GB in the last batch (checkpoint + state save) |
| Files | checkpoint 13.2 MB, state 42.3 MB |

Reading:
- Confirmed: the 8k checkpoint has the same 1,068,645 strategies as `production_v2_maxdraw5.chk.gz`, all values identical; metadata differs only in `created_at_utc`. The library pipeline reproduces the v2 training exactly.
- Confirmed: node counts for the first 2,000 iterations match T5.
- Inference: the 8k standard evaluation will reproduce the v2 report (FAIL: Q1, Q2, Q3, Q6), since the benchmark is deterministic.
- Not explained: the first 2,000 iterations took 6,200 s vs 3,063 s in T5 with identical node counts. Hypothesis: laptop power mode, thermals or other load; the training loop did not change between the two runs.

## C1 library solution, 16k (day64)

Resumed from the 8k state (second segment, no interruption).

| Item | 8k | 16k |
|---|---|---|
| Nodes | 1,068,645 | 1,332,829 |
| Segment wall time | 27,103 s | 16,197 s |
| Peak RSS | 2.88 GB | 3.84 GB |
| Stored strategies within 1e-6 of uniform (not visit-weighted) | 84.1% | 80.0% |
| Invalid strategies | 0 | 0 |

Reading: the 8k-16k segment ran at ~1,010 s per 500-iteration batch vs ~1,700 s at the end of the first segment, with more nodes, which supports the laptop-conditions hypothesis for the slow first run. Neither milestone has a standard evaluation yet.

## Engine all-in fix: equivalence and tree size (day70)

Change: a player facing an all-in can now call or fold, and no raise is legal unless another player can still respond (`docs/proposals/ENGINE-all-in-round.md` section 7).

Fixed-seed training fingerprints (seed 42, stack 20, `scripts/fingerprint_node_store.fingerprint_trainer`):

| Setting | Before | After |
|---|---|---|
| no raises, `max_draw=5`, bucket, 60 iters | 2,972 nodes, `285f49dfa430a9e2` | identical |
| no raises, `max_draw=2`, exact, 30 iters | 1,165, `7387557d3e4ffcf8` | identical |
| raise to 4 only (no all-in reachable), `max_draw=5`, bucket, 60 iters | 8,370, `b71f40c947fccdd8` | identical |
| `fast` (includes all-in), `max_draw=5`, bucket, 40 iters | 8,916, `608d5430545dd459` | 11,259, `3adfdeef3c62e715` (expected change) |

Public tree (`enumerate_public_tree --max-draw 5`, stack 20), info-set upper bound: `none` unchanged; `fast` 346,353 -> 498,681; `full` 2,031,912 -> 2,761,377 (+36%).

Training (`full`, `max_draw=5`, bucket, seed 42, 300 iters, cloud, both runs concurrent): 142,215 -> 170,391 nodes (+20%), ~1.07 -> ~1.09 s/iter.

Reading:
- Confirmed: settings without a reachable all-in are bit-identical, so the fix changes only all-in situations.
- Confirmed: every checkpoint trained before day70 (v1, v2, C1 8k / 16k) used the old rule; their benchmark results describe a different game.
- Confirmed: the old `test_sbr_power` reference assertion (gain > 2 SE) held with or without the planted leak (1.26 vs 1.33 at 300 deals); it now checks leaky gain > clean gain on the same decks and seeds.
- Inference: the A2 power-test results on v1 are old-rule results; rerun on the first new-rule checkpoint.

## C1 new-engine solution, 8k (day71)

`hu_d5_full_bucket_s20_e70`: day70 engine (all-in can be called or folded), stack 20, `max_draw=5`, bucket, `full` sizing (0.2-1.25 pot + all-in), external sampling, seed 42 sequential, 8,000 iterations, laptop (Windows, Python 3.12). Checkpoint sha256 `d222f14b...`.

Training:

| Item | old rule 8k (v2) | new rule 8k |
|---|---|---|
| Nodes | 1,068,645 | 1,342,329 (+26%) |
| Wall time | 7.53 h (slow laptop run) | 4.54 h |
| Peak RSS (incl. state save) | 2.88 GB | 3.26 GB (1.60 GB before the final save) |
| Batch time, iters 2k-8k | n/a | ~1,030-1,110 s / 500 iters |

Standard benchmark (preset `standard`, seed 2027; old-rule numbers describe a different game and are shown for scale only):

| Metric | v2 (old rule) | new 8k |
|---|---|---|
| Coverage overall (button 0) | 92.8% | 92.35% |
| Coverage predraw / draw / postdraw | | 93.85 / 86.81 / 96.63% |
| Near-uniform when played (predraw / draw / postdraw) | 19 / 46 / 27% | 21.2 / 45.0 / 29.3% |
| Deals with any miss | | 21.79% |
| Stored near-uniform (predraw / draw / postdraw) | | 83.6 / 93.7 / 82.3% |
| SBR gain seat 0 / seat 1 | | +3.16 / +4.10 |
| SBR lower bound (Q6 statistic) | +2.47 | +2.38 |
| vs uniform / vs call station | | +1.32 ± 0.12 / +0.15 ± 0.14 |
| Gates | FAIL Q1 Q2 Q3 Q6 | FAIL Q1 Q2 Q3 Q6 |
| Evaluation time / peak RSS | ~3.1 h / 8.1 GB | 4.0 h (SBR 3.9 h) / 1.84 GB |

Current-vs-average (`inspect_state_convergence`, 20,000 self-play deals, seed 2027), weighted by played decisions:

| Phase | Decisions | cur-vs-avg | share > 0.5 | avg-vs-uniform | median updates | updates < 10 |
|---|---|---|---|---|---|---|
| predraw | 48,301 | 0.605 | 61.7% | 0.297 | 6 | 59.8% |
| draw | 21,252 | 0.660 | 67.5% | 0.213 | 2 | 88.0% |
| postdraw | 9,822 | 0.587 | 53.0% | 0.290 | 6 | 63.5% |
| all | 79,375 | 0.618 | 62.2% | 0.274 | 5 | 67.8% |

Reading:
- Confirmed: hard gates H1-H3 pass on the new engine (valid strategies, stored action sets equal rebuilt legal actions, zero-sum).
- Confirmed: the new all-in branches are reached and under-trained: the second and fourth most-missed public nodes are "BTN shoves" (182 misses) and "BTN shoves, BB calls" (123).
- Confirmed: the played information sets have a median of 5 regret updates (draw: 2), and current and average strategies still differ by 0.62 (total variation) on average. This is direct evidence of under-training, not only a near-uniform count.
- Inference: the profile barely beats a calling station (+0.15 ± 0.14), which is consistent with that under-training.
- Not explained: evaluation peak RSS 1.84 GB vs 8.1 GB for v2. Hypothesis: v2's figure included the loader on the older code or other processes; not investigated.
- Next: 16k milestone (stopping rule: continue, too few evaluated milestones).

## C1 new-engine solution, 16k (day72)

`hu_d5_full_bucket_s20_e70` resumed from the 8k state (second segment, no interruption). Same settings as the 8k entry. Checkpoint sha256 `3d1a9887...`.

| Item | 8k | 16k |
|---|---|---|
| Nodes | 1,342,329 | 1,691,842 (+26%) |
| Segment wall time | 16,263 s (4.5 h) | 28,285 s (7.9 h) |
| Batch time (500 iters) | ~1,030-1,110 s | ~1,420-1,820 s |
| Peak RSS (incl. final state save) | 3.26 GB | 4.44 GB (2.53 GB before the save) |
| Coverage overall / predraw / draw / postdraw | 92.35 / 93.85 / 86.81 / 96.63% | 95.65 / 96.37 / 92.57 / 98.75% |
| Near-uniform when played (predraw / draw / postdraw) | 21.2 / 45.0 / 29.3% | 13.7 / 31.3 / 18.2% |
| Deals with any miss | 21.79% | 13.22% |
| Stored near-uniform (predraw / draw / postdraw) | 83.6 / 93.7 / 82.3% | 79.1 / 90.7 / 77.1% |
| SBR gain seat 0 / seat 1 | +3.16 / +4.10 | +2.73 / +3.30 |
| SBR mean over seats | +3.63 ± 0.31 | +3.01 ± 0.06 |
| SBR lower bound (Q6 statistic) | +2.38 | +1.76 |
| vs uniform / vs call station | +1.32 ± 0.12 / +0.15 ± 0.14 | +1.97 ± 0.12 / +0.72 ± 0.14 |
| Gates | FAIL Q1 Q2 Q3 Q6 | FAIL Q1 (draw only) Q2 Q3 Q6 |
| Evaluation time / peak RSS | 4.0 h / 1.84 GB | 5.6 h / 2.42 GB |

Current-vs-average (20,000 self-play deals, seed 2027), weighted by played decisions:

| Phase | cur-vs-avg 8k -> 16k | avg-vs-uniform | median updates | updates < 10 |
|---|---|---|---|---|
| predraw | 0.605 -> 0.582 | 0.297 -> 0.335 | 6 -> 12 | 59.8 -> 44.6% |
| draw | 0.660 -> 0.687 | 0.213 -> 0.298 | 2 -> 4 | 88.0 -> 75.0% |
| postdraw | 0.587 -> 0.553 | 0.290 -> 0.343 | 6 -> 12 | 63.5 -> 43.9% |
| all | 0.618 -> 0.609 | 0.274 -> 0.325 | 5 -> 8 | 67.8 -> 53.3% |

Reading:
- Confirmed: every quality metric improved from 8k to 16k (coverage, near-uniform share, SBR, baselines); hard gates still pass.
- Confirmed: the draw phase is the weakest: the only phase failing Q1's per-phase coverage, the highest near-uniform share (31%), median 4 regret updates, and the only phase whose current-vs-average distance grew.
- Confirmed: the all-in branches are still among the most-missed public nodes ("BTN shoves" 98, "BTN shoves, BB calls" 69), down from 182 / 123.
- Inference: the SBR mean fell by a factor of 0.83 over one doubling of iterations. A 1/sqrt(T) rate would give 0.71. At either rate, reaching the Q6 threshold (lower bound <= 0.2) needs several more doublings; single-threaded training alone does not get there in practical time. This is a trend from two points, not a measured rate.
- Not explained: the segment ran ~55% slower per batch than the first segment with only ~26% more nodes. The test suite before training also took 284 s vs 129-138 s on earlier days, so the laptop was slower from the start. Hypothesis: power mode, thermals, other load, or OneDrive syncing the ~GB training state written every 500 iterations into a synced folder. The training code did not change between segments.
- Next: 32k milestone (stopping rule: continue; needs a third evaluated point for the plateau rule).

## C1 new-engine solution, 32k (day73)

`hu_d5_full_bucket_s20_e70` resumed from the 16k state (third segment, no interruption). Same settings. Checkpoint sha256 `92196ad8...`.

| Item | 8k | 16k | 32k |
|---|---|---|---|
| Nodes | 1,342,329 | 1,691,842 | 2,047,494 |
| Segment wall time | 4.5 h | 7.9 h | 9.8 h (35,250 s) |
| Batch time (500 iters) | ~1,060 s | ~1,650 s | ~1,050 s |
| Peak RSS (final state save) | 3.26 GB | 4.44 GB | 5.70 GB (3.25 GB before the save) |
| Coverage overall / predraw / draw / postdraw | 92.35 / 93.85 / 86.81 / 96.63% | 95.65 / 96.37 / 92.57 / 98.75% | 97.71 / 98.11 / 95.92 / 99.64% |
| Near-uniform when played (predraw / draw / postdraw) | 21.2 / 45.0 / 29.3% | 13.7 / 31.3 / 18.2% | 8.1 / 21.2 / 10.4% |
| Deals with any miss | 21.79% | 13.22% | 7.36% |
| SBR gain seat 0 / seat 1 | +3.16 / +4.10 | +2.73 / +3.30 | +1.86 / +1.68 (seat 1 repeats +0.71 / +2.64) |
| SBR mean over seats | +3.63 | +3.01 | +1.77 |
| SBR SE used by Q6 / the stopping rule | 0.62 | 0.63 | 0.66 |
| SBR lower bound (Q6 statistic) | +2.38 | +1.76 | +0.45 |
| vs uniform / vs call station | +1.32 / +0.15 | +1.97 / +0.72 | +2.66 / +1.09 |
| Gates | FAIL Q1 Q2 Q3 Q6 | FAIL Q1 Q2 Q3 Q6 | FAIL Q3 (draw, postdraw) Q6 |

Current-vs-average (20,000 self-play deals, seed 2027), weighted by played decisions:

| Phase | cur-vs-avg 8k / 16k / 32k | avg-vs-uniform | median updates | updates < 10 |
|---|---|---|---|---|
| predraw | 0.605 / 0.582 / 0.546 | 0.297 / 0.335 / 0.366 | 6 / 12 / 23 | 59.8 / 44.6 / 28.9% |
| draw | 0.660 / 0.687 / 0.689 | 0.213 / 0.298 / 0.381 | 2 / 4 / 7 | 88.0 / 75.0 / 57.2% |
| postdraw | 0.587 / 0.553 / 0.520 | 0.290 / 0.343 / 0.386 | 6 / 12 / 23 | 63.5 / 43.9 / 25.0% |
| all | 0.618 / 0.609 / 0.586 | 0.274 / 0.325 / 0.373 | 5 / 8 / 16 | 67.8 / 53.3 / 37.0% |

Reading:
- Confirmed: Q1 and Q2 now pass; every quality metric improved again. Only Q3 (draw 21.2%, postdraw 10.4% vs 10%) and Q6 (lower bound +0.45 vs 0.2) fail.
- **Confirmed: the stopping rule's "stop: plateaued" verdict contradicts the data.** The SBR mean fell at every milestone (3.63 -> 3.01 -> 1.77). The rule stops when neither of the last two drops exceeds 2 x combined SE. With SE ~0.63 per milestone, that threshold is ~1.8 chips per doubling: 8k->16k dropped 0.62 (threshold 1.77), 16k->32k dropped 1.25 (threshold 1.85). Over 8k->32k the drop is 1.87 vs threshold 1.81, which is significant. The rule treats "a drop too small to detect at this noise" as "no drop". The code implements the documented rule (C1_DESIGN 3.3) correctly; the rule itself has too little power. Proposal in C1_DESIGN 8.12.
- Confirmed: the draw phase is the remaining bottleneck. Its median regret updates (7) lag the betting phases (23), its near-uniform share is twice the gate, and its current-vs-average distance did not fall (0.66 -> 0.69 -> 0.69) while the betting phases' did.
- Inference: in external-sampling MCCFR the current strategy stays noisy even when the average converges, so cur-vs-avg is not expected to reach 0; its trend across phases is the signal, not its level.
- Inference: the 16k segment's slowness was laptop conditions: this segment ran at ~1,050 s per batch again with more nodes, and the test suite took 133 s (vs 284 s before the 16k run).
- Not explained: SBR seat 1 repeats disagree by 1.9 chips (+0.71 / +2.64), more than the per-run SE (0.65) suggests. Consistent with the known SBR oscillation (CLAUDE.md, known limitations); not investigated.

## Average-strategy weighting: current vs simple averaging (day74, cloud)

One external-sampling run recording both averages (`scripts/compare_average_modes.py`, fingerprint identical to the unmodified trainer): `max_draw=5`, bucket, `fast` sizing, stack 20, seed 42; 8,000 iterations in 4,339 s, 358,987 nodes; eval peak RSS 0.6–1.0 GB. A2 `standard`, seed 2027. Reports in `experiments/average_modes/eval/`; design and full table in `docs/proposals/CFR-average-weighting.md` section 7.

| | current 8k | simple 8k |
|---|---|---|
| coverage | 94.29% | 94.73% |
| near-uniform when played (pre / draw / post) | 14.8 / 36.1 / 16.4% | 8.4 / 26.1 / 12.1% |
| SBR mean | 3.71 ± 0.12 | 3.76 ± 0.07 |
| vs uniform / vs call_station | +1.48 / +0.46 | +1.82 / +0.73 (± 0.12–0.15) |
| head-to-head (simple vs current) | | +0.08 ± 0.13 |

Simple averaging is less uniform in every phase and better against the fixed baselines; SBR and head-to-head show no difference (SBR's per-run SE is ~0.6). Nothing got significantly worse. Not falsified; adopted (user, day75).

## Linear CFR: simple + linear vs simple + uniform (day75, cloud)

`scripts/train_weighting_variant.py` (same deal sequence as the day74 run, so simple + uniform is the day74 simple checkpoint): `max_draw=5`, bucket, `fast` sizing, stack 20, seed 42, `--average-mode simple --iteration-weighting linear`. 2k in 1,209 s / 217,834 nodes; 8k in 5,253 s / 364,825 nodes (uniform: 358,987); eval peak RSS 1.03 GB. A2 `standard`, seed 2027, `--previous` = simple + uniform at the same iteration count. Reports in `experiments/linear_cfr/eval/`; full table in `docs/proposals/CFR-linear-weighting.md` section 7.

| 8k | simple + uniform | simple + linear |
|---|---|---|
| coverage | 94.73% | 94.88% |
| near-uniform when played (pre / draw / post) | 8.36 / 26.07 / 12.13% | 8.38 / 25.84 / 11.46% |
| SBR mean | 3.76 ± 0.07 | 2.84 ± 0.97 |
| vs uniform / vs call_station | +1.82 / +0.73 | +1.80 / +0.61 (± 0.12–0.15) |
| head-to-head (linear vs uniform) | | −0.06 ± 0.14 |

No metric differs by more than ~1 SE except postdraw near-uniform (−0.7 points, ~2 SE). The lower SBR mean comes with one very noisy seat (sd 1.89) and is within 1 SE. 2k was also within noise. By the proposal's falsification rule: **not adopted** at this scale; the code stays (default `uniform`). Hypothesis (untested): linear weighting discounts early regrets, but draw nodes get only a handful of updates by 8k, so per-node sample count, not early-iteration weight, is the bottleneck.

## C1 simple-averaging solution, 8k (day76, laptop)

`hu_d5_full_bucket_s20_e70s`: same game and settings as `hu_d5_full_bucket_s20_e70` (`max_draw=5`, bucket, `full` sizing, external sampling, seed 42 sequential) except `average_mode=simple`. `solve_library train --until 8000`, one segment: 27,906 s, 1,342,329 info sets (identical to e70 8k, as expected: same traversal and regrets), peak RSS 3.36 GB (during the final save). A2 `standard`, seed 2027: report in `solutions/hu_d5_full_bucket_s20_e70s/eval/`, checkpoint sha256 `04060610…`.

| 8k | e70 (reach) | e70s (simple) |
|---|---|---|
| coverage | 92.35% | 92.98% |
| near-uniform when played (pre / draw / post) | 21.15 / 45.03 / 29.28% | 13.76 / 33.37 / 21.89% |
| deals with any miss | 21.79% | 20.29% |
| SBR mean (lower bound) | 3.63 ± 0.31 (+2.38) | 3.49 ± 0.12 (+2.24) |
| vs uniform / vs call_station | +1.32 / +0.15 | +1.77 / +0.19 (± 0.12–0.15) |
| self-play seat 0 | +0.89 ± 0.10 | +0.84 ± 0.10 |

Gates FAIL (Q1, Q2, Q3, Q6), as e70 8k. Replicates the day74 fast-sizing result at full sizing: less uniform in every phase, better vs uniform (~2.6 SE), no detectable difference in SBR or vs call_station. Head-to-head e70s vs e70 not run yet.

Timing: training took 71% longer than e70 8k (16,341 s) and SBR 54% longer (21,523 s vs 13,984 s). SBR does not depend on the average mode, and a cloud timing of 300 full-sizing iterations gave reach 381 s / simple 384 s (same nodes, 170,391). Likely cause: the laptop ran slower during this run (power / thermal / other load), not the code. Not verified on the laptop.

## Draw-action sampling (day76, cloud)

`--draw-action-sampling k` (`CFRTrainer.draw_action_sampling`; default 0 = unchanged, fingerprints identical): at the traverser's draw nodes each discard action is expanded with probability min(1, max(0.05, k·σ)), importance-weighted (unbiased; needs external sampling + simple averaging). Design: `docs/proposals/CFR-draw-action-sampling.md`. Diagnosis (2k fast run): per iteration only one hand bucket per draw public node is updated; 32 draw actions each expand a full postdraw subtree, so 372 of 458 node visits per iteration are postdraw under the traverser's draw branches.

Run: `scripts/train_weighting_variant.py`, `max_draw=5`, bucket, `fast` sizing, stack 20, seed 42, simple + uniform (same deal sequence as day74). k=4: 8k 838 s / 207,535 nodes, 32k 3,610 s / 365,807 nodes. k=0 baseline: 8k 4,833 s / 358,987 nodes (identical to day74 simple 8k, report identical). Concurrent cloud jobs, so timings are rough. A2 `standard`, seed 2027, reports in `experiments/draw_sampling/eval/`; head-to-head vs k=0 8k.

| | k=0 8k | k=4 8k | k=4 32k (less time) |
|---|---|---|---|
| training s | 4,833 | 838 | 3,610 |
| coverage | 94.73% | 92.64% | 98.13% |
| near-uniform when played (pre / draw / post) | 8.36 / 26.07 / 12.13% | 8.73 / 24.28 / 45.71% | 2.90 / 9.10 / 12.66% |
| deals with any miss | 14.49% | 19.51% | 5.92% |
| SBR mean | 3.76 | 4.12 | 2.22 |
| vs uniform / vs call_station | +1.82 / +0.73 | +1.05 / +0.37 | +1.94 / +0.37 (± 0.12–0.15) |
| head-to-head vs k=0 8k | | −0.81 ± 0.14 | −0.14 ± 0.14 |
| gates failing | Q1 Q2 Q3 Q6 | Q1 Q2 Q3 Q6 | Q3 (postdraw only), Q6 |

Equal iterations: worse (expected noise cost). Equal (less) wall-clock: draw near-uniform 26% → 9%, coverage +3.4 points (Q1, Q2 pass for the first time), SBR −1.54 (~3 SE or more); vs uniform and head-to-head within 1 SE. vs call_station −0.37 (~1.8 SE): below the 2 SE falsification threshold, to watch. No falsification condition triggered: k=4 recommended. Single seed, fast sizing; the speed-up at `full` sizing is not measured.



## C1 draw-action sampling solution, 32k (day77, laptop)

`hu_d5_full_bucket_s20_e70s_ds4` = `hu_d5_full_bucket_s20_e70s` + `--draw-action-sampling 4` (one variable). `solve_library train --until 32000`: 8k 4,553 s / 619,822 info sets, 16k 10,294 s / 908,799, 32k 23,374 s / 1,242,223; peak RSS 3.85 GB (final save). A2 `standard`, seed 2027: `solutions/hu_d5_full_bucket_s20_e70s_ds4/eval/`, sha256 `b46947ea…`; gates FAIL Q3 (draw, postdraw) and Q6; Q1, Q2 pass. Head-to-head reports in `experiments/eval/ds4_32k_vs_e70s_8k/` and `experiments/eval/ds4_32k_vs_e70_32k/`. e70 is reach averaging, e70s / ds4 simple: only e70s 8k is a one-variable comparison.

| | e70 8k | e70s 8k | **ds4 32k** | e70 16k | e70 32k |
|---|---|---|---|---|---|
| training s (laptop) | 16,341 | 28,011 | **23,374** | 44,779 | 80,143 |
| info sets | 1,342,329 | 1,342,329 | 1,242,223 | 1,691,842 | 2,047,494 |
| coverage | 92.35% | 92.98% | 97.03% | 95.65% | 97.71% |
| near-uniform when played (pre / draw / post) | 21.2 / 45.0 / 29.3% | 13.8 / 33.4 / 21.9% | 5.2 / 13.5 / 22.9% | 13.7 / 31.3 / 18.2% | 8.1 / 21.2 / 10.4% |
| deals with any miss | 21.79% | 20.29% | 9.93% | 13.22% | 7.36% |
| SBR mean | 3.63 | 3.49 | 2.58 | 3.01 | 1.77 |
| vs uniform / vs call_station | +1.32 / +0.15 | +1.77 / +0.19 | +2.11 / +0.48 | +1.97 / +0.72 | +2.66 / +1.09 |
| head-to-head (ds4 32k vs) | | +0.13 ± 0.14 | | | −1.08 ± 0.14 |

- Speed-up at `full` sizing on the laptop: ~3.5× per iteration (8k 4,553 s vs e70 16,341 s; 32k 23,374 s vs 80,143 s), not the 6.9× of the cloud's first 300 iterations. e70s 8k (28,011 s) ran on a slow laptop day.
- vs e70s 8k (less time): draw near-uniform 33.4 → 13.5%, predraw 13.8 → 5.2%, coverage +4 points, SBR −0.9 (~2 SE), both baselines better; head-to-head +0.13 ± 0.14 (no difference). No falsification condition of `docs/proposals/CFR-draw-action-sampling.md` section 5 triggered; the cloud vs call_station concern did not replicate (+0.48 vs +0.19).
- **Postdraw did not improve:** near-uniform when played 21.9% (e70s 8k) → 22.9%; postdraw coverage 95.95% (e70 32k 99.64%). Likely cause: training time is dominated by postdraw visits, so a 3.5× per-iteration speed-up means ~3.5× fewer postdraw visits per iteration; postdraw updates per hour stay about the same, while predraw and draw (a fixed number of updates per iteration) get the full 3.5×. Not verified by node counts.
- vs e70 32k (same iterations, 3.4× the time): −1.08 ± 0.14 head-to-head and worse on every metric.


## Why postdraw does not improve under draw-action sampling (day78, cloud)

`scripts/diagnose_postdraw_updates.py`: one run per k, `max_draw=5`, bucket, `fast` sizing, simple + uniform, seed 42, 1,500 s training each (run concurrently), then 5,000 self-play deals (seed 2027) with the average strategy; each played decision is looked up in the training node to read its update counters. Output in `experiments/draw_sampling/postdraw_diag/`.

| fast sizing, 25 min each | k = 0 | k = 4 |
|---|---|---|
| iterations | 3,500 | 18,900 (5.4×) |
| traverser postdraw visits / iteration | 142 | 20 (7.1× fewer) |
| regret updates / hour: predraw / draw / postdraw | 35.7k / 48.9k / **1,172k** | 200k / 296k / **903k** |
| average-strategy updates / hour, postdraw | 1,869k | 1,443k |
| played postdraw states: median regret / average updates | 5 / 10 | 4 / 7 |
| played postdraw states: never regret-updated | 8.8% | 10.3% |
| played near-uniform (exact): predraw / draw / postdraw | 14.2 / 38.6 / 28.4% | 4.0 / 12.8 / 20.6% |
| k = 4 postdraw traverser visits below a draw action kept with q < 1 | – | 89% |

- **Confirmed:** draw-action sampling does not raise the postdraw update rate; it lowers it by ~23% (regret and average-strategy updates per hour alike). Predraw gets 5.6× and draw 6.1× more regret updates per hour.
- **Confirmed mechanism:** almost all postdraw work in an iteration comes from the traverser's draw fan-out: every expanded discard runs a whole postdraw subtree (k=0: 142 traverser postdraw visits per iteration). Sampling keeps ~4 of the 32 discards, so postdraw work per iteration falls ~7×, while iterations per hour rise only 5.4×. The time saved is exactly the postdraw work removed, so postdraw cannot gain.
- Played postdraw states get slightly fewer updates per hour (median regret 5 → 4, average 7 vs 10). Exact near-uniform when played fell 28 → 21% here, within the noise of 2.5k played decisions; A2 at 8k / 32k fast showed no change (12.1 → 12.7%).
- Hypothesis (not tested): 89% of k=4 postdraw traverser updates carry an importance weight > 1, which adds variance, so effective postdraw learning per hour is likely lower than the 23% drop in counts.
- Consequence: postdraw now improves only with wall-clock time, at about the old rate. Prediction for the laptop 64k run (~42,000 s, ~e70 16k time): postdraw near-uniform when played near e70 16k (18%), not lower.


## Postdraw-action sampling (day78, cloud)

`--postdraw-action-sampling k` (`docs/proposals/CFR-postdraw-action-sampling.md`): the draw-sampling estimator applied at the traverser's postdraw betting nodes. Three concurrent runs via `scripts/diagnose_postdraw_updates.py`, `max_draw=5`, bucket, `fast` sizing, simple + uniform, draw sampling k=4, seed 42, 3,600 s each; A2 `standard` (seed 2027), k=1 and k=2 head-to-head vs k=0. Output in `experiments/postdraw_sampling/`.

| postdraw k | 0 (baseline) | 2 | 1 |
|---|---|---|---|
| iterations / info sets | 42,200 / 397,979 | 56,300 / 371,265 | 59,300 / 355,314 |
| regret updates / hour: predraw / draw / postdraw | 188k / 286k / 907k | 250k / 371k / 909k | 264k / 397k / 939k |
| average updates / hour, postdraw | 1,425k | 1,134k | 1,019k |
| played postdraw median regret / average updates | 9 / 17 | 11 / 14 | 12 / 12 |
| coverage | 98.52% | 98.81% | 98.75% |
| near-uniform when played (pre / draw / post) | 2.40 / 7.51 / 9.27% | 1.97 / 5.75 / 8.59% | 1.85 / 5.73 / 11.77% |
| SBR mean | 3.24 | 2.74 | 3.18 |
| vs uniform / vs call_station | +1.94 / +0.59 | +2.18 / +0.69 | +1.93 / +0.82 |
| head-to-head vs k=0 | | +0.32 ± 0.14 | −0.08 ± 0.14 |

- **Confirmed (falsification condition 1):** postdraw regret updates per hour do not rise (+0.2% / +3.5%). Iterations are only 1.33-1.41× faster and the saving is shared by all phases. The proposal's mechanism is wrong.
- Confirmed: opponent average accumulation at postdraw falls 20-29% (opponent nodes are reached only below kept traverser actions).
- k=1 makes postdraw near-uniform worse (Q3 FAIL). k=2: postdraw near-uniform −0.7 points and head-to-head +0.32 ± 0.14 (2.2 SE), single run, best of two settings; hypothesis: from the extra predraw/draw updates, not postdraw.
- Hypothesis (not measured): the speed-up is small because postdraw subtrees are shallow and k·σ ≥ 1 for most actions while σ is still spread.
- **Not adopted.** Code stays (default 0, fingerprints unchanged), not wired into the production entry points.


## C1 draw-action sampling solution, 64k (day78, laptop)

`hu_d5_full_bucket_s20_e70s_ds4` resumed from 32k to 64k: 27,661 s for this leg (0.86 s/iteration vs 0.73 in the first half), 51,180 s cumulative; 1,602,603 info sets; training RSS ~2.7 GB, peak 5.06 GB during the final save. A2 `standard`, seed 2027; head-to-head via `--sections previous` (`experiments/eval/ds4_64k_vs_e70_16k`, `ds4_64k_vs_ds4_32k`).

| | ds4 32k | ds4 64k | e70 16k | e70 32k |
|---|---|---|---|---|
| cumulative time | 23,374 s | 51,180 s | 44,779 s | 80,143 s |
| coverage (postdraw) | 97.03% (95.95%) | 98.53% (98.32%) | 95.65% (98.75%) | 97.71% (99.64%) |
| near-uniform when played (pre / draw / post) | 5.2 / 13.5 / 22.9% | 3.1 / 7.9 / 11.8% | 13.7 / 31.3 / 18.2% | 8.1 / 21.2 / 10.4% |
| SBR mean (seat 0 / 1) | 2.58 (2.99 / 2.17) | 3.54 (2.68 / 4.41) | 3.01 | 1.77 |
| vs uniform / vs call_station | +2.11 / +0.48 | +2.52 / +0.56 | +1.97 / +0.72 | +2.66 / +1.09 |
| head-to-head, ds4 64k vs | +0.29 ± 0.14 | | +0.10 ± 0.14 | |
| gates | FAIL Q3, Q6 | FAIL Q3 (postdraw 11.8%), Q6 | | |

- **Confirmed:** postdraw improved more than the day78 diagnosis predicted (near-uniform when played 22.9 → 11.8%, predicted ~18%); e70 needed 80,143 s to reach 10.4%. Hypothesis (not measured): sharper predraw/draw strategies concentrate the played postdraw states on frequently-updated public nodes.
- vs e70 16k (~13% less time): head-to-head no difference (+0.10 ± 0.14), every coverage and near-uniform figure better except postdraw coverage (98.32 vs 98.75%).
- vs ds4 32k: head-to-head +0.29 ± 0.14 (2.0 SE), vs uniform +0.41 (~2.3 SE).
- **Confirmed:** SBR rose 2.58 → 3.54, almost all in seat 1 (2.17 → 4.41), ~2 SE on the mean, against the head-to-head direction. Unresolved: noise (32k seat-1 runs were 1.38 / 2.96) or a real seat-1 leak that grouped SBR finds more easily in a sharper strategy. A re-run of SBR with another seed on the same checkpoint would tell.
- Stopping rule: continue (gates FAIL, too few evaluated milestones).


## SBR re-run with seed 2028: ds4 64k vs 32k (day79, laptop)

`python -m scripts.evaluate_checkpoint <ckpt> --seed 2028 --sections sbr --out-dir experiments/eval/sbr_reseed`, standard preset otherwise (grouped SBR, 2 repeats per seat). 64k 13,323 s / 2.71 GB, 32k 13,153 s / 2.03 GB.

| checkpoint | seed | seat 0 runs | seat 1 runs | mean over seats |
|---|---|---|---|---|
| ds4 32k | 2027 | 2.60, 3.38 | 1.38, 2.96 | 2.58 |
| ds4 32k | 2028 | 2.36, 2.52 | 4.10, 4.68 | 3.41 |
| ds4 64k | 2027 | 2.52, 2.84 | 4.11, 4.70 | 3.54 |
| ds4 64k | 2028 | 1.61, 2.55 | 3.15, 2.96 | 2.57 |
| pooled 32k / 64k | | 2.71 / 2.38 | 3.28 / 3.73 | 3.00 / 3.05 |

- **Confirmed:** the day78 SBR rise (2.58 → 3.54, seat 1) was noise; with seed 2028 it reverses, and pooled over both seeds 64k and 32k are equal (3.05 vs 3.00; seat 1 +0.45, ~1 SE).
- **Confirmed:** the same checkpoint moves ~1 chip/deal in mean SBR between seeds, while the report's "± se over repeats" (2 repeats per seat) is 0.19-0.23. That SE understates the uncertainty; compare checkpoints with the per-run validation SE (~0.65, ~0.33 for a 4-run mean). Differences under ~1 chip/deal are not detectable with one standard run.


## Postdraw bucket analysis (B3, day79, cloud)

`scripts/diagnose_postdraw_buckets.py` on `experiments/postdraw_sampling/ds4_pd0.chk.gz` (fast sizing, draw sampling k=4, 42,200 iterations): two disjoint self-play sets of 100,000 deals (seed 2027), 121,322 played postdraw decisions, 5,982 distinct hands. e = probability that the hand beats the opponent hands seen on the same postdraw line (position + postdraw betting sequence, sizes dropped). Output in `experiments/postdraw_buckets/`. Details: `docs/B3_POSTDRAW_BUCKETS.md`.

- **Confirmed:** the 128 buckets each hold ~1% of played postdraw decisions; within-bucket RMS of e is 0.0024, the same as an equal-mass split on the played hands (0.0023). The universe-based allocation is not mismatched to play.
- **Confirmed:** under this strategy bucket 0 (7-5 to 9-6, 0.99% of decisions) costs little: opponent ranges are weak on every line (median A-J-T-8-5 even on raise / re-raise), so e(7-5) − e(9-6) ≤ 0.018.
- What-if: against the best 1 / 2 / 5% of opponent hands, e(7-5) vs e(9-6) is 0.97 vs 0.00 / 0.99 vs 0.44 / 0.99 vs 0.78. Bucket 0 matters only if equilibrium raise ranges are that tight.
- **Confirmed, larger issue:** postdraw betting barely tracks hand strength. P(bet) when BB acts first: 0.76 with bucket 0, 0.70 with a pair or worse; folds do track strength (pair 0.51-0.60, bucket 0 0.08-0.12, still 12% folding to a re-raise). Strategies are not uniform (median L1 from uniform 0.75), so A2's near-uniform metric (Q3) cannot see this.
- Likely cause (not verified): too few updates per postdraw info set (~9 regret updates median at this setting). A bug is not excluded. Next: the same diagnostic on ds4 64k and e70 32k (full sizing, laptop).
- Recommendation: do not change the buckets now; finer buckets would split the already scarce postdraw updates.


## Postdraw betting vs hand strength: full checkpoints and cause (B3, day79)

`scripts/diagnose_postdraw_buckets.py` on e70 32k and ds4 64k (laptop, 2 × 100,000 deals each): bucket shares (~1%), within-bucket RMS (0.0025 / 0.0024) and bucket 0 gaps (≤ 0.016) reproduce the fast result. Betting still ignores strength: BB lead probability 0.87 (bucket 0) vs 0.76 (pair+) at e70 32k, 0.90 vs 0.81 at ds4 64k (uniform over 9 actions gives 0.89). BTN folds to a bet 6-9% with bucket 0.

Cause (cloud, fast sizing):
- `scripts/diagnose_postdraw_action_values.py` (exact action values under the stored profile, both hands known, 6,000 deals): for BB acting first, betting beats checking for every hand group by 1.5-2.3 chips, so betting every hand is a sensible response to the current opponent. The opponent's folds are the error: facing a bet, bucket 0 folds 10% where calling is worth ~26 chips more, K/A-high folds 21% where calling is worth ~10 more.
- `scripts/check_postdraw_fold_regrets.py` (fresh fast run, draw sampling 4, 3,000 iterations): at postdraw nodes where folding is legal, fold regret is strongly negative for strong hands (b0-4 −141) and the current strategy almost never folds (0.011), but the average strategy folds 0.39; almost all such nodes have 1-5 regret updates.
- **Confirmed:** regrets are signed and attributed correctly; this is not a regret/utility bug. **Likely cause:** postdraw information sets are too fragmented, so each gets too few updates and the average strategy stays near its early, uniform-ish iterations. The A2 near-uniform metric cannot see this.
- Next: decompose the postdraw public nodes (what multiplies them) before proposing an abstraction change. Details: `docs/B3_POSTDRAW_BUCKETS.md` sections 3-5.


## Head-to-head: e70s 8k (simple) vs e70 8k (reach) (day79, laptop)

`python -m scripts.evaluate_checkpoint solutions/hu_d5_full_bucket_s20_e70s/strategy_008000.chk.gz --previous solutions/hu_d5_full_bucket_s20_e70/strategy_008000.chk.gz --sections previous` (5,000 deal pairs, seed 2027; `experiments/eval/e70s_vs_e70/`): **+0.55 ± 0.14 chips/deal for e70s** (~4 SE); visit-weighted L1 0.21 (postdraw 0.27). Peak RSS 3.2 GB.

- **Confirmed:** at `full` sizing and equal iterations, simple averaging beats reach averaging head-to-head. The day75 cloud (fast) run showed no head-to-head difference; this is the first significant direct evidence and supports the adoption.


## Postdraw public-node decomposition, fast checkpoint (B3, day79, cloud)

`scripts/decompose_postdraw_public_nodes.py experiments/postdraw_sampling/ds4_pd0.chk.gz --deals 50000` (`experiments/postdraw_buckets/public_nodes_ds4_pd0_fast.*`): 3,168 postdraw public nodes, 283,728 info sets (89.6 hand buckets per node); 11 predraw sequences, 36 draw-count pairs, 44 postdraw sequences. Dropping the predraw sequence merges 1.63×, grouping draw counts 0/1/2/3+ 2.25×, draw counts + postdraw action types + 5 pot bands 3.38×. Played decisions per info set: median 1-2 in 50,000 deals under every public-key coarsening.

- **Confirmed (fast sizing):** the hand-bucket dimension (~90 per node) times the 36 draw-count pairs dominates; predraw history is not the main multiplier. Full sizing (18,716 public nodes, 8 sizes) still to be measured on the laptop.


## Postdraw public-node decomposition, full sizing ds4 64k (B3, day79, laptop)

`experiments/postdraw_buckets/public_nodes_ds4_64k.json`: 18,716 postdraw public nodes (5.9× fast), 1,244,848 info sets (66.5 per node); 47 predraw sequences, 36 draw-count pairs, 235 postdraw sequences with sizes. Merge factors: no sizes 1.06×, drop predraw sequence 1.83×, last predraw raiser only 1.09×, draw groups 2.25×, draw counts + postdraw action types + 5 pot bands 14.45×.

- **Confirmed:** at `full` sizing, bet sizes (postdraw sequences and the pot values predraw sizes create) are the largest multiplier; every other single coarsening gives ~2×. Fast sizing alone is 5.9× fewer public nodes, yet fast 42k still bets regardless of strength, so fewer sizes alone is not enough at that budget.


## Postdraw current-strategy export, fast 40k (B3, day80, cloud)

`python -m scripts.export_postdraw_current_strategy --iterations 40000 --out experiments/postdraw_current` (fast, `max_draw=5`, bucket, stack 20, seed 42, simple + uniform, draw sampling 4; 4,931 s, 391,959 nodes). One trainer, two checkpoints: `average` and `postdraw_current` (all 280,004 postdraw nodes use the current regret-matching strategy; predraw / draw identical). A2 `standard`, seed 2027:

- Head-to-head current vs average: **+0.389 ± 0.144** (2.7 SE). SBR mean 2.95 ± 0.16 vs 2.88 ± 0.29. vs uniform +2.13 vs +1.95; vs call_station +0.85 vs +0.55 (± 0.12-0.15). Postdraw near-uniform when played 4.75% vs 10.45%; stored postdraw deterministic 51.5% vs 11.8%. Gates: FAIL Q6 only vs FAIL Q3, Q6. Peak RSS 1.3 / 0.8 GB.
- Strong hands facing a bet fold much less (b0-b20: 0.07-0.20 → 0.01-0.07); pairs unchanged (~0.5-0.65). BB first-to-act still bets ~0.7 regardless of strength.
- **Evidence:** none of the four falsification rules triggered. Single run, single seed, fast sizing; the Q3 change is partly mechanical. Next (user decision): repeat at `full` sizing on the laptop before wiring it into the production export.

## Postdraw current-strategy export wired into the pipeline (B3, day80, cloud)

`solver/strategy_export.py`, `scripts/save_training_checkpoint.py --strategy-export`, `scripts/export_checkpoint.py` (from a training state). Default path fixed-seed before/after (`--max-draw 5 --abstraction bucket --bet-sizing fast --average-mode simple --draw-action-sampling 4 --iterations 300 --seed 42`): 17,723 information sets, all strategies identical. `tests/test_strategy_export.py` (7) and the full suite (978) pass. The `full` repeat exports postdraw_current from the ds4 64k training state (no retraining) and compares it with `strategy_064000.chk.gz` (`docs/PENDING_RUNS.md`).


## Postdraw current-strategy export, full sizing ds4 64k (B3, day80, laptop)

`scripts/export_checkpoint.py` on `solutions/hu_d5_full_bucket_s20_e70s_ds4/training.state.gz` (64,000 iterations; `--verify-average strategy_064000.chk.gz` passed; 1,244,848 postdraw nodes replaced; 276.5 s), then A2 `standard` with `--previous strategy_064000.chk.gz`, SBR seed 2028, and `diagnose_postdraw_buckets`. Numbers in `experiments/postdraw_current_full/README.md`.

- Head-to-head current vs average: **+0.177 ± 0.145** (1.2 SE). SBR pooled over seeds 2027/2028: 2.44 vs 3.05. vs uniform +2.48 vs +2.52; vs call_station +0.76 vs +0.56. Postdraw near-uniform when played 6.49% vs 11.81%; stored deterministic 45.1% vs 8.6%. Gates FAIL Q6 only (average: Q3, Q6). Eval peak RSS 4.75 GB.
- Strong hands' fold to a bet: b0-b20 0.09-0.21 → 0.00-0.07; pairs unchanged.
- **Confirmed:** the mechanism holds at `full` and nothing measured got worse. **Falsification rule triggered:** h2h < +2 SE, so not adopted as the default export (pre-registered rule; no post-hoc larger sample). `--strategy-export` stays (default `average`). Next: postdraw abstraction (bet sizes are the largest multiplier).


## Postdraw abstract-key ablation (B3, day80, cloud)

Proposal `docs/proposals/ABSTRACTION-postdraw-key.md`. `scripts/ablate_postdraw_key.py` counts distinct candidate keys over the stored postdraw information sets (static, no solver change). `full` checkpoint trained for this (`save_training_checkpoint --max-draw 5 --abstraction bucket --bet-sizing full --average-mode simple --draw-action-sampling 4 --iterations 4000 --seed 42`: 392,120 nodes; 16,719 postdraw public nodes, 302,029 info sets; `experiments/postdraw_key/`).

- All candidates keep position, stack-to-pot band (5) and both draw counts. Public-node / info-set merge: types only 21.4× / 5.8×; size classes (small / medium / large / all-in) 7.1× / 3.1×; size classes + legal action set 4.4× / 2.0×; exact pot-fraction slots + legal set + last predraw aggressor 1.86× / 1.34×. Fast 40k: 4.4× / 2.4× / 2.05× for the first three.
- **Confirmed:** the multiplier is the size of each earlier postdraw bet and the per-node legal size set; any key that must carry the legal set merges at most ~4-7×. A fixed action menu with clamping (too large → all-in, too small → minimum raise) removes the legal set from the key. Info-set merge is below public-node merge because 4k nodes hold ~18 hand buckets each (ds4 64k: 66.5); ds4 64k ablation queued for the laptop.


## Relative postdraw key + fixed menu, phase 1 (B3, day80, cloud)

`docs/proposals/ABSTRACTION-postdraw-key.md` sections 9-10. `--postdraw-key relative` (trainer, checkpoint v4, A2 evaluation; default `exact`). Default path fixed-seed before/after (`full`, 200 iterations, seed 42): 29,334 information sets, strategies and trainer fingerprint identical, format 3. Full suite passes.

Mechanism run, two trainers differing only in the key (`max_draw=5`, bucket, `full`, simple, draw sampling 4, seed 42, 3,000 iterations; `experiments/postdraw_key/mechanism/`):

- Exact: ~490 s, 315,503 nodes, 241,132 postdraw info sets. Relative: 863 s (~1.8×), 176,981 nodes, 104,457 postdraw info sets (2.31× merge). Peak RSS 0.85 / 0.74 GB.
- Postdraw regret updates per info set: mean 0.50 → 1.74, median 0 → 1, visit-weighted median 0 → 4, share below 3: 98.8% → 82.1% (`scripts/count_node_updates.py`).
- A2 (`--sections static,coverage,baselines,previous`, seed 2027): postdraw coverage 53.1% → 91.5%, near-uniform when played 82.0% → 23.2% (predraw / draw unchanged); vs uniform +0.98 → +2.10, vs call_station −0.11 → +0.03 (± 0.12-0.15); head-to-head relative vs exact **+1.11 ± 0.13**. Strong hands' fold to a bet (BTN facing a raise, b0-b60) 0.26-0.37 → 0.03-0.10; pairs 0.38.
- **Confirmed:** the mechanism rule (≥ 3× regret updates) passes. **Evidence:** head-to-head and strength sensitivity favour relative at 3k. **Caveat:** at 3k the exact key misses 47% of postdraw decisions (uniform fallback), so part of the h2h gain is coverage and may shrink with training; relative costs ~1.8× per iteration; SBR not measured. Laptop 16k vs ds4 16k (and vs ds4 32k at equal time) queued in `docs/PENDING_RUNS.md`.
- Equal-time check: exact 5,300 iterations (relative 3k's 863 s ≈ exact 5,090 iterations under the same concurrent load; solo 810 s; 476,134 nodes). Postdraw coverage 68.6%, near-uniform when played 18.1 / 40.7 / 70.1% (relative 23.5 / 50.3 / 23.2%); vs uniform +1.22, vs call_station +0.14. Head-to-head relative 3k vs exact 5,300: **+0.90 ± 0.14**. **Evidence:** the extra time is not the main source of the gain; exact's 31% missing postdraw nodes still confound it (laptop 16k separates them).


## Relative postdraw key, laptop 16k (B3, day81)

Training `--postdraw-key relative`, otherwise ds4 settings (seed 42, sequential), 16,000 iterations: 18,521 s (ds4 16k 10,294 s; 1.80×), 437,435 nodes (ds4 16k 908,799), peak RSS 1.95 GB.

Baseline ds4 16k (no report before): SBR seed 2027 +3.84 ± 0.44 (seats +3.54 / +4.14), seed 2028 +3.05 ± 0.93 (seats +2.44 / +3.66), pooled 3.45; vs uniform +1.79 ± 0.13, vs call_station +0.24 ± 0.14; SBR ~19,000-19,700 s per seed, peak RSS 1.5 GB. Bucket diagnostic (b0 / pair+): BTN facing a raise folds 0.21 / 0.47; BB first-to-act raises 0.88 / 0.81.

Ablation on ds4 64k (18,716 postdraw public nodes, 1,244,848 info sets): types 23.63× / 13.93×; size classes 7.54× / **5.32×** (full 4k: 3.08×); classes + legal set 4.68× / 3.34×; slots + legal + aggressor 1.89× / 1.68×. **Confirmed:** the info-set merge approaches the public-node merge as training fills each node.

Relative 16k evaluation (A2 `standard`, seed 2027; SBR also seed 2028; 4,271 postdraw public nodes, 240,416 postdraw info sets):

- Postdraw regret updates mean 4.48, visit-weighted median 18 (draw 1.31 / 2, predraw 2.32 / 5).
- Coverage 95.63% (predraw 96.68, draw 91.73, postdraw 98.73%); near-uniform when played 8.5 / 21.7 / 7.0%; deals with any miss 14.5%; action-space mismatches 0; gates FAIL Q1 (draw), Q2, Q3 (draw), Q6. Peak RSS 2.36 GB.
- SBR seed 2027 +4.70 ± 0.29 (seats 4.41 / 5.00), seed 2028 +4.55 ± 0.56 (4.21 / 4.89); pooled **4.63** vs ds4 16k 3.45 (**+1.18**; +0.86 / +1.50 per seed). SBR ~22,000-24,000 s per seed.
- vs uniform +3.00 ± 0.13 (ds4 16k +1.79); vs call_station +0.35 ± 0.15 (+0.24).
- Head-to-head vs ds4 16k **+1.35 ± 0.15**; vs ds4 32k (23,374 s of training vs 18,521 s) +1.18 ± 0.15.
- Bucket diagnostic (b0 / pair+): BTN facing a raise folds 0.01 / 0.32 (ds4 16k 0.21 / 0.47); BB first-to-act raises 0.89 / 0.82 (0.88 / 0.81; uniform over the 9-action menu is 0.89).
- **Verdict (pre-registered rules, proposal section 7):** mechanism, head-to-head and baselines pass; strength sensitivity half passes (folds yes, BB lead no); **SBR fails (+1.18 > ~1)**, so the relative key is **not adopted as the default**; the option stays. **Evidence:** much stronger against a fixed solver-like opponent, more exploitable by a best response that sees exact sizes and stacks (the risk listed in proposal section 4). **Hypothesis:** the leak is the coarse size classes / SPR bands; SBR has no per-phase breakdown, so unconfirmed.

**Correction (day81): the relative 16k SBR numbers above are invalid.** Confirmed bug in the phase-1 SBR wiring: when the responder seat plays the profile (the held-out baseline, and fallback decisions in the response rollout) it looks the relative checkpoint up with the exact key, misses every postdraw state and plays uniform. The baseline is pushed down and the gain (response − baseline) inflated. Evidence: on the 3k relative checkpoint, same deals, the baseline summed over both responder seats is −2.83 (must be 0; the exact checkpoint gives 0.000); over the 8 relative 16k runs the baseline averages −1.63 (ds4 16k +0.13) while the response value is lower (2.99 vs 3.57). The SBR verdict waits for the fix and a re-run; exact checkpoints are unaffected.

**Fix (day81, bug 5):** the SBR responder now plays the profile (baseline, unlearned fallback, value of unlearned nodes during learning) in the profile's own key and menu actions (`SampledBestResponse._profile_step`); its learned response still uses exact keys and actions. Menu actions often have no exact counterpart (random play: 2,730 of the menu actions at 1,920 postdraw nodes), so they cannot be mapped. Exact checkpoints: a fixed-seed small SBR is identical before / after. Relative 3k: baseline summed over seats on the same deals −2.83 → 0.000. Two regression tests (fail before the fix); full suite 995 passed. Small cloud SBR (300 response deals, 1,500 validation, 2 sweeps, 1 run per seat, noise ~±0.5): relative 3k mean gain 1.58, exact 3k 2.70, exact 5,300 (equal time) 1.73. Laptop re-run of relative 16k SBR queued.

**Relative 16k SBR after the fix (day82, laptop, commit 4f89f75):** seed 2027 +2.99 ± 0.22 (seats 2.53 / 3.45), seed 2028 +3.28 ± 0.34 (2.91 / 3.65); pooled **3.14** vs ds4 16k 3.45 (−0.31, within noise): the SBR rule passes. The `sbr_fixed_*` files committed in 83480c8 come from an earlier run that started on the pre-fix code (the pull landed mid-run; `git_commit` is read when the report is written), so they match the buggy numbers exactly and are to be replaced. Pre-registered rules: mechanism, head-to-head, SBR and baselines pass; strength sensitivity half passes (strong-hand folds 0.21 → 0.01; BB first-to-act lead does not separate b0 from pairs, 0.89 / 0.82 vs ds4 16k 0.88 / 0.81). Adoption is the user's call on that half rule.

**Decision (day82, user): relative postdraw key adopted** despite the half-failed strength rule (BB first-to-act lead). As with earlier adoptions, the trainer default stays `exact` (fingerprints unchanged); production C1 solutions are to use `--postdraw-key relative`. Follow-ups: solution-library support for `postdraw_key`, query API / range tools (phase 2), recording the git commit at the start of an evaluation.

## C1 `hu_d5_full_bucket_s20_e70s_ds4_rel` 16k / 32k (day82-83, laptop)

Settings: `hu_d5_full_bucket_s20_e70s_ds4` + `--postdraw-key relative` (one variable; seed 42, sequential, `full`, bucket, simple averaging, draw sampling k=4). The 16k milestone reuses the B3 relative 16k state (`experiments/postdraw_key/rel.state.gz`, same settings; resume checks the settings); its library evaluation is bit-identical to the B3 report (SBR +2.9897). 16k → 32k: 21,749 s (partly concurrent with the 16k evaluation), cumulative 40,270 s (ds4 32k: 23,374 s, 1.72×); 574,701 nodes (ds4 32k: 1,242,223); peak RSS 2.74 GB (at the final save).

| 32k | relative | ds4 32k |
|---|---|---|
| coverage overall / draw | 97.67% / 95.50% | 97.03% / 95.55% |
| near-uniform when played (pre / draw / post) | 5.1 / 13.9 / **2.9%** | 5.2 / 13.5 / 22.9% |
| deals with any miss | 8.31% | |
| SBR seed 2027 / 2028 / pooled | 2.23 / 2.89 / **2.56** | 2.58 / 3.41 / 3.00 |
| vs uniform | +3.14 ± 0.13 | +2.11 ± 0.13 |
| vs call_station | +0.58 ± 0.15 | +0.48 ± 0.14 |
| gates | FAIL Q3 (draw), Q6 | FAIL Q3 (draw, postdraw), Q6 |

- **Head-to-head relative 32k vs ds4 32k: +1.34 ± 0.15** (same iterations; 16k vs 16k was +1.35).
- Relative 16k → 32k: SBR pooled 3.14 → 2.56, near-uniform postdraw 7.0 → 2.9%, draw 21.7 → 13.9%, coverage 95.63 → 97.67%. Stopping rule: continue.
- Strength (`diagnose_postdraw_buckets`): BTN facing a bet folds 0.01 with bucket 0 vs 0.31 with a pair; BB first-to-act lead still does not separate (0.91 b0 vs 0.80 pair; uniform over the 9-action menu 0.89; ds4 64k 0.90 / 0.81).
- **Evidence:** postdraw is no longer the lagging phase; draw is (only remaining Q3 failure, 13.9%, about the same as ds4 32k: the relative key does not touch draw nodes).
- Not measured: `count_node_updates` at 32k (results not yet committed); h2h vs ds4 64k (51,180 s, more training time than relative 32k).

## Draw-phase diagnosis tool (day83, cloud)

The draw phase is the only Q3 failure left on the relative-key solution (13.9% near-uniform when played at 32k). "Near-uniform" is exact (tolerance 1e-6): the stored average never moved. Under simple averaging the average accumulates the current strategy only at opponent visits, and regrets move only at traverser visits.

- **Confirmed (exact count):** the draw bucket abstraction has 2,193 buckets over all 2,598,960 hands (effective count exp(entropy) = 486). At 32k deals per seat, 19% of hand mass is in buckets expected fewer than 20 times over the whole run (6% fewer than 5); each draw info set is one bucket at one of ~504 public draw nodes.
- New `scripts/diagnose_draw_phase.py` (test `tests/test_diagnose_draw_phase.py`): self-play with the checkpoint, near-uniform share of played draw decisions by draw order, bucket rarity, public-node frequency and (with `--state`) the training node's regret updates and opponent visits; splits near-uniform decisions into (a) no regret update, (b) updated but current strategy still uniform, (c) updated, current moved, average still uniform.
- Smoke run (cloud, `full`, relative, ds4, 1,000 iterations, 5,000 deals; far too short to judge 32k): near-uniform 70.3%; (a) 68%, (b) 0.4%, (c) 31.5%; decisions with 0 opponent visits are uniform by construction (13% of decisions).
- Reading rules for the laptop 32k run (written before it):
  - mostly (a), concentrated in rare buckets or rare public nodes → fragmentation; candidates: coarser draw key, more deals per iteration;
  - a large (c) share → averaging lag; candidate: current-strategy export for draw nodes with few opponent visits (the `postdraw_current` mechanism);
  - more than a few % (b) → check the draw-sampling estimator for a bug before anything else.

### Laptop result: relative-key solution 32k (day83)

`diagnose_draw_phase` on `hu_d5_full_bucket_s20_e70s_ds4_rel` 32k checkpoint + state, 20,000 deals: 27,844 played multi-action draw decisions, 1,330 missing, near-uniform 13.56% (A2 coverage: 13.85%).

| near-uniform decisions (3,775) | share |
|---|---|
| (a) no regret update | 50.7% |
| (b) updated, current strategy still uniform | 1.1% |
| (c) updated, current moved, average still uniform | 48.2% |

- By regret updates: nodes with 0-1 updates are 16.1% of draw decisions but 75.7% of the near-uniform ones; with ≥ 5 updates the near-uniform rate is ≤ 3.3%.
- By opponent visits: 0 visits (stored average uniform by construction) 2.2% of decisions, 16.5% of near-uniform; ≥ 20 visits 58.7% of decisions, 0.7% near-uniform.
- By bucket rarity (bucket share × 32,000): buckets expected < 20 times are 13.1% of decisions and 47.4% of near-uniform (77% / 43% rates); ≥ 100 times: 52% of decisions, 3.6% rate.
- By draw order: first drawer 9.9%; second drawer 44-45% when the opponent drew 0 or 5 (3.1% of decisions), 13-21% otherwise.
- Which buckets are rare (cloud, exact counts; rare = expected < 20 times at 32k): no-pair hands are 47% of hands in only 140 buckets, almost none rare; the rare mass is one pair (46% of rare mass; 380 buckets from rank classes × positions), no-pair 4-flush (15%; 700 buckets for 3% of hands), two pair (14%), trips (11%), one pair 4-flush (7%; 380 buckets). The 4-flush variants alone are 1,125 of the 2,193 buckets for 4.3% of hands.

Reading (rules written before the run):
- **Evidence:** both mechanisms are about half each. (a) fragmentation: concentrated in rare buckets (pairs, 4-flush variants) and rare second-drawer lines. (c) averaging lag: the regrets moved but every opponent visit came before that, so the average never left uniform.
- (b) is 1.1% (41 decisions): below the "more than a few %" bug threshold. Not investigated further. A legitimate cause is possible (all sampled discards had equal estimated value).
- **Hypothesis:** a draw current-strategy export (the `postdraw_current` mechanism applied to draw nodes whose average is still uniform) would remove most of (c), about 6.5 points, taking Q3 draw to about 7%. By construction it lowers the near-uniform metric, so only head-to-head and SBR can show whether play improves. A coarser draw bucket (merging the 4-flush and pair-position variants) targets (a), but it changes the draw key and needs retraining.

## Draw current-strategy export, relative-key solution 32k (day83, laptop)

`--strategy-export draw_current` from the 32k training state vs the same state's average checkpoint (`docs/proposals/CFR-draw-current-strategy.md` section 7). Draw near-uniform when played 13.85% → 7.36% (mechanism passes; predicted −6.5 points), Q3 passes (by construction), coverage 97.80%; SBR seeds 2027 / 2028 2.89 / 3.21, pooled 3.05 vs 2.56 (within noise); vs uniform +3.16, vs call_station +0.61 (unchanged); **head-to-head +0.19 ± 0.15 (1.3 SE) < +2 SE: not adopted** (pre-registered rule; option kept). Averaging lag in draw has no measurable effect on play; the remaining draw problem is never-updated rare info sets (fragmentation).

## Draw bucket coarsening: static measurements (day83, cloud)

Proposal `docs/proposals/ABSTRACTION-draw-bucket.md` (approved day83; implemented, see below). Candidate K3 for the draw phase only: drop the 4-flush positions (`flush_risk_positions`) and, for paired hands, merge rank classes T-J and Q-K-A; card ordering and discard actions unchanged. Exact over all 2,598,960 hands: buckets 2,193 → 744, effective (exp entropy) 486 → 275, hand mass in buckets expected < 20 times at 32k 19.1% → 7.8% (< 5 times: 6.0% → 1.4%). Information-loss proxy (6,000 sampled hands, P(9-low or better) after each of 32 discards, one shared discard per bucket): mean loss 0.0000 → 0.0001, hands off their own best discard 1.8% → 2.5%. The proxy ignores pat-vs-draw value and opponent ranges.

Reproducible with `python -m scripts.ablate_draw_bucket [--loss-hands 6000]` (day83; the K3 row uses the trainer's `coarse_draw_bucket` and reproduces the numbers above).

## Coarse draw bucket: implementation and cloud mechanism check (day83)

Implemented `--draw-bucket coarse` (default `standard`): `InformationState.from_game` coarsens the draw-phase bucket; trainer (needs bucket + full draw actions), checkpoint v5 (coarse only; standard stays v3 / v4), resume config, A2 evaluation, SBR (profile seat uses the checkpoint's draw bucket, the responder the standard one), head-to-head between draw buckets, power test, `HandStrategyResolver`, solution library (`abstraction.draw_bucket`). Query API / browser not wired (phase 2, with the relative key). Default path fingerprint-identical vs the previous commit (150 iterations, fast, ds4, simple, seed 42; exact: 9,233 info sets, relative: 9,822, strategies equal). Full suite 1,015 passed.

Cloud mechanism run (pre-registered rule, proposal section 6.1): 3,000 iterations, `full`, bucket, relative, ds4, simple, seed 42, the only difference `--draw-bucket`. Coverage on 5,000 deals, seed 2027.

| | standard | coarse |
|---|---|---|
| training time | 1,068 s | 1,089 s |
| nodes | 176,981 | 175,066 |
| draw info sets | 49,195 | 43,445 (**1.13×** fewer) |
| draw regret updates (multi-action nodes): mean / visit-weighted median | 0.67 / 1 | 0.77 / 1 |
| draw coverage | 72.4% | 81.4% |
| draw near-uniform when played | 49.8% | 44.5% |
| predraw / postdraw near-uniform played | 23.1 / 23.0% | 23.9 / 23.2% |

**Rule result: fails** (info sets 1.13× < 1.5×; visit-weighted median unchanged; near-uniform lower: one of three passes). Stopped before the laptop run, as pre-registered.

Why the reduction is small (analysis after the run):
- **Evidence:** draw info sets per public node are limited by visits, not by the number of buckets. 77% of draw info sets sit in public nodes with 100-1,000 visits, where a public node reaches only 0.51 (standard) / 0.44 (coarse) distinct info sets per visit. Coarse merges mostly rare buckets, which such public nodes rarely reach at all. Number of draw public nodes: 503 in both.
- **Evidence:** predicted from the all-hands bucket shares and each public node's visit count (expected distinct keys Σ 1 − (1 − p)^n): 58,248 vs 49,437, ratio **1.18** at 3k (observed 1.13), so the implementation behaves as designed. Scaling the visits to 32k: ratio 1.56.
- **Likely cause:** the 1.5× threshold was set from the static bucket count (2.9×) and does not hold at 3k. The rule was mis-specified for the run length, which is not evidence that the implementation is wrong. This is not a reason to change the rule after the fact; whether to re-test is the user's decision.
