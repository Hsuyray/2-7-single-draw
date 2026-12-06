# 提案:external sampling 的平均策略累積權重(day74,待核准)

標記:**[確認]** = 程式碼或推導確認;**[推測]** = 推論;**[實測]** = 雲端小實驗。

## 1. 現象 [確認，程式碼]
`solver/cfr_trainer.py` `_external_sampling_cfr`:平均策略只在**正在更新的玩家(traverser)自己的節點**累積，權重是自己的到達機率:

```python
node.accumulate_strategy(realization_weight=traverser_reach)
```

這段和 `_full_cfr`(完整走訪)的寫法一樣。完整走訪時這是正確的;external sampling 時不是。

## 2. 為什麼和 CFR 的定義不一致 [確認，推導]
CFR 的收斂保證是對這個平均策略成立:

  σ̄(I) = Σ_t π_i^t(I) σ^t(I) / Σ_t π_i^t(I)  (只用**自己的**到達機率 π_i 加權)

external sampling 裡，發牌(chance)和對手的動作是抽樣的。節點 I 在第 t 次被走到的機率是 π_c(I) · π_{-i}^t(I)。所以目前程式每次累積的**期望值**是

  π_c(I) · π_{-i}^t(I) · π_i^t(I) · σ^t(I)

多了一個 **π_{-i}^t(I)**(對手在第 t 次走到這裡的機率)。它會隨著對手策略改變，所以不是常數，平均的權重被扭曲：對手**比較常走到 I 的那些迭代**權重比較大。

訓練初期雙方都接近均勻，會頻繁走到之後很少走的路線(例如大加注、all-in 之後)。這些早期、接近均勻的策略在那些節點上權重過大，平均策略會被拉向均勻，而且要很多次迭代才會被稀釋掉(比例約 1/T)。

[推測] 這可能是「換牌階段平均策略一直接近均勻、current-vs-average 不下降」的原因之一:換牌節點分在 504 個公開節點、每個都在下注路線之後，受對手路線機率變化的影響最大。這只是推測，要用第 5 節的實驗驗證。

## 3. 修正(Lanctot et al. 2009 的 simple averaging)
平均策略改在**對手的節點**累積：對手節點的動作本來就照 σ^t 抽樣，加上 current strategy、權重 1。期望值是 π_c · π_j^t(I) · σ^t(I),也就是正確的自己到達機率(π_c 對同一個節點是常數)。

- 計算量不變(對手節點本來就要算 current strategy)。
- 不改 info set key、不改 checkpoint 格式;但存下來的平均策略數值會不同，**要重訓**。
- `_full_cfr` 不動。

## 4. [實測] 小實驗：同一次訓練，兩種平均
fast sizing、`max_draw=5`、bucket、seed 42、300 次(雲端 155 秒,66,562 節點)。regret 和抽樣完全相同，只有平均方式不同。在 39,722 個兩邊都有平均的節點(未加權平均):
- 兩種平均策略的距離(TV)平均 0.040。
- 離均勻的距離：目前的方式 0.012,simple averaging 0.044。

只代表兩者確實不同;300 次太少，不能說哪個比較好。

## 5. 驗證方式(提案)
1. 單元測試：在一個 info set 的到達機率會隨對手變化的情況下，兩種方式的期望權重(可以手算的小例子)。
2. **同一次訓練記錄兩種平均**(單一變因):fast sizing、`max_draw=5`、seed 42、4,000–8,000 次，在雲端背景跑(約 0.5 秒 / 次)。存兩份 checkpoint,用 A2 的評估(SBR、均勻比例、baselines)比較。
3. 固定 seed 的指紋：regret 表和節點數必須和修正前完全相同(只有平均不同)。

**什麼結果代表提案錯了**:simple averaging 的 SBR 和均勻比例沒有比目前的方式好(在雜訊內相同或更差)。那就維持現狀，只在文件記錄這個理論差異。

## 6. 之後
通過的話：改成 simple averaging(或兩者都存、預設 simple),C1 從 0 重訓一次。這是單一變因，可以和之後的其他改動(例如 Linear CFR 加權)分開評估。

## 7. [實測] 結果(day74,雲端)
設定：fast sizing、`max_draw=5`、bucket、stack 20、seed 42、external sampling,單次訓練同時記錄兩種平均(`scripts/compare_average_modes.py`;指紋和原 trainer 相同)。8,000 次 4,339 秒,358,987 節點。評估：A2 `standard`、seed 2027,simple 那份加 `--previous` 對打 current。報告在 `experiments/average_modes/eval/`。

策略距離(兩邊都有平均的節點，依 simple 的拜訪次數加權):

| 次數 | 比較節點 | TV(current vs simple) | current 離均勻 | simple 離均勻 |
|---|---|---|---|---|
| 2k | 50,220 | 0.221 | 0.219 | 0.326 |
| 4k | 87,631 | 0.197 | 0.276 | 0.348 |
| 8k | 136,891 | 0.168 | 0.327 | 0.372 |

A2 評估:

| 指標 | current 2k | simple 2k | current 8k | simple 8k |
|---|---|---|---|---|
| coverage | 82.05% | 83.21% | 94.29% | 94.73% |
| 有缺漏的牌局 | 39.28% | 38.12% | 15.73% | 14.49% |
| 實際打到的近均勻 predraw / draw / postdraw | 34.4 / 65.5 / 42.2% | 20.7 / 50.8 / 48.8% | 14.8 / 36.1 / 16.4% | **8.4 / 26.1 / 12.1%** |
| SBR mean(± repeats SE) | 4.53 ± 0.51 | 3.96 ± 0.08 | 3.71 ± 0.12 | 3.76 ± 0.07 |
| SBR 單次驗證 SE | 0.57–0.60 | 0.60–0.63 | 0.59–0.65 | 0.61–0.66 |
| vs uniform | +0.99 ± 0.12 | +0.84 ± 0.12 | +1.48 ± 0.12 | **+1.82 ± 0.12** |
| vs call_station | −0.14 ± 0.14 | +0.28 ± 0.14 | +0.46 ± 0.14 | +0.73 ± 0.15 |
| simple 對打 current | | +0.22 ± 0.12 | | +0.08 ± 0.13 |
| 失敗的 gate | Q1 Q2 Q3 Q6 | Q1 Q2 Q3 Q6 | Q1 Q2 Q3 Q6 | Q1 Q2 Q3 Q6(Q1 只剩 draw,Q3 predraw 過了) |

判讀:
- **[證據] 8k 時 simple 在每個階段的近均勻比例都比較低**(draw 36% → 26%),而且未拜訪節點存成均勻這點只會讓 simple 吃虧。vs uniform 高 0.34(約 2 SE),vs call_station 高 0.27(約 1.3 SE)。
- **[證據] SBR 分不出差別**:3.71 vs 3.76,差距遠小於單次驗證 SE 約 0.6。標準 preset 本來就測不出小於約 0.4 chips/deal 的差異(CLAUDE.md 已知限制)。
- **[證據] 對打不顯著**:2k +0.22 ± 0.12(1.8 SE),8k +0.08 ± 0.13。
- 2k 結果有好有壞(postdraw 近均勻和 vs uniform 比較差);太早期，雜訊大。
- **沒有任何指標在 8k 顯著變差。**

對照第 5 節的否證條件:「SBR **和**均勻比例都沒有比較好」→ 均勻比例有比較好，所以提案**沒有被否證**;但 SBR(唯一的可剝削度指標)也沒有證明它比較好。結論：理論上正確(CFR 的收斂保證是對 π_i 加權平均成立)、零額外計算、實測至少不差、品質指標偏好它。

## 8. 建議(待使用者決定)
1. 在 trainer 加 `average_mode`("reach" = 目前，"simple"),預設維持 "reach",所以既有指紋和測試不變;C1 manifest 記錄這個設定。
2. 加單元測試(第 5 節第 1 點)和指紋測試(兩種模式 regret 表相同)。
3. 不為了這一項單獨重訓 C1;先在雲端用同樣的小實驗做 Linear CFR(第 2 項),兩者都通過後，C1 用新設定重訓一次。

## 9. 已實作(day75,使用者 day75 同意採用)
- `CFRTrainer.average_mode`:`"reach"`(原本的方式，預設)或 `"simple"`。`"simple"` 只能配 external sampling(full traversal 沒有抽樣的對手節點，會直接報錯)。
- `scripts/save_training_checkpoint.py --average-mode {reach,simple}`。只有非預設值才寫進 training state 的 config,所以 day75 之前存的 state(全部是 reach)照樣能續跑;用不同的 average mode 續跑會被拒絕。
- C1:`solve_library add --average-mode`,manifest 的 `abstraction.average_mode`。舊的 entry 沒有這個欄位，視為 `reach`。
- checkpoint 格式(v3,凍結)**沒有改**,所以 checkpoint 檔本身不記錄 average mode;看 manifest 或 training state。
- 預設維持 `reach`:預設路徑的固定 seed 指紋和修改前完全相同(`scripts.fingerprint_node_store`:md5_bucket_40 11,259 節點 `3adfdeef…`,md2_exact_15 1,604 節點 `d2a3031b…`)。
- `simple` 模式下 `strategy_update_count` 數的是「當對手被走到的次數」,不是 traverser 的次數。

測試(`tests/test_average_mode.py`,`tests/test_training_run.py`):
- 明確指定 `reach` 和預設的指紋相同。
- `simple` 的 regret 表、節點和順序和 `reach` 完全相同，只有平均不同。
- `simple` 的 strategy sums 和 day74 實驗腳本的旁表**逐位元相同**(所以第 7 節的實驗結果就是這個實作的結果)。
- `simple` 每次累積權重 1:`strategy_weight_sum == strategy_update_count`。
- `--average-mode simple` 中斷再續跑 = 一次跑完;換 average mode 續跑會被拒絕。
- 第 5 節第 1 點(手算期望權重的小例子)沒有做：遊戲沒有夠小的子樹可以手算;改用上面「和實驗旁表逐位元相同」加上推導(第 2–3 節)。

下一步：第 2 項 Linear CFR,用同樣的雲端小實驗、以 `simple` 為基準比較。兩項都有結論後，C1 才新增一個解從 0 重訓。

## 10. [實測] C1 full sizing 8k(day76,筆電)

`hu_d5_full_bucket_s20_e70s`(simple)對 `hu_d5_full_bucket_s20_e70`(reach),兩者只差 average mode。節點數都是 1,342,329:regret 和取樣軌跡相同，只有平均策略不同(符合第 9 節的測試)。

| 8k | e70(reach) | e70s(simple) |
|---|---|---|
| coverage | 92.35% | 92.98% |
| 近均勻(實際打到;pre / draw / post) | 21.15 / 45.03 / 29.28% | 13.76 / 33.37 / 21.89% |
| deals with any miss | 21.79% | 20.29% |
| SBR mean | 3.63 ± 0.31 | 3.49 ± 0.12 |
| vs uniform | +1.32 ± 0.12 | +1.77 ± 0.12 |
| vs call_station | +0.15 ± 0.14 | +0.19 ± 0.15 |

和 day74 fast sizing 實驗同方向：近均勻每個階段都降 7–12 個百分點，vs uniform 好 0.44(約 2.6 SE),SBR 和 vs call_station 沒有可偵測的差別。對打(e70s vs e70)還沒跑。

### 10.1 對打 e70s 8k vs e70 8k(day79,筆電)

`--sections previous`(5,000 對局,seed 2027;`experiments/eval/e70s_vs_e70/`):**e70s(simple)+0.55 ± 0.14 chips/deal**(約 4 SE)。visit-weighted L1 0.21。

- **[確認]** 在 full sizing、同樣 8k 次迭代下,simple averaging 對打明顯贏 reach averaging。雲端 fast 8k 的對打沒有測出差別;這次是 full sizing 的直接證據，支持 day75 的採用決定。

