# 待執行清單(筆電)

雲端 session 寫好程式、但需要在筆電上跑的東西，依順序列在這裡。跑完一項就刪掉那一項，並把結果檔 commit 進去。

最後更新:day80(postdraw 相對 key 第一階段：筆電實驗)。

## 1. 可以跑

**B3:postdraw 相對 key + 固定選單，筆電實驗**(`docs/proposals/ABSTRACTION-postdraw-key.md` 第 7、9、10 節)。一個變數：`--postdraw-key relative`,其他和 `hu_d5_full_bucket_s20_e70s_ds4` 相同(seed 42、sequential)。基準是已有的 ds4 16k(同迭代數)。依順序跑：

| # | 指令 | 時間 / 記憶體(估計) | 目的 |
|---|---|---|---|
| 1 | `python -m scripts.save_training_checkpoint --max-draw 5 --abstraction bucket --bet-sizing full --average-mode simple --draw-action-sampling 4 --postdraw-key relative --iterations 16000 --seed 42 --max-rss-gb 6 --output experiments/postdraw_key/rel_016000.chk.gz --state-output experiments/postdraw_key/rel.state.gz` | 約 5.5 h(ds4 16k 是 10,294 s,相對 key 每次迭代約 1.9×)/ 約 2-3 GB | 訓練;中斷可加 `--resume experiments/postdraw_key/rel.state.gz` 接著跑 |
| 2 | `python -m scripts.count_node_updates experiments/postdraw_key/rel.state.gz --out experiments/postdraw_key/update_counts_rel_16k.json` | 約 2 min | postdraw regret 更新次數(機制) |
| 3 | `python -m scripts.evaluate_checkpoint experiments/postdraw_key/rel_016000.chk.gz --previous solutions/hu_d5_full_bucket_s20_e70s_ds4/strategy_016000.chk.gz --out-dir experiments/postdraw_key/eval` | 約 3 h / 約 6 GB | 對打(推翻條件:≥ +2 SE)+ SBR seed 2027 + baselines |
| 4 | `python -m scripts.evaluate_checkpoint experiments/postdraw_key/rel_016000.chk.gz --seed 2028 --sections sbr --out-dir experiments/postdraw_key/sbr_2028` | 約 2.5 h | SBR seed 2028 |
| 5 | `python -m scripts.evaluate_checkpoint solutions/hu_d5_full_bucket_s20_e70s_ds4/strategy_016000.chk.gz --sections sbr,baselines --out-dir experiments/postdraw_key/eval_ds4_16k` | 約 2.5 h | 基準 ds4 16k 還沒有 SBR / baselines 報告 |
| 6 | `python -m scripts.evaluate_checkpoint solutions/hu_d5_full_bucket_s20_e70s_ds4/strategy_016000.chk.gz --seed 2028 --sections sbr --out-dir experiments/postdraw_key/sbr_2028_ds4_16k` | 約 2.5 h | 基準 SBR seed 2028 |
| 7 | `python -m scripts.diagnose_postdraw_buckets experiments/postdraw_key/rel_016000.chk.gz --out experiments/postdraw_key/buckets_rel_16k.json` 和同一指令換成 `solutions/hu_d5_full_bucket_s20_e70s_ds4/strategy_016000.chk.gz --out experiments/postdraw_key/buckets_ds4_16k.json` | 各約 10-20 min | 強牌面對下注棄牌率、BB 先手下注率 b0 vs 對子 |
| 8(選擇性) | `python -m scripts.evaluate_checkpoint experiments/postdraw_key/rel_016000.chk.gz --previous solutions/hu_d5_full_bucket_s20_e70s_ds4/strategy_032000.chk.gz --sections previous --out-dir experiments/postdraw_key/eval_vs_32k` | 約 1 h | 同樣訓練時間(ds4 32k 是 23,374 s)的對打，只當參考 |

跑完把 `experiments/postdraw_key/` 裡的 `.json` / `.txt` 和終端輸出貼給我(checkpoint 和 state 不用 commit)。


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
