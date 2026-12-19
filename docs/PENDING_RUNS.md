# 待執行清單(筆電)

雲端 session 寫好程式、但需要在筆電上跑的東西，依順序列在這裡。跑完一項就刪掉那一項，並把結果檔 commit 進去。

最後更新:day80(加入 postdraw 目前策略的 full sizing 重複)。

## 1. 可以跑

**B3:postdraw 目前策略,`full` sizing 重複**(`docs/proposals/CFR-postdraw-current-strategy.md` 第 6 節;雲端 fast 40k 通過)。不用重新訓練：從 ds4 64k 的訓練狀態(`solutions/hu_d5_full_bucket_s20_e70s_ds4/training.state.gz`,只保留最新的，應該是 64k)直接輸出目前策略版本，和已經評估過的 `strategy_064000.chk.gz` 比。依序跑:

| # | 指令 | 時間 / 記憶體(估計) | 目的 |
|---|---|---|---|
| 1 | `python -m scripts.export_checkpoint solutions/hu_d5_full_bucket_s20_e70s_ds4/training.state.gz --strategy-export postdraw_current --output experiments/postdraw_current_full/ds4_064000_postdraw_current.chk.gz --verify-average solutions/hu_d5_full_bucket_s20_e70s_ds4/strategy_064000.chk.gz` | 10-20 min / 約 8 GB | 輸出目前策略版本;先確認狀態的平均策略和 64k checkpoint 完全相同(印 `verified`,否則印 `VERIFY FAILED` 並停下) |
| 2 | `python -m scripts.evaluate_checkpoint experiments/postdraw_current_full/ds4_064000_postdraw_current.chk.gz --previous solutions/hu_d5_full_bucket_s20_e70s_ds4/strategy_064000.chk.gz --out-dir experiments/postdraw_current_full/eval` | 約 4-5 h / 約 8 GB | 對打 + SBR(seed 2027)+ baselines;基準 64k 已有 seed 2027 報告 |
| 3 | `python -m scripts.evaluate_checkpoint experiments/postdraw_current_full/ds4_064000_postdraw_current.chk.gz --seed 2028 --sections sbr --out-dir experiments/postdraw_current_full/sbr_2028` | 約 3.7 h / 約 3 GB | SBR seed 2028(基準 64k 已有，見 EXPERIMENT_LOG day79),兩個 seed 合併比較 |
| 4 | `python -m scripts.diagnose_postdraw_buckets experiments/postdraw_current_full/ds4_064000_postdraw_current.chk.gz --out experiments/postdraw_current_full/buckets_current.json` | 約 10-20 min | 強牌面對下注棄牌率;基準是已有的 `experiments/postdraw_buckets/ds4_64k.json` |

跑完把 `experiments/postdraw_current_full/` 裡的 `.json` / `.txt` / `.log` / `.export.json` commit(`.chk.gz` 不用)。

## 2. 可以跑(選擇性)

| 指令 | 時間 / 記憶體 | 目的 |
|---|---|---|
| `python -m product.api.app --checkpoint checkpoints/production_v1.chk.gz --solution v1 --iterations 20000`,然後開 http://127.0.0.1:8000/docs | 載入約 30 秒 / 2 GB | 親手試 D1 的 API(Ctrl+C 結束) |

## 3. 需要你決定 / 審核的(不用跑)

- **D3**:`docs/HAND_TAXONOMY.md` 第 6 節(v1 方向)。
- **D1**:`docs/API.md` 第 10 節(第一階段已實作)。
