# 提案:draw 節點平均策略還是完全均勻時，輸出目前策略(day83)

標記:**[確認]** = 已用程式或實測驗證;**[推測]** = 推論。

## 1. 問題 [確認]

relative key 的正式 solution 32k,Q3 只剩 draw 沒過(打到時完全均勻 13.56%)。`scripts/diagnose_draw_phase.py`(`docs/EXPERIMENT_LOG.md` day83)把這些決策分成:
- (a) regret 一次都沒更新:50.7%(罕見的分類 / 局面);
- (b) 更新過，但目前策略還是均勻:1.1%;
- (c) regret 已經動了(目前策略不均勻),但平均策略還是完全均勻:**48.2%**。

(c) 的原因:simple averaging 只在**對手**經過節點時累加目前策略;這些節點每次被對手經過時 regret 都還沒動(或對手從沒經過，策略總和是 0),所以平均策略從頭到尾都是均勻。

## 2. 修法(只改輸出，不改訓練)

新的輸出模式 `--strategy-export draw_current`(`solver/strategy_export.py`):draw 節點如果**平均策略完全均勻**(和 Q3 同一個 1e-6 標準)**而且目前策略不均勻**,改寫目前策略;其他節點(包括平均已經動過的 draw 節點)照舊寫平均策略。key、checkpoint 格式、訓練都不變;和 `postdraw_current` 一樣，模式記在 `<output>.export.json`。

## 3. 為什麼應該有用 / 風險

- 這些節點的平均策略**完全沒有資訊**(就是初始的均勻),目前策略至少反映了 1 次以上的 regret 更新。**[推測]** 在這裡用目前策略不會丟掉任何已學到的東西。
- 風險：只更新 1-2 次的目前策略雜訊很大，可能很極端(一次抽樣就讓某個換法機率很高)。
- **預期效果很小:** 受影響的決策約占 draw 決策的 6.5%,而且多半是罕見局面。對打可能測不出差別(postdraw_current 在 `full` 是 +0.18 ± 0.15,沒過 +2 SE)。**[推測]**
- Q3 的 draw 數字會因為這個做法**本來就**下降(換掉的就是被算成均勻的節點),所以 Q3 變好不代表打得更好，只能看對打和 SBR。

## 4. 測試

- `tests/test_strategy_export.py::test_draw_current_replaces_exactly_uniform_draw_averages`:只有 draw 節點被換;被換的平均策略原本是均勻、換成的正是該節點的目前策略而且不均勻;留在均勻平均的 draw 節點目前策略也是均勻;資訊集集合不變;容差和 A2 的相同。
- 雲端試跑(`full`、relative、ds4、1,000 次迭代):從訓練狀態輸出(`--verify-average` 通過),換掉 8,733 個節點;`diagnose_draw_phase` 的完全均勻率 70.3% → **47.0%**(預測 70.3 × (1 − 0.315) ≈ 48%),剩下的 99.8% 都是 (a)。

## 5. 實驗與推翻條件(寫在跑之前)

筆電，從 32k 的訓練狀態輸出(不用重訓),和同一個 32k 的平均策略 checkpoint 比:
- 機制:Q3 的 draw 打到時完全均勻率至少降 4 個百分點(預期約 6.5)。沒降 → 機制錯(換掉的不是打到的節點)。
- 對打 draw_current vs average **≥ +2 SE** 才採用為這個 solution 的輸出模式;否則不採用(選項保留)。
- SBR 合併兩個 seed,比 average 的 2.56 變差超過約 1 → 不採用。
- baselines(vs uniform、vs call_station)顯著變差(> 2 SE)→ 不採用。

## 6. 筆電指令

1. `python -m scripts.export_checkpoint solutions/hu_d5_full_bucket_s20_e70s_ds4_rel/training.state.gz --strategy-export draw_current --output experiments/draw_current/rel_032000_draw_current.chk.gz --verify-average solutions/hu_d5_full_bucket_s20_e70s_ds4_rel/strategy_032000.chk.gz`(約 5 min;要印 `verified`)
2. `python -m scripts.evaluate_checkpoint experiments/draw_current/rel_032000_draw_current.chk.gz --previous solutions/hu_d5_full_bucket_s20_e70s_ds4_rel/strategy_032000.chk.gz --out-dir experiments/draw_current/eval`(約 5 h:coverage、SBR seed 2027、baselines、對打)
3. `python -m scripts.evaluate_checkpoint experiments/draw_current/rel_032000_draw_current.chk.gz --seed 2028 --sections sbr --out-dir experiments/draw_current/sbr_2028`(約 4.5 h,可和 2 同時跑)

## 7. 結果(day83,筆電，從 32k 的訓練狀態輸出)

| | draw_current | average(同一個 32k) |
|---|---|---|
| draw 打到時完全均勻 | **7.36%** | 13.85% |
| 覆蓋率 overall / draw | 97.80% / 95.79% | 97.67% / 95.50% |
| SBR seed 2027 / 2028 / 合併 | 2.89 / 3.21 / **3.05** | 2.23 / 2.89 / 2.56 |
| vs uniform | +3.16 ± 0.13 | +3.14 ± 0.13 |
| vs call_station | +0.61 ± 0.15 | +0.58 ± 0.15 |
| gates | FAIL 只剩 Q6(Q3 通過) | FAIL Q3、Q6 |

- 對打 draw_current vs average:**+0.19 ± 0.15(1.3 SE)**。visit-weighted L1 只有 0.07(draw),其他階段 0。

| 條件 | 結果 |
|---|---|
| 機制(draw 至少降 4 點) | **通過**(−6.5 點，和預測的 6.5 一致) |
| 對打 ≥ +2 SE | **沒過**(+0.19 ± 0.15) |
| SBR 合併不變差超過約 1 | 通過(+0.49,在雜訊內) |
| baselines | 通過 |

- **判定：不採用為這個 solution 的輸出模式**(預先寫的對打條件沒過);選項保留。和 postdraw_current 在 `full` 的結果(+0.18 ± 0.15)幾乎一樣。
- **證據:** 換掉的節點確實是打到的那些(機制成立),但打法沒有可測的改善。Q3 通過是這個做法本來就會造成的，不代表變好。
- **推論:** draw 的「平均落後」(c) 對實際打法影響很小;剩下的問題是 (a),也就是資訊集太碎、從沒被訓練到的罕見 draw 資訊集。下一步若要改善 draw,應該針對 (a)(合併 draw 分類)。

