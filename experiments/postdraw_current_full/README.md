# postdraw_current_full (B3, day80, laptop)

ds4 64k training state -> `ds4_064000_postdraw_current.chk.gz` via
`scripts/export_checkpoint.py --strategy-export postdraw_current --verify-average strategy_064000.chk.gz`
(verified; 1,244,848 postdraw nodes replaced, 276.5 s). Compared with
`solutions/hu_d5_full_bucket_s20_e70s_ds4/strategy_064000.chk.gz` (average).

The laptop's console output was pasted into the session; the numbers below are
copied from it. The report files (`eval/*.json|txt`, `sbr_2028/*`,
`buckets_current.json`, `*.export.json`) are on the laptop and not yet committed.

| | average 64k | postdraw_current 64k |
|---|---|---|
| h2h (current vs average, 5,000 pairs, seed 2027) | | +0.1767 +- 0.1453 |
| SBR mean seed 2027 | 3.54 | 2.41 (seat0 2.58/2.34, seat1 1.33/3.40) |
| SBR mean seed 2028 | 2.57 | 2.46 (seat0 2.60/1.43, seat1 2.69/3.13) |
| SBR pooled | 3.05 | 2.44 |
| vs uniform | +2.52 +- 0.12 | +2.48 +- 0.13 |
| vs call_station | +0.56 +- 0.15 | +0.76 +- 0.15 |
| postdraw near-uniform when played | 11.81% | 6.49% |
| postdraw stored deterministic | 8.64% | 45.10% |
| gates | FAIL Q3, Q6 | FAIL Q6 |
| peak RSS (eval) | | 4.75 GB |
| sha256 | 9922262b... | 1a95d9f5... |

Fold to a bet, b0 / b1-4 / b5-20 (average from `experiments/postdraw_buckets/ds4_64k.json`,
current from `diagnose_postdraw_buckets`, both 2 x 100,000 deals seed 2027):

| line | average | current |
|---|---|---|
| BTN, opp raise | 0.09 / 0.09 / 0.11 | 0.02 / 0.02 / 0.04 |
| BB, me check, opp raise | 0.17 / 0.16 / 0.21 | 0.02 / 0.03 / 0.07 |
| BB, me raise, opp raise | 0.11 / 0.13 / 0.15 | 0.00 / 0.03 / 0.05 |
| pair+ (same lines) | 0.48 / 0.54 / 0.57 | 0.48 / 0.56 / 0.61 |
