# 待執行清單(筆電)

雲端 session 寫好程式、但需要在筆電上跑的東西，依順序列在這裡。跑完一項就刪掉那一項，並把結果檔 commit 進去。

最後更新:day79(加入 SBR 換 seed 重跑)。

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

## 2. SBR 換 seed 重跑:ds4 64k 和 32k(各約 5.5 小時，可同時跑)

ds4 64k 的 SBR 比 32k 高(2.58 → 3.54,幾乎全在座位 1:2.17 → 4.41,約 2 SE),但對打是 64k 贏(+0.29 ± 0.14)。用另一個 seed(2028)對兩個 checkpoint 各重跑一次 SBR,看座位 1 的差距還在不在。只跑 SBR(`--sections sbr`),其他區塊不跑;不會記進 manifest。

開兩個 PowerShell 視窗同時跑(各約 3 GB 記憶體):

視窗 1:
```powershell
git pull origin claude/lucid-ritchie-myhksz
python -m scripts.evaluate_checkpoint solutions/hu_d5_full_bucket_s20_e70s_ds4/strategy_064000.chk.gz --seed 2028 --sections sbr --out-dir experiments/eval/sbr_reseed
```

視窗 2(等視窗 1 的 `git pull` 完成再開始):
```powershell
python -m scripts.evaluate_checkpoint solutions/hu_d5_full_bucket_s20_e70s_ds4/strategy_032000.chk.gz --seed 2028 --sections sbr --out-dir experiments/eval/sbr_reseed
```

兩個都跑完後:
```powershell
git add experiments/eval/sbr_reseed
git commit -m "day79: ds4 64k and 32k SBR re-run with seed 2028"
git push origin claude/lucid-ritchie-myhksz
```

怎麼判斷：
- 64k 座位 1 在 seed 2028 仍比 32k 高約 2 SE 以上 → 很可能是真的漏洞，下一步找是哪些狀態被抓到，先不往 128k 訓練。
- 差距消失或反過來 → seed 2027 的差距是雜訊，64k 可以接著訓練。

## 3. 可以跑(選擇性)

| 指令 | 時間 / 記憶體 | 目的 |
|---|---|---|
| `python -m product.api.app --checkpoint checkpoints/production_v1.chk.gz --solution v1 --iterations 20000`,然後開 http://127.0.0.1:8000/docs | 載入約 30 秒 / 2 GB | 親手試 D1 的 API(Ctrl+C 結束) |

## 4. 需要你決定 / 審核的(不用跑)

- **D3**:`docs/HAND_TAXONOMY.md` 第 6 節(v1 方向)。
- **D1**:`docs/API.md` 第 10 節(第一階段已實作)。
