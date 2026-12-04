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

(跑完後填。)
