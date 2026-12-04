# 待執行清單(筆電)

雲端 session 寫好程式、但需要在筆電上跑的東西，依順序列在這裡。跑完一項就刪掉那一項，並把結果檔 commit 進去。

最後更新:day77(ds4 32k 完成，繼續到 64k)。

## 1. 推上 e70s 8k 的結果，並跑對打(約 5 分鐘)

訓練和評估已完成(day76),結果已寫進 `docs/EXPERIMENT_LOG.md`。筆電上 manifest 和評估報告還沒推上來，另外補一個只跑對打的短評估(e70s 對 e70,正值 = simple 贏):

```powershell
git pull origin claude/lucid-ritchie-myhksz
python -m scripts.evaluate_checkpoint solutions/hu_d5_full_bucket_s20_e70s/strategy_008000.chk.gz --previous solutions/hu_d5_full_bucket_s20_e70/strategy_008000.chk.gz --sections previous --out-dir experiments/eval/e70s_vs_e70
git add solutions/manifest.json solutions/hu_d5_full_bucket_s20_e70s/eval experiments/eval/e70s_vs_e70
git commit -m "day76: C1 e70s 8k trained and evaluated; head-to-head vs e70"
git push origin claude/lucid-ritchie-myhksz
```

`--sections previous` 只跑對打，不跑 SBR,所以不是 benchmark 報告，也不會記進 manifest。

## 2. C1:ds4 繼續訓練到 64k,再評估(訓練約 5 小時，評估約 7 小時)

32k 的結果已寫進 `docs/EXPERIMENT_LOG.md`(day77)。postdraw 沒有跟著變好，要看多給時間後會不會改善。64k 累計約 42,000 s,和 e70 16k(44,779 s)差不多，可以做同樣時間的比較(正值 = ds4 贏):

```powershell
git pull origin claude/lucid-ritchie-myhksz
python -m scripts.solve_library train hu_d5_full_bucket_s20_e70s_ds4 --until 64000
python -m scripts.solve_library evaluate hu_d5_full_bucket_s20_e70s_ds4 64000
python -m scripts.evaluate_checkpoint solutions/hu_d5_full_bucket_s20_e70s_ds4/strategy_064000.chk.gz --previous solutions/hu_d5_full_bucket_s20_e70/strategy_016000.chk.gz --sections previous --out-dir experiments/eval/ds4_64k_vs_e70_16k
python -m scripts.evaluate_checkpoint solutions/hu_d5_full_bucket_s20_e70s_ds4/strategy_064000.chk.gz --previous solutions/hu_d5_full_bucket_s20_e70s_ds4/strategy_032000.chk.gz --sections previous --out-dir experiments/eval/ds4_64k_vs_ds4_32k
git add solutions/manifest.json solutions/hu_d5_full_bucket_s20_e70s_ds4/eval experiments/eval/ds4_64k_vs_e70_16k experiments/eval/ds4_64k_vs_ds4_32k
git commit -m "day78: C1 e70s_ds4 64k trained and evaluated; head-to-head vs e70 16k and ds4 32k"
git push origin claude/lucid-ritchie-myhksz
```

看什麼:postdraw 打到時的近均勻(32k:22.9%)和 postdraw coverage(95.95%)有沒有下降;對 e70 16k 的對打;SBR(32k:2.58)。

## 3. 可以跑(選擇性)

| 指令 | 時間 / 記憶體 | 目的 |
|---|---|---|
| `python -m product.api.app --checkpoint checkpoints/production_v1.chk.gz --solution v1 --iterations 20000`,然後開 http://127.0.0.1:8000/docs | 載入約 30 秒 / 2 GB | 親手試 D1 的 API(Ctrl+C 結束) |

## 4. 需要你決定 / 審核的(不用跑)

- **D3**:`docs/HAND_TAXONOMY.md` 第 6 節(v1 方向)。
- **D1**:`docs/API.md` 第 10 節(第一階段已實作)。
