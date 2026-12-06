# 提案:postdraw 更新很少的節點，輸出目前策略(day79)

標記:**[確認]** = 已用程式或實測驗證;**[推測]** = 推論。

## 1. 問題 [確認]

`docs/B3_POSTDRAW_BUCKETS.md` 第 4 節:
- postdraw 可以棄牌的節點幾乎都只有 1–5 次 regret 更新。
- regret 方向正確：強牌棄牌的累計 regret 很負，**目前策略**(regret matching)幾乎不棄(0.011)。
- 但 checkpoint 存的是**平均策略**,裡面還有早期接近均勻的幾次，強牌平均仍棄 0.39。自我對打時，強牌面對下注棄約 10%,跟注其實多約 26 chips。

## 2. 修法(只改輸出，不改訓練)

同一個訓練完的 trainer,輸出 checkpoint 時：postdraw 下注節點若 regret 更新少於門檻(這次 = 全部),改寫目前策略;其他節點照舊寫平均策略。key、checkpoint 格式、訓練都不變。

實驗腳本:`scripts/export_postdraw_current_strategy.py`(還沒接進正式訓練入口)。

## 3. 為什麼應該有用 / 風險

- 更新很少時，平均策略主要反映「一開始的均勻」,目前策略反映「已經看到的 regret」。1–5 次更新下，後者資訊多。**[推測]**
- 風險:CFR 只保證**平均策略**收斂;目前策略會在幾個動作之間跳，對手可以利用。更新多的節點這個風險較大，所以門檻之後可以調。
- 風險：目前策略在只更新一兩次時可能很極端(例如一次的雜訊就讓某個動作機率 1)。

## 4. 測試(`tests/test_export_postdraw_current_strategy.py`)

- 只有 postdraw 節點改變，改成的正是該節點的目前策略;其他節點和平均策略完全相同;每個策略加總為 1。
- 門檻 0:一個都不換，和平均策略完全相同。

## 5. 實驗與推翻條件

雲端,fast sizing、`max_draw=5`、bucket、stack 20、seed 42、simple + uniform、換牌抽樣 k = 4,訓練 40,000 次迭代，存兩個 checkpoint(`experiments/postdraw_current/`):
- `average.chk.gz`(基準)
- `postdraw_current.chk.gz`(postdraw 全部改目前策略)

比較:A2 `standard`(seed 2027),postdraw_current 對打 average(`--previous`);`scripts/diagnose_postdraw_buckets.py`(下注 / 棄牌看不看牌力)和 `scripts/diagnose_postdraw_action_values.py`(動作價值)。

推翻條件(對基準):
- 對打沒有贏(< +2 SE)→ 不採用。
- 強牌(b0–b20)面對下注的棄牌率沒有明顯下降 → 機制錯，不採用。
- SBR 變差超過約 1 chip/deal(同 checkpoint 換 seed 就會差約 1,見 day79)或 baselines 顯著變差(> 2 SE)→ 不採用。

## 6. 實驗結果

(跑完後填。)
