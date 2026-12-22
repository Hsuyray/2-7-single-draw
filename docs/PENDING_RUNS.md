# 待執行清單(筆電)

雲端 session 寫好程式、但需要在筆電上跑的東西，依順序列在這裡。跑完一項就刪掉那一項，並把結果檔 commit 進去。

最後更新:day81(postdraw 相對 key 16k:剩評估)。

## 1. 可以跑

**B3:postdraw 相對 key 16k 的評估**(`docs/proposals/ABSTRACTION-postdraw-key.md` 第 7、11 節)。訓練、基準 ds4 16k 的 SBR / baselines / bucket 診斷、ds4 64k ablation 已跑完(day81)。剩下的依順序跑：

| # | 指令 | 時間 / 記憶體(估計) | 目的 |
|---|---|---|---|
| 1 | `python -m scripts.count_node_updates experiments/postdraw_key/rel.state.gz --out experiments/postdraw_key/update_counts_rel_16k.json` | 約 2 min | postdraw regret 更新次數(機制) |
| 2 | `python -m scripts.evaluate_checkpoint experiments/postdraw_key/rel_016000.chk.gz --previous solutions/hu_d5_full_bucket_s20_e70s_ds4/strategy_016000.chk.gz --out-dir experiments/postdraw_key/eval` | 約 6 h / 約 3 GB | 對打(推翻條件:≥ +2 SE)+ SBR seed 2027 + baselines + 覆蓋率 |
| 3 | `python -m scripts.evaluate_checkpoint experiments/postdraw_key/rel_016000.chk.gz --seed 2028 --sections sbr --out-dir experiments/postdraw_key/sbr_2028` | 約 5.5 h | SBR seed 2028 |
| 4 | `python -m scripts.diagnose_postdraw_buckets experiments/postdraw_key/rel_016000.chk.gz --out experiments/postdraw_key/buckets_rel_16k.json` | 約 15 min | 強牌面對下注棄牌率、BB 先手下注率 b0 vs 對子 |
| 5(選擇性) | `python -m scripts.evaluate_checkpoint experiments/postdraw_key/rel_016000.chk.gz --previous solutions/hu_d5_full_bucket_s20_e70s_ds4/strategy_032000.chk.gz --sections previous --out-dir experiments/postdraw_key/eval_vs_32k` | 約 30 min | 和 ds4 32k 對打(訓練時間 23,374 s vs 18,521 s),只當參考 |

2 和 3 可以開兩個視窗同時跑(各約 1.5-2 GB)。跑完把終端輸出貼給我。`experiments/postdraw_key/` 裡的 `.json` / `.txt`(包括已跑完的 `eval_ds4_16k/`、`sbr_2028_ds4_16k/`、`buckets_ds4_16k.json`、`ablation_ds4_64k.json`)請 commit 進去;checkpoint 和 state 不用。

## 2. 可以跑(選擇性)

| 指令 | 時間 / 記憶體 | 目的 |
|---|---|---|
| `python -m product.api.app --checkpoint checkpoints/production_v1.chk.gz --solution v1 --iterations 20000`,然後開 http://127.0.0.1:8000/docs | 載入約 30 秒 / 2 GB | 親手試 D1 的 API(Ctrl+C 結束) |

## 3. 需要你決定 / 審核的(不用跑)

- **D3**:`docs/HAND_TAXONOMY.md` 第 6 節(v1 方向)。
- **D1**:`docs/API.md` 第 10 節(第一階段已實作)。
