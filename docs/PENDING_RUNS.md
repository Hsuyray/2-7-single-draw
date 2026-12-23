# 待執行清單(筆電)

雲端 session 寫好程式、但需要在筆電上跑的東西，依順序列在這裡。跑完一項就刪掉那一項，並把結果檔 commit 進去。

最後更新:day81(SBR bug 修正後重跑 relative 16k 的 SBR)。

## 1. 可以跑

**B3:relative 16k 的 SBR 重跑**(SBR bug 已修,day81;`docs/proposals/ABSTRACTION-postdraw-key.md` 第 11 節)。先 `git pull`。ds4 16k 不用重跑(exact 不受影響)。兩個可以開兩個視窗同時跑:

| # | 指令 | 時間 / 記憶體(估計) | 目的 |
|---|---|---|---|
| 1 | `python -m scripts.evaluate_checkpoint experiments/postdraw_key/rel_016000.chk.gz --sections sbr --out-dir experiments/postdraw_key/sbr_fixed_2027` | 約 6-7 h / 約 1.5 GB | SBR seed 2027(修正後) |
| 2 | `python -m scripts.evaluate_checkpoint experiments/postdraw_key/rel_016000.chk.gz --seed 2028 --sections sbr --out-dir experiments/postdraw_key/sbr_fixed_2028` | 約 6-7 h / 約 1.5 GB | SBR seed 2028(修正後) |

判定(預先定好的):兩個 seed 合併，和 ds4 16k 的 3.45 比，不能變差超過約 1。跑完把輸出貼給我並 commit `.json` / `.txt`。


## 2. 可以跑(選擇性)

| 指令 | 時間 / 記憶體 | 目的 |
|---|---|---|
| `python -m product.api.app --checkpoint checkpoints/production_v1.chk.gz --solution v1 --iterations 20000`,然後開 http://127.0.0.1:8000/docs | 載入約 30 秒 / 2 GB | 親手試 D1 的 API(Ctrl+C 結束) |

## 3. 需要你決定 / 審核的(不用跑)

- **D3**:`docs/HAND_TAXONOMY.md` 第 6 節(v1 方向)。
- **D1**:`docs/API.md` 第 10 節(第一階段已實作)。
