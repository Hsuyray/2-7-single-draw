# 待執行清單(筆電)

雲端 session 寫好程式、但需要在筆電上跑的東西，依順序列在這裡。跑完一項就刪掉那一項，並把結果檔 commit 進去。

最後更新:day83(relative 正式 solution 32k 跑完)。

## 1. 可以跑

**draw 階段診斷(day83,先跑這個;要在訓練 64k 之前，因為要用 32k 的訓練狀態):**

`python -m scripts.diagnose_draw_phase solutions/hu_d5_full_bucket_s20_e70s_ds4_rel/strategy_032000.chk.gz --state solutions/hu_d5_full_bucket_s20_e70s_ds4_rel/training.state.gz --out solutions/hu_d5_full_bucket_s20_e70s_ds4_rel/draw_diagnosis_032000.json`

約 5-10 分鐘 / 約 4-5 GB(checkpoint 和訓練狀態都要載入)。跑之前確認 `python -m scripts.solve_library status hu_d5_full_bucket_s20_e70s_ds4_rel` 的 training state 還在 32,000(不然腳本會拒絕)。輸出整段貼給我，並 commit `draw_diagnosis_032000.json`。

**C1 relative 16k / 32k 已跑完(day83,結果在 `docs/EXPERIMENT_LOG.md`)。** 還沒 commit 的:`solutions/manifest.json`(要有 16k、32k 兩筆評估)、`solutions/hu_d5_full_bucket_s20_e70s_ds4_rel/eval/`、`eval_sbr_2028/`、`eval_vs_ds4_32k/`、`buckets_032000.json`、`update_counts_032000.json`(第 4 步;如果還沒跑，要在訓練 64k 之前跑)。

選擇性(約 30 min):對打 vs ds4 64k(ds4 64k 訓練 51,180 s,比 relative 32k 的 40,270 s 多):
`python -m scripts.evaluate_checkpoint solutions/hu_d5_full_bucket_s20_e70s_ds4_rel/strategy_032000.chk.gz --sections previous --previous solutions/hu_d5_full_bucket_s20_e70s_ds4/strategy_064000.chk.gz --out-dir solutions/hu_d5_full_bucket_s20_e70s_ds4_rel/eval_vs_ds4_64k`

之後(使用者有空時):`python -m scripts.solve_library train hu_d5_full_bucket_s20_e70s_ds4_rel --until 64000 --max-rss-gb 6`,評估時不要和訓練同時跑(兩個都會寫 manifest)。

## 2. 可以跑(選擇性)

| 指令 | 時間 / 記憶體 | 目的 |
|---|---|---|
| `python -m product.api.app --checkpoint checkpoints/production_v1.chk.gz --solution v1 --iterations 20000`,然後開 http://127.0.0.1:8000/docs | 載入約 30 秒 / 2 GB | 親手試 D1 的 API(Ctrl+C 結束) |

## 3. 需要你決定 / 審核的(不用跑)

- **D3**:`docs/HAND_TAXONOMY.md` 第 6 節(v1 方向)。
- **D1**:`docs/API.md` 第 10 節(第一階段已實作)。
