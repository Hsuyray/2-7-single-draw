# 提案:postdraw 下注節點的動作抽樣(day78)

標記:**[確認]** = 已用程式或實測驗證;**[推測]** = 推論。

## 1. 問題 [確認]

換牌抽樣(`--draw-action-sampling 4`,`docs/proposals/CFR-draw-action-sampling.md`)讓 predraw 和 draw 每小時的 regret 更新多約 6 倍，但 postdraw 反而少約 23%(該提案第 9 節，`scripts/diagnose_postdraw_updates.py`)。原因:

- 一次迭代的時間幾乎都花在 postdraw 子樹;換牌抽樣省下的正是 postdraw 的工作。
- 所以 postdraw 每小時的更新數由「走一次 postdraw 子樹要多久」決定，換牌抽樣改不了它。

筆電 C1 `hu_d5_full_bucket_s20_e70s_ds4` 32k:postdraw 打到時的近均勻 22.9%,和花更少時間的 e70s 8k(21.9%)一樣;Q3 現在主要卡在 postdraw。

## 2. 修法

`CFRTrainer.postdraw_action_sampling = k`(預設 0 = 原本的行為)。和換牌抽樣同一套做法，只用在 traverser 的 **postdraw 下注節點**:

- 每個下注動作 a 獨立地以 q(a) = min(1, max(0.05, k·σ(a))) 展開。
- 展開的:v̂(a) = v(a)/q(a);沒展開的:v̂(a) = 0;û = Σσv̂;r̂ = v̂ − û。
- 子樹帶權重 1/q(a)(和上面 draw 的權重相乘)。

程式碼重用 `_sampled_draw_node`(加一個 `target` 參數);k = 0 時走原本的路徑。只能配 external sampling + simple averaging。checkpoint 格式和 key 不變。

## 3. 為什麼應該有用

- traverser 在 postdraw 節點原本要把 2–5 個下注動作全部往下走，子樹大小是每層動作數的乘積。抽樣後每層平均只走約 k 個(σ 集中時更少)，一次 postdraw 子樹變便宜。
- 每次迭代的成本又會下降，同樣時間內三個階段的更新都會變多。postdraw 每個 traverser 節點每次被拜訪仍然更新一次 regret,所以 postdraw 每小時的更新數應該上升。**[推測]**
- 代價:
  - 權重會一層層相乘(draw 的 1/q 乘上每個 postdraw 節點的 1/q),所以雜訊變大，k 越小越嚴重。
  - k = 1 接近 outcome sampling(每層約一條路)。

## 4. 測試(`tests/test_draw_action_sampling.py`)

- 預設 0;負數、reach averaging 會被拒絕。
- postdraw 抽樣 = 0 時，和只開換牌抽樣的 trainer 指紋完全相同。
- 開 postdraw 抽樣訓練 30 次：同 seed 結果相同、和不開不同、平均策略加總為 1、沒有 NaN / inf、權重非負。
- **整條 traversal 不偏**:凍結學習，從同一個 postdraw 節點跑 300 次全部展開、3,000 次 k = 1,節點值和每個 regret 的平均都在 4 個合併 SE 內。
- 全部 963 個測試通過。

## 5. 實驗與推翻條件

雲端,fast sizing、`max_draw=5`、bucket、stack 20、seed 42、simple + uniform、換牌抽樣 k = 4。三個同時跑，各訓練 **3,600 s**(同樣時間):

- postdraw k = 0(基準 = 目前採用的 ds4)
- postdraw k = 2
- postdraw k = 1

每個都用 `scripts/diagnose_postdraw_updates.py` 量每小時更新數，以及實際打到狀態的更新數;checkpoint 跑 A2 `standard`(seed 2027),k = 1、2 對打基準(`--previous`)。

推翻條件(對基準):
- postdraw 每小時的 regret 更新沒有增加 → 機制推論錯，不採用。
- postdraw 打到時的近均勻沒有比較低 → 不採用。
- SBR、對打、baselines 任何一項顯著變差(> 2 SE)→ 不採用。
- coverage 掉超過 1 個百分點 → 不採用，先找原因。

## 6. 實驗結果

雲端，三組同時跑，各 3,600 s。輸出在 `experiments/postdraw_sampling/`(`ds4_pd{0,1,2}.json`、`eval/`)。

| 換牌 k = 4,postdraw k | 0(基準) | 2 | 1 |
|---|---|---|---|
| 迭代數 | 42,200 | 56,300(1.33×) | 59,300(1.41×) |
| info sets | 397,979 | 371,265 | 355,314 |
| regret 更新/小時:predraw / draw / postdraw | 188k / 286k / **907k** | 250k / 371k / **909k**(+0.2%) | 264k / 397k / **939k**(+3.5%) |
| average 更新/小時,postdraw | 1,425k | 1,134k(−20%) | 1,019k(−29%) |
| 打到的 postdraw 狀態:regret / average 更新中位數 | 9 / 17 | 11 / 14 | 12 / 12 |
| A2 coverage | 98.52% | 98.81% | 98.75% |
| A2 打到時近均勻:predraw / draw / postdraw | 2.40 / 7.51 / **9.27%** | 1.97 / 5.75 / **8.59%** | 1.85 / 5.73 / **11.77%** |
| SBR mean(單次 SE 約 0.65) | 3.24 | 2.74 | 3.18 |
| vs uniform / vs call_station | +1.94 / +0.59 | +2.18 / +0.69 | +1.93 / +0.82 |
| 對打基準 | | **+0.32 ± 0.14** | −0.08 ± 0.14 |
| Gates | FAIL Q6 | FAIL Q6 | FAIL Q3(postdraw)、Q6 |

判讀:

- **[確認] 推翻條件 1 成立：** postdraw 每小時的 regret 更新幾乎不變(+0.2% / +3.5%)。每次迭代只快 1.33–1.41 倍，省下的時間又平均分到三個階段;postdraw 本身的工作量沒有因此變多。機制推論(第 3 節)錯。
- **[確認]** 對手的 average 累積少了 20–29%:對手節點只在 traverser 抽中的路徑下才走到。打到的 postdraw 狀態 average 更新中位數 17 → 14 / 12。
- **[推測] 為什麼只快 1.4 倍：** postdraw 子樹很淺(一兩個決策就結束),而且 σ 還分散時 k·σ 常 ≥ 1,大部分動作照樣展開;能省的乘積不大。沒量每節點展開數，未驗證。
- k = 1:postdraw 打到時近均勻變差(9.27 → 11.77%,Q3 掉成 FAIL),條件 2 成立。
- k = 2:postdraw 近均勻 9.27 → 8.59%(單次，小)、對打 +0.32 ± 0.14(2.2 SE)、SBR 和 baselines 在雜訊內。**[推測]** 收益較可能來自 predraw / draw 多了 33% 的更新(多跑的迭代),不是 postdraw;而且是兩個 k 裡挑出來的單次結果，有多重比較的問題。

**結論：不採用**(條件 1 成立，k = 1 另外觸發條件 2)。postdraw 抽樣沒有解決 postdraw 更新率的問題。程式保留(預設 0,指紋不變),不接進 `save_training_checkpoint.py` / `solve_library.py`。k = 2 的對打收益若要追，應當成「整體加速」另立一個假設，用不同 seed 重跑確認，而不是當作 postdraw 的修法。
