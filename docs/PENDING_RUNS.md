# 待執行清單(筆電)

雲端 session 寫好程式、但需要在筆電上跑的東西，依順序列在這裡。跑完一項就刪掉那一項，並把結果檔 commit 進去。

最後更新:day80(postdraw 相對 key 合併倍數)。

## 1. 可以跑

**B3:postdraw 相對 key 的合併倍數，用 ds4 64k 確認**(`docs/proposals/ABSTRACTION-postdraw-key.md` 第 8 節;雲端只量了 `full` 4k):

| 指令 | 時間 / 記憶體(估計) | 目的 |
|---|---|---|
| `python -m scripts.ablate_postdraw_key solutions/hu_d5_full_bucket_s20_e70s_ds4/strategy_064000.chk.gz --out experiments/postdraw_key/ablation_ds4_64k.json` | 約 10-20 min / 約 6 GB | 訓練較久的 checkpoint 上，各候選 key 的公開節點 / 資訊集合併倍數 |

(B3 目前策略 `full` 重複已跑完,day80;結果在 `experiments/postdraw_current_full/README.md`。筆電上 `experiments/postdraw_current_full/` 裡的 `.json` / `.txt` / `.export.json` 方便的話也 commit 進去。)

## 2. 可以跑(選擇性)

| 指令 | 時間 / 記憶體 | 目的 |
|---|---|---|
| `python -m product.api.app --checkpoint checkpoints/production_v1.chk.gz --solution v1 --iterations 20000`,然後開 http://127.0.0.1:8000/docs | 載入約 30 秒 / 2 GB | 親手試 D1 的 API(Ctrl+C 結束) |

## 3. 需要你決定 / 審核的(不用跑)

- **D3**:`docs/HAND_TAXONOMY.md` 第 6 節(v1 方向)。
- **D1**:`docs/API.md` 第 10 節(第一階段已實作)。
