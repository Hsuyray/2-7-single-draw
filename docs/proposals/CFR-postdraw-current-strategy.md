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

## 6. 實驗結果(day80,雲端)

訓練 40,000 次迭代,4,931 s,391,959 節點;postdraw 280,004 個節點全部換成目前策略(`experiments/postdraw_current/summary.json`)。兩個 checkpoint 的 predraw / draw 策略完全相同(L1 = 0),postdraw L1 加權 0.41。

| 指標 | average | postdraw_current |
|---|---|---|
| 對打(current 對 average,5,000 對) | | **+0.389 ± 0.144**(2.7 SE) |
| SBR 平均(seed 2027) | 2.88 ± 0.29 | 2.95 ± 0.16 |
| vs uniform | +1.95 ± 0.12 | +2.13 ± 0.12 |
| vs call_station | +0.55 ± 0.15 | +0.85 ± 0.15 |
| postdraw 打到時近均勻 | 10.45% | 4.75% |
| postdraw 純策略(stored) | 11.8% | 51.5% |
| gates | FAIL Q3、Q6 | FAIL Q6 |

強牌面對下注的棄牌率(`buckets_*.log`,50,000 deals × 2):

| line | b0 | b1–4 | b5–20 | pair+ |
|---|---|---|---|---|
| BTN,對手下注 | 0.07 → 0.01 | 0.08 → 0.03 | 0.11 → 0.04 | 0.51 → 0.51 |
| BB,我過牌、對手下注 | 0.10 → 0.01 | 0.17 → 0.02 | 0.20 → 0.07 | 0.60 → 0.65 |
| BB,我下注、對手加注 | 0.11 → 0.05 | 0.12 → 0.01 | 0.15 → 0.04 | 0.59 → 0.60 |

BTN 對手過牌時下注率 b0 0.98 對 pair+ 0.69(average:0.93 對 0.72)。BB 先手下注率仍不看牌力(約 0.7,兩者相同)。

推翻條件對照:
- 對打 +2.7 SE ≥ +2 SE:**通過**。
- 強牌棄牌率明顯下降:**通過**。
- SBR 差 +0.07(遠小於 1);baselines 都比基準好(未顯著):**通過**。

**結論:** 四條都沒推翻。限制：單一次訓練、單一 seed、fast sizing、40k;Q3 由 FAIL 變 PASS 部分是機械性的(目前策略很少剛好均勻),不能當成收斂證據。目前策略在 51.5% 的 postdraw 節點是純策略，理論上比較好被針對,grouped SBR 沒看到，但它的解析度約 0.4 chip/deal。門檻 `--threshold` 沒調(全部替換)。

下一步(待使用者決定):`full` sizing 在筆電上重複(同一 trainer 輸出兩個 checkpoint,對打 + SBR 兩個 seed);若通過，再把輸出選項接到正式入口(`scripts/save_training_checkpoint.py`、`solver/solution_library.py`),預設不變。

## 7. 接進 pipeline(day80)

訓練不變，只改「checkpoint 存哪個策略」,所以它不是訓練設定(不進 `training_config`,resume 可以改)。

- `solver/strategy_export.py`(新):`export_strategy_index(trainer, mode, threshold)`,mode = `average`(預設，就是 `trainer.strategy_index()`)或 `postdraw_current`。實驗腳本 `scripts/export_postdraw_current_strategy.py` 改用它。
- `scripts/save_training_checkpoint.py --strategy-export {average,postdraw_current}`:預設 `average` 走原本的 `trainer.save_checkpoint`。
- `scripts/export_checkpoint.py`(新):從訓練狀態(`training.state.gz`)輸出任一模式的 checkpoint,`--verify-average CKPT` 先確認狀態的平均策略和該 checkpoint 完全相同。另寫 `<output>.export.json` 記錄模式。
- checkpoint schema(v3)沒有欄位記錄模式，刻意不改(凍結介面);模式記在 `.export.json`。

測試:`tests/test_strategy_export.py`(7 個):`average` 就是 trainer 的 index;`postdraw_current` 只改 postdraw 節點、且等於目前策略;訓練旗標不改訓練狀態(fingerprint 相同),且和從狀態輸出的結果完全相同;`--verify-average` 對的接受、錯的拒絕。預設路徑固定 seed 前後比較(300 iterations,fast):17,723 個 information set,策略完全相同。全部 978 個測試通過。

還沒做(等 `full` 結果):`solutions/manifest.json` / `scripts/solve_library.py` 的輸出模式欄位。`full` 重複不用重新訓練：從 ds4 64k 狀態輸出，和既有的 64k checkpoint 比(`docs/PENDING_RUNS.md` 第 1 節)。

## 8. `full` 重複結果(day80,筆電)

ds4 64k 訓練狀態 → `scripts/export_checkpoint.py`(`--verify-average` 通過，平均策略和 `strategy_064000.chk.gz` 完全相同),和 64k 平均策略 checkpoint 比。數字:`experiments/postdraw_current_full/README.md`。

| 推翻條件 | 結果 | 判定 |
|---|---|---|
| 對打 ≥ +2 SE | +0.177 ± 0.145(1.2 SE) | **觸發(不通過)** |
| 強牌面對下注棄牌率明顯下降 | b0–b20 0.09–0.21 → 0.00–0.07;pair+ 不變 | 通過 |
| SBR 不變差超過約 1 | 兩個 seed 合併 2.44 vs 3.05 | 通過 |
| baselines 不顯著變差 | uniform 2.48 vs 2.52;call_station 0.76 vs 0.56 | 通過 |

**結論(依預先寫好的規則):不採用為預設。** 機制在 `full` 成立(強牌少棄牌,postdraw 近均勻 11.8% → 6.5%,其他都沒變差),但對打的好處沒有達到 2 SE。

- **證據:** fast 40k +0.39 ± 0.14、full 64k +0.18 ± 0.15,兩次方向相同;設定不同，不合併成一個檢定。
- **假說:** full 64k 的平均策略已經比 fast 40k 好(postdraw 強牌棄牌率本來就較低的線較多),目前策略能修的空間比較小;另外目前策略在 45% 的 postdraw 節點是純策略，可能抵掉部分好處。兩者都沒驗證。
- 事後加大對打樣本來湊 2 SE 是改規則，不做。
- `--strategy-export` 保留(預設 `average`,不影響任何既有結果);manifest 不加欄位。
- 根本原因(postdraw 資訊集太碎、更新太少)沒變;下一步應該回到 abstraction(`docs/B3_POSTDRAW_BUCKETS.md` 6.2:下注尺寸是最大的乘數)。

