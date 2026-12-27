# 提案:合併 draw 分類(draw bucket 粗化)(day83)

標記:**[確認]** = 已用程式或實測驗證;**[推測]** = 推論。等使用者核准後才實作。

## 1. 問題 [確認]

relative key 的正式 solution 32k(`hu_d5_full_bucket_s20_e70s_ds4_rel`),Q3 只剩 draw 沒過(打到時完全均勻 13.85%)。`scripts/diagnose_draw_phase.py`(`docs/EXPERIMENT_LOG.md` day83):

- 完全均勻的 draw 決策有一半(50.7%)是 **(a) regret 一次都沒更新**的資訊集;另一半是平均落後 (c)。
- (c) 已用 `draw_current` 輸出測過：機制成立，但對打只有 +0.19 ± 0.15,**打法沒有可測的改善**(`docs/proposals/CFR-draw-current-strategy.md` 第 7 節)。剩下的是 (a)。
- (a) 集中在罕見的分類：整個訓練預期出現 < 20 次的分類占 draw 決策 13.1%,卻占完全均勻決策 47.4%。

draw 資訊集 = 手牌的 draw 分類(`solver/draw_hand_bucket.py` 的 `DrawHandBucket`)× 公開節點(約 504 個)。分類共 **2,193 個**(全部 2,598,960 手牌精算;等效數量 486):

| 手牌類型 | 分類數 | 手牌比例 | 罕見分類的手牌比例 |
|---|---|---|---|
| 沒對子 | 140 | 47.2% | 0.4% |
| 一對 | 380 | 40.9% | 8.9% |
| 沒對子 + 四張同花 | 700 | 3.0% | 3.0% |
| 兩對 | 153 | 4.8% | 2.8% |
| 三條 | 153 | 2.1% | 2.1% |
| 一對 + 四張同花 | 380 | 1.3% | 1.3% |
| 其他(順、同花、葫蘆、四條、順 + 四張同花) | 287 | 0.7% | 0.7% |

(罕見 = 32k 次迭代中預期 < 20 次。)四張同花的變體(`flush_risk_positions` 記下哪幾個位置是同花色)有 1,125 個分類，只占 4.3% 的手牌。

## 2. 修法

新的選項 `--draw-bucket coarse`(預設 `standard`,結果完全不變)。draw 階段的手牌 key 改用粗化的分類 **K3**,predraw 和 postdraw 都不變(一次只改一個變數;predraw 之後另外考慮):

1. **不記四張同花的位置:** `flush_risk_positions` 全設 False(`is_flush`,也就是五張同花，照留)。
2. **有對子的手牌，把 T-J 和 Q-K-A 合成一類:** `rank_classes`、`pair_classes`、`trip_classes`、`quad_classes` 裡的 5 改成 4。沒對子的手牌不變(J 高和 K 高要不要停牌差很多)。

牌的排列順序(`draw_bucket_card_ordering`)**不變**,所以換牌動作(依排序位置棄哪幾張)的意思不變;只是更多手牌共用同一個資訊集。實作上就是對 `DrawHandBucket` 做 `dataclasses.replace`,型別不變。

### 靜態量測 [確認](雲端，全部手牌精算)

| 候選 | 分類數 | 等效數量 | 罕見(< 20 次)手牌比例 | 極罕見(< 5 次) |
|---|---|---|---|---|
| 現在 | 2,193 | 486 | 19.1% | 6.0% |
| 只做 1(不記同花位置) | 1,068 | 390 | 15.1% | 2.3% |
| 只做 2(有對子時合併高牌) | 1,689 | 343 | 12.0% | 4.4% |
| **K3 = 1 + 2** | **744** | **275** | **7.8%** | **1.4%** |

### 資訊損失 [確認，但只是代理指標]

隨機抽 6,000 手牌，每手對 32 種換法精算「換完後是 9 低或更好的機率」(`draw_outcome_counts`);一個分類內所有手牌共用一個換法(對整組最好的那個),看每手牌比它自己最好的換法損失多少:

| | 組數 | 平均損失(機率) | 不在自己最好換法上的手牌 |
|---|---|---|---|
| 現在 | 920 | 0.0000 | 1.8% |
| K3 | 466 | 0.0001 | 2.5% |

- 代理指標只看「做成 9 低」,沒有看停牌 vs 換牌、J / Q 高的強度、對手範圍;而且抽樣下現在的分類有很多組只有一手牌(會低估現在的損失)。所以這只說明 K3 沒有明顯合併掉「最好換法不同」的手牌，不是完整證明。

## 3. 為什麼應該有用 / 風險

- 罕見分類的手牌從 19.1% 降到 7.8%;等效分類數 486 → 275(每個資訊集平均拿到約 1.8 倍的更新)。(a) 是完全均勻的一半，主要在罕見分類，所以 draw 的完全均勻率應該明顯下降。**[推測]** 預期 32k 時 draw 打到時完全均勻 ≤ 10%(Q3 通過，而且不是靠輸出方式)。
- 風險 1:合併後某些手牌的最好換法其實不同(例如四張同花時要不要留同花色的牌、有對子時 T 和 K 的差別),代理指標看不出。
- 風險 2:罕見的**局面**(第二個換牌、對手換 0 或 5 張)不受影響;公開節點只有 10-100 次決策的地方占完全均勻的 39%,這部分這次不處理。
- 風險 3:和 postdraw key 一樣，所有查策略的地方都要用同一種分類，否則會全部查不到(bug 5 的教訓)。要改的地方:`InformationState.from_game`(訓練、評估、SBR 都經過這裡)、`hand_strategy_resolver.py`、查詢 API(第二階段)、`response_grouping.py`(SBR 分組，要確認)。

## 4. checkpoint 和相容性

- checkpoint metadata 新增 `draw_bucket`(`standard` / `coarse`);只有 `coarse` 的 checkpoint 寫新版本(v5),`standard` 照舊寫 v3 / v4,所以舊的 checkpoint 和預設路徑都不變。
- 訓練狀態的設定(`--resume` 檢查)加上 `draw_bucket`(只在不是預設時記錄，和其他選項一樣)。
- 解庫:manifest 的 `abstraction.draw_bucket`,舊項目當作 `standard`。

## 5. 測試

- 預設 `standard`:固定 seed 訓練，節點數和策略和改之前完全相同(fingerprint)。
- `coarse`:同一個 K3 分類的手牌得到同一個 key;不同 K3 分類的手牌 key 不同;排列順序和換牌動作和 `standard` 相同。
- 用 coarse checkpoint 做評估：覆蓋率、SBR 的基準(profile 對 profile,兩個位置加總 ≈ 0,bug 5 的測試方式)都要用 coarse 查得到。
- 靜態量測腳本 `scripts/ablate_draw_bucket.py`(把第 2 節的兩個表做成可重跑的腳本)。

## 6. 實驗與推翻條件(寫在跑之前)

1. **雲端機制(同迭代數，`full`、relative、ds4,3k 左右):** draw 資訊集至少少 1.5 倍;draw 節點 regret 更新的 visit-weighted 中位數上升;draw 完全均勻率下降。任一條沒有 → 機制錯，停止。
2. **筆電(一個變數：正式 solution 的設定 + `--draw-bucket coarse`),16k 和現在的 relative 16k 比:**
   - 對打 **≥ +2 SE** 才採用;
   - SBR 合併兩個 seed 不變差超過約 1;
   - baselines 不顯著變差(> 2 SE);
   - draw 打到時完全均勻率比 relative 16k(21.7%)低。
   - 任一條沒過 → 不採用(選項保留)。

## 7. 實作順序(核准後)

1. 靜態量測腳本 + `--draw-bucket` 選項(訓練器、`InformationState`、checkpoint v5、訓練狀態設定)+ 測試 + 預設路徑 fingerprint 不變。
2. A2 評估、SBR、`hand_strategy_resolver` 用 checkpoint 的分類查。
3. 雲端機制實驗;通過後給筆電指令。
4. 解庫支援;查詢 API 等 relative key 的第二階段一起做。
