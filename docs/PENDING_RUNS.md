# 待執行清單(筆電)

雲端 session 寫好程式、但需要在筆電上跑的東西，依順序列在這裡。跑完一項就刪掉那一項，並把結果檔 commit 進去。

最後更新:day80(加入 postdraw 目前策略的 full sizing 重複)。

## 1. 可以跑

**B3:postdraw 目前策略,`full` sizing 重複**(`docs/proposals/CFR-postdraw-current-strategy.md` 第 6 節;雲端 fast 40k 通過，要在 full 確認)。依序跑:

| 指令 | 時間 / 記憶體(估計) | 目的 |
|---|---|---|
| `python -m scripts.export_postdraw_current_strategy --iterations 32000 --bet-sizing full --out experiments/postdraw_current_full` | 約 6.5 h(ds4 32k 是 23,374 s)/ 約 3-4 GB | 同一 trainer 輸出 `average` 與 `postdraw_current` 兩個 checkpoint |
| `python -m scripts.evaluate_checkpoint experiments/postdraw_current_full/postdraw_current.chk.gz --previous experiments/postdraw_current_full/average.chk.gz --out-dir experiments/postdraw_current_full/eval` | 約 3-4 h / 約 8 GB | 對打 + SBR + baselines |
| `python -m scripts.evaluate_checkpoint experiments/postdraw_current_full/average.chk.gz --out-dir experiments/postdraw_current_full/eval` | 約 3 h | 基準的 SBR / baselines |
| `python -m scripts.diagnose_postdraw_buckets experiments/postdraw_current_full/postdraw_current.chk.gz --out experiments/postdraw_current_full/buckets_current.json` | 約 10 min | 強牌棄牌率(和 average 比) |
| `python -m scripts.diagnose_postdraw_buckets experiments/postdraw_current_full/average.chk.gz --out experiments/postdraw_current_full/buckets_average.json` | 約 10 min | 同上 |

## 2. 可以跑(選擇性)

| 指令 | 時間 / 記憶體 | 目的 |
|---|---|---|
| `python -m product.api.app --checkpoint checkpoints/production_v1.chk.gz --solution v1 --iterations 20000`,然後開 http://127.0.0.1:8000/docs | 載入約 30 秒 / 2 GB | 親手試 D1 的 API(Ctrl+C 結束) |

## 3. 需要你決定 / 審核的(不用跑)

- **D3**:`docs/HAND_TAXONOMY.md` 第 6 節(v1 方向)。
- **D1**:`docs/API.md` 第 10 節(第一階段已實作)。
