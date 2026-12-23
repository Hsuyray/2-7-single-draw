# 待執行清單(筆電)

雲端 session 寫好程式、但需要在筆電上跑的東西，依順序列在這裡。跑完一項就刪掉那一項，並把結果檔 commit 進去。

最後更新:day81(postdraw 相對 key 16k 跑完)。

## 1. 可以跑

(B3 相對 postdraw key 16k 已全部跑完,day81;結果在 `docs/proposals/ABSTRACTION-postdraw-key.md` 第 11 節。筆電上 `experiments/postdraw_key/` 裡的 `.json` / `.txt`(`eval/`、`sbr_2028/`、`eval_vs_32k/`、`eval_ds4_16k/`、`sbr_2028_ds4_16k/`、`buckets_*.json`、`update_counts_rel_16k.json`、`ablation_ds4_64k.json`)請 commit 進去;checkpoint 和 state 不用，但先留著，之後找 SBR 漏洞會用到。)

## 2. 可以跑(選擇性)

| 指令 | 時間 / 記憶體 | 目的 |
|---|---|---|
| `python -m product.api.app --checkpoint checkpoints/production_v1.chk.gz --solution v1 --iterations 20000`,然後開 http://127.0.0.1:8000/docs | 載入約 30 秒 / 2 GB | 親手試 D1 的 API(Ctrl+C 結束) |

## 3. 需要你決定 / 審核的(不用跑)

- **D3**:`docs/HAND_TAXONOMY.md` 第 6 節(v1 方向)。
- **D1**:`docs/API.md` 第 10 節(第一階段已實作)。
