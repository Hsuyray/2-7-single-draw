# 待執行清單(筆電)

雲端 session 寫好程式、但需要在筆電上跑的東西，依順序列在這裡。跑完一項就刪掉那一項，並把結果檔 commit 進去。

最後更新:day76(採用換牌抽樣 k=4)。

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

## 2. C1:換牌抽樣 k=4 從 0 開始訓練到 32k,再評估(訓練約 3–5 小時，評估約 6–7 小時)

day76 採用 `--draw-action-sampling 4`(`docs/proposals/CFR-draw-action-sampling.md`)。新的解 `hu_d5_full_bucket_s20_e70s_ds4` = e70s 加上 k=4,只改這一個變數。**先做完第 1 項**(manifest 先推上去，避免合併衝突)。

雲端實測 full sizing 前 300 次迭代：k=4 56 s,k=0 384 s(約 6.9 倍)。所以 32k 估計 3–5 小時;e70s 8k 在筆電用了 27,906 s,所以 32k 應該花得比它少，可以直接做「同樣時間」的比較。

A. 訓練(約 3–5 小時):

```powershell
git pull origin claude/lucid-ritchie-myhksz
python -m scripts.solve_library add hu_d5_full_bucket_s20_e70s_ds4 --stack 20 --max-draw 5 --abstraction bucket --bet-sizing full --seed 42 --milestones 8000,16000,32000,64000 --average-mode simple --draw-action-sampling 4 --note "Day76: hu_d5_full_bucket_s20_e70s plus draw-action sampling k=4 (docs/proposals/CFR-draw-action-sampling.md); one variable changed vs e70s. Trained with button_seat=0 only; button 1 needs D1 seat relabelling."
python -m scripts.solve_library train hu_d5_full_bucket_s20_e70s_ds4 --until 32000
python -m scripts.solve_library status hu_d5_full_bucket_s20_e70s_ds4
git add solutions/manifest.json
git commit -m "day77: C1 e70s_ds4 trained to 32k"
git push origin claude/lucid-ritchie-myhksz
```

B. 評估(約 6–7 小時，主要是 SBR;對打各約 5 分鐘。正值 = ds4 贏):

```powershell
python -m scripts.solve_library evaluate hu_d5_full_bucket_s20_e70s_ds4 32000
python -m scripts.evaluate_checkpoint solutions/hu_d5_full_bucket_s20_e70s_ds4/strategy_032000.chk.gz --previous solutions/hu_d5_full_bucket_s20_e70s/strategy_008000.chk.gz --sections previous --out-dir experiments/eval/ds4_32k_vs_e70s_8k
python -m scripts.evaluate_checkpoint solutions/hu_d5_full_bucket_s20_e70s_ds4/strategy_032000.chk.gz --previous solutions/hu_d5_full_bucket_s20_e70/strategy_032000.chk.gz --sections previous --out-dir experiments/eval/ds4_32k_vs_e70_32k
git add solutions/manifest.json solutions/hu_d5_full_bucket_s20_e70s_ds4/eval experiments/eval/ds4_32k_vs_e70s_8k experiments/eval/ds4_32k_vs_e70_32k
git commit -m "day77: C1 e70s_ds4 32k evaluated; head-to-head vs e70s 8k and e70 32k"
git push origin claude/lucid-ritchie-myhksz
```

看什麼:
- 同樣時間：對 e70s 8k(訓練時間較少或相近)。
- 同樣迭代數：對 e70 32k(80,143 s;coverage 97.71%,draw 近均勻 21%,SBR mean 1.77)。
- 訓練中 `status` 的每個 milestone 時間，就是 full sizing 的實際加速。
- 推翻條件同提案第 5 節;另外留意 vs call_station(雲端低了約 1.8 SE)。

## 3. 可以跑(選擇性)

| 指令 | 時間 / 記憶體 | 目的 |
|---|---|---|
| `python -m product.api.app --checkpoint checkpoints/production_v1.chk.gz --solution v1 --iterations 20000`,然後開 http://127.0.0.1:8000/docs | 載入約 30 秒 / 2 GB | 親手試 D1 的 API(Ctrl+C 結束) |

## 4. 需要你決定 / 審核的(不用跑)

- **D3**:`docs/HAND_TAXONOMY.md` 第 6 節(v1 方向)。
- **D1**:`docs/API.md` 第 10 節(第一階段已實作)。
