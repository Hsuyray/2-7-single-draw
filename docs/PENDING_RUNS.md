# 待執行清單(筆電)

雲端 session 寫好程式、但需要在筆電上跑的東西，依順序列在這裡。跑完一項就刪掉那一項，並把結果檔 commit 進去。

最後更新:day82(relative 正式 solution 16k / 32k)。

## 1. 可以跑

**C1:`hu_d5_full_bucket_s20_e70s_ds4_rel`(relative postdraw key 的正式 solution,day82)。** 設定 = `hu_d5_full_bucket_s20_e70s_ds4` + `--postdraw-key relative`(一個變數)。manifest 已加好，里程碑 16k / 32k / 64k;這次只跑到 32k,64k 之後再跑(從 32k 的狀態續跑)。

16k 不用重訓：筆電上 `experiments/postdraw_key/rel.state.gz` 就是同樣設定(seed 42、sequential)訓練到 16k 的狀態。把它複製進解庫，`train --until 16000` 會直接記錄里程碑，不訓練(設定不同的話續跑會拒絕，所以不會混到錯的狀態)。依順序跑：

| # | 指令 | 時間 / 記憶體(估計) | 目的 |
|---|---|---|---|
| 1 | `New-Item -ItemType Directory -Force solutions/hu_d5_full_bucket_s20_e70s_ds4_rel` 然後 `Copy-Item experiments/postdraw_key/rel.state.gz solutions/hu_d5_full_bucket_s20_e70s_ds4_rel/training.state.gz`、`Copy-Item experiments/postdraw_key/rel.state.gz.json solutions/hu_d5_full_bucket_s20_e70s_ds4_rel/training.state.gz.json`、`Copy-Item experiments/postdraw_key/rel_016000.chk.gz solutions/hu_d5_full_bucket_s20_e70s_ds4_rel/strategy_latest.chk.gz` | 幾秒 | 用現有的 16k 狀態(複製，不是搬移) |
| 2 | `python -m scripts.solve_library train hu_d5_full_bucket_s20_e70s_ds4_rel --until 16000` | 幾秒 | 應印 `Recorded milestone 16,000`,沒有訓練;`status` 裡 16k 的 sha256 開頭應是 `dcd4bfba` |
| 3 | `python -m scripts.solve_library evaluate hu_d5_full_bucket_s20_e70s_ds4_rel 16000` | 約 5-6 h / 約 6 GB | 16k 的正式評估(修正後的程式)記進 manifest,停止規則要用 |
| 4 | `python -m scripts.solve_library train hu_d5_full_bucket_s20_e70s_ds4_rel --until 32000 --max-rss-gb 6` | 約 6-7 h(16k 是 18,521 s)/ 約 3 GB | 訓練到 32k;中斷就再跑同一個指令 |
| 5 | `python -m scripts.count_node_updates solutions/hu_d5_full_bucket_s20_e70s_ds4_rel/training.state.gz --out solutions/hu_d5_full_bucket_s20_e70s_ds4_rel/update_counts_032000.json` | 約 2 min | regret 更新次數;**要在訓練 64k 之前跑**(只保留最新狀態) |
| 6 | `python -m scripts.solve_library evaluate hu_d5_full_bucket_s20_e70s_ds4_rel 32000` | 約 5-6 h / 約 6 GB | 32k 正式評估(SBR seed 2027、coverage、baselines、gates) |
| 7 | `python -m scripts.evaluate_checkpoint solutions/hu_d5_full_bucket_s20_e70s_ds4_rel/strategy_032000.chk.gz --seed 2028 --sections sbr --out-dir solutions/hu_d5_full_bucket_s20_e70s_ds4_rel/eval_sbr_2028` | 約 4.5 h | SBR seed 2028(合併兩個 seed;ds4 32k 合併是 3.00) |
| 8 | `python -m scripts.evaluate_checkpoint solutions/hu_d5_full_bucket_s20_e70s_ds4_rel/strategy_032000.chk.gz --sections previous --previous solutions/hu_d5_full_bucket_s20_e70s_ds4/strategy_032000.chk.gz --out-dir solutions/hu_d5_full_bucket_s20_e70s_ds4_rel/eval_vs_ds4_32k` | 約 30 min | 對打 vs ds4 32k(同迭代數) |
| 9 | `python -m scripts.diagnose_postdraw_buckets solutions/hu_d5_full_bucket_s20_e70s_ds4_rel/strategy_032000.chk.gz --out solutions/hu_d5_full_bucket_s20_e70s_ds4_rel/buckets_032000.json` | 約 10-20 min | 強牌棄牌率、BB 先手 b0 vs 對子 |

第 3、6、7 可以開不同視窗同時跑(記憶體夠的話);第 4 要等第 2 完成。跑完把 `solutions/manifest.json`、`solutions/hu_d5_full_bucket_s20_e70s_ds4_rel/eval*/`、`solutions/hu_d5_full_bucket_s20_e70s_ds4_rel/*.json` commit 進去(checkpoint 和 state 不用)。

## 2. 可以跑(選擇性)

| 指令 | 時間 / 記憶體 | 目的 |
|---|---|---|
| `python -m product.api.app --checkpoint checkpoints/production_v1.chk.gz --solution v1 --iterations 20000`,然後開 http://127.0.0.1:8000/docs | 載入約 30 秒 / 2 GB | 親手試 D1 的 API(Ctrl+C 結束) |

## 3. 需要你決定 / 審核的(不用跑)

- **D3**:`docs/HAND_TAXONOMY.md` 第 6 節(v1 方向)。
- **D1**:`docs/API.md` 第 10 節(第一階段已實作)。
