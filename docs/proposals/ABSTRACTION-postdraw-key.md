# 提案:postdraw 資訊集改用相對 key + 固定動作選單(B3,day80)

狀態：提案，待使用者審核。動到凍結介面(`InformationState` / `PublicNodeKey` key 格式、checkpoint schema v3),核准後要升版本並重新訓練。

## 1. 問題(failure mode)

- **確認:** postdraw 下注不太看牌力(BB 先手下注 b0 0.87–0.90 vs 對子 0.76–0.81)。不是 regret bug,而是 postdraw 資訊集太碎：每個只拿到 1–5 次 regret 更新，平均策略停在早期接近均勻的樣子(`docs/B3_POSTDRAW_BUCKETS.md` 第 4 節)。
- **確認:** ds4 64k(`full`)有 18,716 個 postdraw 公開節點、1,244,848 個 postdraw 資訊集。
- **已試過、不夠:** 輸出目前策略(`CFR-postdraw-current-strategy.md`):強牌少棄牌，但 `full` 對打只 +0.18 ± 0.15,未達標。它只修「平均策略落後」,沒修「每個資訊集更新太少」。

## 2. 主要邏輯

**策略上幾乎一樣的 postdraw 局面，現在因為籌碼數字和下注尺寸不同，被當成不同的資訊集，各自從零學。改成用相對量描述局面、用固定的動作選單，讓它們共用同一份 regret 和平均策略，每份拿到的更新次數就會倍增。**

三個部分:

### 2.1 局面 key(只改 postdraw;predraw 和換牌不動)

| 欄位 | 內容 | 取代 |
|---|---|---|
| 位置 | 行動者是 BTN 還是 BB | 絕對座位 |
| SPR 分檔 | 有效籌碼(活著的玩家最小籌碼)/ 底池,5 檔:<0.5、0.5–1、1–2、2–4、≥4 | 原始浮點 pot、current_bet、每個玩家的 stack / committed |
| 雙方換牌張數 | (我, 對手) | 不變 |
| postdraw 序列 | 每步 (誰, 類型, 尺寸級別);級別 = 小(≤ 0.33 pot)/ 中(≤ 0.66)/ 大(> 0.66)/ all-in | 每步的絕對 raise_to |
| 能否加注 | 對手是否已 all-in(all-in 後不能再加注) | (新增，決定選單) |
| 手牌 | `PostdrawStrengthBucket`(128 檔) | 不變 |

拿掉的:整個 predraw 下注序列(含每個尺寸)、精確的底池和籌碼數字、postdraw 每一注的精確尺寸。

### 2.2 固定動作選單(最重要的一步)

現在 CFR 節點的下注動作是絕對 `raise_to`(例如「加到 7.4」),而且每個局面的合法尺寸不一樣(籌碼不夠時大尺寸變 all-in、太小的低於最小加注)。只要合法動作集合不同，就不能放進同一個資訊集，所以 key 裡必須帶「這個節點有哪些尺寸」,這會再把資訊集切碎(第 8 節:有它最多只合併 4–7×,沒有它 7–21×)。

改法:postdraw 每個節點都提供同一份選單：沒人下注時 check / 7 個底池比例 / all-in;面對下注時 fold / call / 7 個比例 / all-in(對手已 all-in 時只有 fold / call)。實際執行時，在真實局面把選到的比例算成籌碼，再**夾到合法範圍**:超過籌碼或達到 all-in 門檻 → all-in;低於最小加注 → 最小加注。

- 好幾個比例在某個局面可能執行成同一個籌碼數(例如都變 all-in)。CFR 不受影響：它們的價值相同,regret 一樣，機率等於分給同一個實際動作。輸出給使用者時把執行結果相同的動作合併顯示。
- 換牌已經用同樣的做法(`solver/bucket_action_codec.py`:節點存標準動作，執行時轉成實體動作)。下注照這個模式加一個 codec。
- 輸贏籌碼仍在真實遊戲裡算，零和、籌碼守恆不受影響;抽象只決定「哪些局面共用策略」和「選單長什麼樣」。

### 2.3 預期效果

第 8 節實測(`full` 4k):公開節點合併 **7.1×**(用尺寸級別)或 **21.4×**(只記類型);資訊集合併目前 3.1× / 5.8×。現在每個節點只填了約 18 個手牌 bucket,訓練越久，資訊集的合併倍數越接近公開節點的倍數。每個資訊集的更新次數按比例增加，平均策略應該跟得上 regret,postdraw 開始看牌力。

## 3. 為什麼應該有效

- 下注尺寸本來就是用底池比例產生的;策略上重要的是「相對底池多大」和「後面還有多少籌碼(SPR)」,不是絕對籌碼數。
- 拆解(第 8 節)顯示：真正的乘數是 postdraw 歷史裡每一注的精確尺寸，和每個節點不同的合法尺寸集合。predraw 的精確尺寸只靠底池數字帶進來，換成 SPR 分檔就消失。
- 保留尺寸級別(小 / 中 / 大 / all-in):對手下大注和下小注的範圍差很多，完全丟掉風險較大。只記類型(21×)當作第二個變數，之後再試。
- 不保留 predraw 最後加注者：它讓 key 多 1.5×;換牌張數已經帶了大部分範圍資訊。它也是之後可以加回來的單一變數。

## 4. 風險與正確性

- **不完美回憶(imperfect recall):** 合併後，玩家在 postdraw 忘了 predraw 細節和精確尺寸。CFR 在不完美回憶抽象上沒有收斂保證，但實務上常用且有效(Waugh et al. 2009 等)。我們用 A2 對打 / SBR 驗證，不靠理論保證。
- **夾值改變了可選的尺寸:** 某些局面裡「0.2 pot」可能被夾成最小加注，和原本的選項略有不同。執行出來的一定是合法動作(用 `legal_actions` 的同一套規則檢查);若合法動作集合裡沒有夾出來的值，就是 bug,測試要抓。
- **SPR 分檔太粗:** 同一檔內 SPR 1.0 和 1.9 可能需要不同策略。要用實驗驗證;若不好，加檔只改常數。
- **凍結介面:** 加 key 版本(新欄位 `postdraw_key = "relative"`,checkpoint schema v4)。v3 checkpoint 照舊可讀(`postdraw_key = "exact"`),舊結果不受影響。
- **查詢端(D1)與 range 工具:** `strategy_browser`、`range_view`、`public_node_navigator` 用公開節點導覽。第一階段只做訓練 + checkpoint + A2 評估;查詢端第二階段再接(查詢時由真實局面算出 key,比例動作轉回籌碼並合併重複)。
- **評估(A2)也要用同一套:** 自我對打、SBR、對打都要用同一個 key 函式和 codec。H2(存的動作 = 重建的合法動作)改成比較選單。
- **SBR 會怎樣不確定:** 抽象變粗，理論上可被利用的空間可能變大，所以 SBR 是推翻條件之一。

## 5. 實作步驟(核准後)

1. `solver/postdraw_abstraction.py`(新):相對 key 的資料結構、`postdraw_relative_node(game)`、選單 `postdraw_menu(game, policy)`、執行 `executable_menu_action(game, action, policy)`(夾值)。
2. `InformationState.from_game(..., postdraw_key=...)`:postdraw 且 `postdraw_key == "relative"` 時用相對 key;其餘完全不變。
3. `CFRTrainer(postdraw_key=...)`:`_legal_actions` / `_apply_node_action` 在 postdraw 用選單 codec。預設 `exact`,fingerprint 不變。
4. checkpoint metadata 加 `postdraw_key`(v4);`checkpoint_evaluation` 依 metadata 建 key 和動作。
5. `save_training_checkpoint.py --postdraw-key {exact,relative}`,進 `training_config`(會改變訓練結果，resume 必須一致);manifest 一個新的 solution id。
6. `node_store` 的 interning 處理新 key 型別。

## 6. 測試

- 預設 `exact`:固定 seed 前後比較(node 數、策略完全相同);全部既有測試通過。
- key 決定性：同一局面兩次得到同一 key;只差 predraw 尺寸、SPR 同檔、尺寸級別相同的兩個局面 → 同一 key;SPR 不同檔、級別不同、換牌數不同、能否加注不同 → 不同 key。
- 選單與夾值：每個選單動作執行出來的籌碼都在 `legal_actions` 的合法集合裡(大量隨機局面);all-in / 最小加注邊界;對手 all-in 時只有 fold / call。
- 同一資訊集的每個真實局面，選單完全相同。
- 零和與籌碼守恆:`relative` 訓練的自我對打每局零和(H3)。
- 存讀:v4 checkpoint 讀回策略完全相同;v3 照舊可讀。

## 7. 實驗與推翻條件

一個變數:`--postdraw-key relative` vs `exact`,其他同 ds4(`full`、bucket、simple、換牌抽樣 4、seed 42),同樣迭代數。先在雲端用小迭代數確認機制，再到筆電跑。

- **機制(先看):** postdraw 每個資訊集 regret 更新次數的中位數要明顯上升(≥ 3×);否則合併沒有發生，停止。
- **下注看牌力:** 強牌(b0–b20)面對下注的棄牌率下降;BB 先手下注率在 b0 和對子之間拉開。
- **對打:** `relative` 對 `exact`(同迭代數)≥ +2 SE。
- **不變差:** SBR(兩個 seed 合併)不變差超過約 1 chip/deal;baselines 不顯著變差(> 2 SE)。
- 任一條不過 → 不採用。

## 8. 第 0 步：用既有 checkpoint 量合併倍數(day80,雲端)

不改 solver,只在已存的資訊集上算候選 key 的數量:`scripts/ablate_postdraw_key.py`(另外 `scripts/decompose_postdraw_public_nodes.py` 加了 `slot_spr` 列)。`full` 用一個新訓練的小 checkpoint(ds4 設定 4,000 次迭代，392,120 節點;`experiments/postdraw_key/`)。每個候選都保留位置、SPR 分檔、雙方換牌數。

`full` 4k(16,719 個 postdraw 公開節點、302,029 個資訊集):

| 候選 | 公開 key | 合併 | 資訊集 | 合併 | 需要固定選單 |
|---|---|---|---|---|---|
| 只記類型 | 781 | 21.41× | 51,854 | 5.82× | 是 |
| 類型 + 合法尺寸集合 | 2,273 | 7.36× | 107,985 | 2.80× | 否 |
| 類型 + 合法集合 + predraw 加注者 | 4,102 | 4.08× | 148,781 | 2.03× | 否 |
| **尺寸級別(本提案)** | 2,356 | **7.10×** | 97,963 | **3.08×** | 是 |
| 尺寸級別 + 合法集合 | 3,804 | 4.40× | 148,354 | 2.04× | 否 |
| 尺寸級別 + 合法集合 + predraw 加注者 | 5,900 | 2.83× | 193,054 | 1.56× | 否 |
| 精確比例 + 合法集合 | 5,842 | 2.86× | 179,363 | 1.68× | 否 |
| 精確比例 + 合法集合 + predraw 加注者 | 9,003 | 1.86× | 224,873 | 1.34× | 否 |

fast 40k(3,168 個公開節點):只記類型 4.40×、尺寸級別 2.38×、尺寸級別 + 合法集合 2.05×(fast 只有 3 個尺寸，本來就不碎)。

- **確認:** 乘數主要來自 postdraw 歷史裡每一注的尺寸，以及每個節點不同的合法尺寸集合。只要合法集合留在 key 裡，最多合併約 4–7×;固定選單才能拿到 7–21×。
- **確認:** 第一版構想(精確比例 + 合法集合 + predraw 加注者)在 `full` 只合併 1.86×,不夠，所以改成本提案。
- 資訊集合併倍數低於公開節點的倍數，因為 4k 時每個公開節點平均只填了 18 個手牌 bucket(ds4 64k 是 66.5 個);訓練越久越接近公開節點的倍數。要用 ds4 64k 確認(`docs/PENDING_RUNS.md`)。

## 9. 第一階段實作(day80,核准後)

範圍：訓練 + checkpoint v4 + A2 評估。查詢端(D1)和 range 工具是第二階段，還沒接。

| 檔案 | 內容 |
|---|---|
| `solver/postdraw_abstraction.py`(新) | `RelativePostdrawNode`、`MenuRaise`、`spr_band`、`size_class`、`postdraw_history`、`relative_postdraw_node`、`postdraw_menu`、`menu_raise_to`(夾值)、`executable_menu_action` |
| `solver/information_state.py` | `from_game(..., postdraw_key="exact")`;relative 且在 postdraw 時用相對 key |
| `solver/cfr_trainer.py` | `postdraw_key` 欄位(預設 `exact`);relative 需要 `bet_sizing_policy`;`_legal_actions` / `_apply_node_action` 在 postdraw 用選單 |
| `solver/strategy_checkpoint.py` | v4 = relative(只有 relative 寫 v4,exact 照舊寫 v3);metadata `postdraw_key`,版本和 key 不一致就拒絕 |
| `solver/strategy_profile_evaluator.py`、`best_response.py`、`checkpoint_evaluation.py`、`exploitability_power.py`、`scripts/evaluate_checkpoint.py` | A2 依 metadata 用同一套 key 和選單;SBR 的回應者用精確 key,被評估的一方用相對 key;對打雙方 key 不同時各用自己的 helper(共用同一個 RNG);baselines 用精確動作 |
| `solver/node_store.py` | interning 支援新 key 型別 |
| `scripts/save_training_checkpoint.py` | `--postdraw-key {exact,relative}`(非 exact 時寫進 `training_config`) |
| `scripts/count_node_updates.py`(新) | 從 training state 算各階段 regret 更新次數(第 7 節的機制條件) |
| `scripts/diagnose_postdraw_buckets.py` | 讀得懂相對 key 的歷史，選單加注算作加注 |

測試:`tests/test_postdraw_abstraction.py`(11)、`tests/test_count_node_updates.py`(2);全部測試通過。

- **預設路徑不變(確認):** `full`、200 次迭代、seed 42,和改動前的 HEAD 比:29,334 個資訊集，策略完全相同,trainer fingerprint 相同,checkpoint 格式 3。
- **選單執行(確認，測試):** 隨機局面下每個選單加注執行出來都是合法加注;每局零和;同一個相對 key 的局面選單完全相同;沒被夾值的加注，歷史裡的尺寸級別和實際比例一致。
- **A2(確認，測試):** relative checkpoint 的自我對打覆蓋率找得到 postdraw 狀態，動作集合不一致 0 個;relative 對 exact 對打可跑且零和。

已知限制:

- 籌碼很淺時，選單可能提供 all-in,而精確樹在同一點沒有加注(選單只看引擎是否允許加注)。
- `uniform` 等 baselines 用精確動作，不用選單。
- 每次迭代較慢(`full` 300 次迭代：精確 47 s,相對 78 s,約 1.66×):每個 postdraw 節點要重算歷史和選單。之後可以快取，但要先證明有效再做。

## 10. 雲端機制實驗(day80,3k)

兩個訓練只差 `--postdraw-key`:`save_training_checkpoint --max-draw 5 --abstraction bucket --bet-sizing full --average-mode simple --draw-action-sampling 4 --iterations 3000 --seed 42`(`experiments/postdraw_key/mechanism/`)。

| | exact | relative |
|---|---|---|
| 訓練時間 | 約 490 s | 863 s(約 1.8×) |
| 節點數 | 315,503 | 176,981 |
| postdraw 資訊集 | 241,132 | 104,457(2.31× 合併) |
| postdraw regret 更新：平均 / 中位數 / 訪問加權中位數 | 0.50 / 0 / 0 | 1.74 / 1 / 4 |
| postdraw 更新 < 3 次的資訊集 | 98.8% | 82.1% |
| postdraw 覆蓋率(自我對打) | 53.1% | 91.5% |
| postdraw 打到時接近均勻 | 82.0% | 23.2% |
| 強牌(b0–b60)面對下注棄牌率(BTN \| opp raise) | 0.26–0.37 | 0.03–0.10(對子 0.38) |
| vs uniform | +0.98 ± 0.12 | +2.10 ± 0.12 |
| vs call_station | −0.11 ± 0.14 | +0.03 ± 0.15 |
| 對打(relative 對 exact) | | **+1.11 ± 0.13** |

predraw / 換牌的覆蓋率和接近均勻比例兩邊一樣(差異只在 postdraw)。

- **確認(機制條件通過):** postdraw 每個資訊集的 regret 更新次數平均 3.5×、訪問加權中位數 0 → 4。更新總數也變多(12.0 萬 → 18.2 萬):每個 postdraw 節點選單有 8 個加注，探索到的子節點比精確樹多。
- **證據:** 對打 +1.11(約 8 SE),強牌棄牌率下降。
- **要小心:** 3k 時精確 key 的 postdraw 有 47% 查不到(查不到就用均勻策略),所以對打的優勢有一部分是覆蓋率造成的，訓練越久差距可能越小。相對 key 每次迭代慢約 1.8×,也要比同樣訓練時間的結果。SBR 沒在雲端跑。
- **下一步:** 筆電 16k(`docs/PENDING_RUNS.md`):同迭代數和 ds4 16k 對打(推翻條件 ≥ +2 SE)、兩個 seed 的 SBR、baselines、bucket 診斷;另外和 ds4 32k(約同樣訓練時間)對打當參考。

**同時間比較(day80,雲端):** exact 跑 5,300 次迭代(兩個訓練同時跑時,exact 3k 用 508.5 s,所以 relative 3k 的 863 s 約等於 exact 5,090 次;5,300 次讓 exact 多一點時間;單獨跑實際 810 s)。476,134 個節點。

| | exact 5,300 | relative 3k |
|---|---|---|
| predraw / 換牌 / postdraw 打到時接近均勻 | 18.1 / 40.7 / 70.1% | 23.5 / 50.3 / 23.2% |
| postdraw 覆蓋率 | 68.6% | 91.5% |
| vs uniform | +1.22 ± 0.12 | +2.10 ± 0.12 |
| vs call_station | +0.14 ± 0.14 | +0.03 ± 0.15 |
| 對打(relative 對 exact) | | **+0.90 ± 0.14** |

- **證據:** 同時間下 relative 仍贏約 6.6 SE,雖然 exact 的 predraw / 換牌訓練得比較多。從同迭代數的 +1.11 只降到 +0.90,所以「多花時間」不是優勢的主要來源。
- **仍然混在一起:** exact 5,300 的 postdraw 還有 31% 查不到，覆蓋率仍是可能的主因之一;這要訓練更久(筆電 16k,exact 覆蓋率約 95%)才分得開。SBR 風險還沒測。

## 11. 筆電結果(day81,進行中)

**訓練:** `--postdraw-key relative` 16k:18,521 s(ds4 16k 是 10,294 s,1.80×),437,435 個節點(ds4 16k 是 908,799),峰值 RSS 1.95 GB。

**基準 ds4 16k(之前沒有報告):** SBR seed 2027 +3.84 ± 0.44、seed 2028 +3.05 ± 0.93,合併 **3.45**;vs uniform +1.79 ± 0.13、vs call_station +0.24 ± 0.14。bucket 診斷(強牌 b0 / 對子):BTN 面對下注棄牌 0.21 / 0.47、BB 先手下注 0.88 / 0.81。

**ablation,ds4 64k(1,244,848 個 postdraw 資訊集):** 尺寸級別 key 公開節點 7.54×、資訊集 **5.32×**(`full` 4k 是 3.08×);只記類型 23.6× / 13.9×;尺寸級別 + 合法集合 4.68× / 3.34×。

- **確認:** 第 8 節的預測成立：訓練越久，資訊集合併倍數越接近公開節點的倍數。相對 key 的實際訓練(16k)節點數也只有 ds4 16k 的 48%。

**relative 16k 評估(A2 `standard`):**

| | ds4 16k(exact) | relative 16k |
|---|---|---|
| 訓練時間 / 節點 | 10,294 s / 908,799 | 18,521 s / 437,435 |
| postdraw regret 更新(平均 / 訪問加權中位數) | 沒量(state 沒留) | 4.48 / 18 |
| 覆蓋率(整體 / 換牌 / postdraw) | 沒有完整報告 | 95.6 / 91.7 / 98.7% |
| 打到時接近均勻(predraw / 換牌 / postdraw) | 沒有完整報告 | 8.5 / 21.7 / 7.0% |
| SBR seed 2027 / 2028 | 3.84 / 3.05 | 4.70 / 4.55 |
| **SBR 合併** | **3.45** | **4.63(+1.18)** |
| vs uniform | +1.79 ± 0.13 | +3.00 ± 0.13 |
| vs call_station | +0.24 ± 0.14 | +0.35 ± 0.15 |
| BTN 面對下注棄牌(b0 / 對子) | 0.21 / 0.47 | **0.01 / 0.32** |
| BB 先手下注(b0 / 對子) | 0.88 / 0.81 | 0.89 / 0.82 |
| 對打 relative 對 ds4 16k | | **+1.35 ± 0.15**(9 SE) |
| 對打 relative 對 ds4 32k(23,374 s) | | +1.18 ± 0.15 |

第 7 節的條件:

| 條件 | 結果 |
|---|---|
| 機制(更新次數 ≥ 3×) | 通過(雲端 3k 3.5×;16k 平均 4.48、訪問加權中位數 18) |
| 強牌棄牌下降、BB 先手在 b0 和對子之間拉開 | 一半：棄牌 0.21 → 0.01 通過;BB 先手 0.89 / 0.82 沒拉開(8 個加注 + 1 個過牌，均勻是 0.89) |
| 對打 ≥ +2 SE | 通過(+1.35,同時間對 ds4 32k 也 +1.18) |
| SBR 兩個 seed 合併不變差超過約 1 | **不通過:+1.18**,兩個 seed 都比較差(+0.86、+1.50) |
| baselines 不顯著變差 | 通過(兩個都比較好) |

- **判定(依預先定好的規則):** SBR 條件不通過，所以**不採用為預設**。`--postdraw-key relative` 保留為選項。
- **證據:** 同時對打大勝、對固定對手也較好，但 SBR(找最佳回應)比較高。這正是第 4 節預先寫下的風險：抽象變粗，可被針對的空間變大。SBR 的回應者用精確動作和精確 key,可以利用相對 key 看不到的差別(例如同一尺寸級別裡不同的下注、同一 SPR 分檔裡不同的籌碼深度)。
- **假設(未驗證):** 漏洞主要在 postdraw,來自尺寸級別或 SPR 分檔太粗。也可能在 predraw / 換牌:相對 key 只改 postdraw,但 predraw / 換牌的策略是在新的 postdraw 值上學的。SBR 報告沒有按階段分的增益，現在分不出是哪一種。
- **要小心:** SBR 是下界，同一個 checkpoint 換 seed 會差約 1;這次兩個 seed 方向一致，差距約 3 SE(每邊 8 次的平均),比較像是真的。

**更正(day81):上面的 SBR 數字無效。** 確認的 bug(第一階段的 SBR 接法):回應者那一方在「照 profile 打」時(基準 baseline,以及回應沒學到時的 fallback)用精確 key 查 relative checkpoint,postdraw 全部查不到，變成均勻亂打。所以 baseline 被壓低，增益(= 回應值 − baseline)被灌水。證據：在 3k relative checkpoint 上同一批牌,baseline 兩個座位相加 −2.83(應該是 0;exact checkpoint 是 0.000);16k 的 8 次 SBR,baseline 平均 −1.63(ds4 16k 是 +0.13),但回應值平均反而比較低(2.99 vs 3.57)。SBR 條件的判定要等修好後重跑;exact checkpoint 不受影響。

**修正(day81):** `SampledBestResponse` 的回應者照 profile 打時(baseline、沒學到的 fallback、學習時沒學到節點的值)改成用 profile 自己的 key 和選單動作(`_profile_step`);回應者學最佳回應仍用精確 key 和精確動作。選單動作常常不在精確動作集合裡(隨機 3,000 局:1,920 個 postdraw 節點有 2,730 個選單動作對不到),所以不能直接對應，要在選單空間裡打。

- exact checkpoint 不受影響：固定 seed 的小 SBR 修正前後數字完全相同。
- 3k relative:同一批牌兩個座位的 baseline 相加從 −2.83 變成 0.000。
- 測試:`tests/test_regression_fixed_bugs.py` 新增 2 個(修正前會失敗);全部 995 個通過。
- 雲端小 SBR(300 回應局、1,500 驗證局、2 輪、每座位 1 次，雜訊約 ±0.5):relative 3k 平均 1.58、exact 3k 2.70、exact 5,300(同時間)1.73。relative 沒有變差。只是小樣本，判定以筆電 16k 重跑為準(`docs/PENDING_RUNS.md`)。

**修正後的 SBR(day82,筆電,commit 4f89f75):** seed 2027 +2.99 ± 0.22(seat 2.53 / 3.45)、seed 2028 +3.28 ± 0.34(2.91 / 3.65),合併 **3.14**;ds4 16k 是 3.45(**−0.31**,在雜訊內)。注意:repo 裡 commit 83480c8 的 `sbr_fixed_2027/` / `sbr_fixed_2028/` 是前一次跑的(開跑時還是舊程式，跑到一半才 pull;報告的 `git_commit` 是寫報告時才讀，所以顯示 4f89f75,但數字和有 bug 的版本逐位相同),要用這次的檔案取代。

第 7 節條件(更新):

| 條件 | 結果 |
|---|---|
| 機制 | 通過 |
| 強牌棄牌下降 / BB 先手在 b0 和對子之間拉開 | 棄牌通過(0.21 → 0.01);BB 先手**沒拉開**(0.89 / 0.82,ds4 16k 0.88 / 0.81) |
| 對打 ≥ +2 SE | 通過(+1.35) |
| SBR 不變差超過約 1 | **通過**(3.14 vs 3.45) |
| baselines | 通過 |

- **判定:** 只剩「BB 先手下注率拉開」這半條沒過。照預先寫的「任一條不過 → 不採用」,字面上不採用;要不要因為這半條改判，由使用者決定(不事後放寬規則)。
- **證據:** 其他幾條都大幅通過;BB 先手在兩個 checkpoint 都一樣不看牌力，這個問題相對 key 沒有改善，也沒有變差。BTN 面對過牌時有拉開(b0 0.97 / 對子 0.84,ds4 0.78 / 0.72)。

**決定(day82,使用者):採用。** 雖然強度條件只過一半(BB 先手沒拉開),使用者決定採用 `--postdraw-key relative`。和之前採用的做法一樣(simple averaging、換牌抽樣):程式的預設仍是 `exact`(固定 seed 的結果不變),「採用」是指之後的正式訓練(C1 solution)用 `--postdraw-key relative`。BB 先手不看牌力是另一個獨立問題，之後另外處理。

還沒做(採用後需要的):
1. C1 solution library 支援 `postdraw_key`(manifest 的 abstraction 欄位、`solve_library`),才能用它訓練正式 solution。
2. 第二階段：查詢 API 和 range 工具接上相對 key(使用者才查得到 v4 checkpoint 的 postdraw)。
3. `evaluate_checkpoint` 在開始時就記錄 git commit(這次 `sbr_fixed_*` 的混淆就是因為寫報告時才讀)。

