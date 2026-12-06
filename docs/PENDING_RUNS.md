# 待執行清單(筆電)

雲端 session 寫好程式、但需要在筆電上跑的東西，依順序列在這裡。跑完一項就刪掉那一項，並把結果檔 commit 進去。

最後更新:day79(加入 B3 公開節點拆解)。

## 1. B3:拆解 full sizing 的 postdraw 公開節點(約 15–20 分鐘)

雲端 fast 的結果見 `docs/B3_POSTDRAW_BUCKETS.md` 第 6 節。在 ds4 64k(full sizing)上量同樣的東西。只讀 checkpoint,不訓練。

```powershell
git pull origin claude/lucid-ritchie-myhksz
python -m scripts.decompose_postdraw_public_nodes solutions/hu_d5_full_bucket_s20_e70s_ds4/strategy_064000.chk.gz --deals 50000 --out experiments/postdraw_buckets/public_nodes_ds4_64k.json
git add experiments/postdraw_buckets
git commit -m "day79: B3 postdraw public-node decomposition on ds4 64k"
git push origin claude/lucid-ritchie-myhksz
```

把最後印出的表貼給我。

## 2. 可以跑(選擇性)

| 指令 | 時間 / 記憶體 | 目的 |
|---|---|---|
| `python -m product.api.app --checkpoint checkpoints/production_v1.chk.gz --solution v1 --iterations 20000`,然後開 http://127.0.0.1:8000/docs | 載入約 30 秒 / 2 GB | 親手試 D1 的 API(Ctrl+C 結束) |

## 3. 需要你決定 / 審核的(不用跑)

- **D3**:`docs/HAND_TAXONOMY.md` 第 6 節(v1 方向)。
- **D1**:`docs/API.md` 第 10 節(第一階段已實作)。
