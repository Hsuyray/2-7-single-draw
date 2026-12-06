# 提案:draw 節點的換牌動作抽樣(day76)

標記:**[確認]** = 已用程式或實測驗證;**[推測]** = 推論。

## 1. 問題:draw 階段的更新為什麼少 [確認]

雲端診斷：fast sizing、`max_draw=5`、bucket、simple averaging、seed 42,2,000 次迭代(1,164 s),直接讀 trainer 的節點計數。draw 分成先換(大盲)和後換(button,看得到大盲換幾張):

| 階段 | 節點 | public 節點 | 手牌 bucket | 動作數 | regret 更新 / 迭代 | 每次迭代的子樹展開 |
|---|---|---|---|---|---|---|
| predraw | 7,728 | 20 | 789 | 2–5 | 4.3 | 14 |
| draw(先換) | 5,353 | 19 | 592 | **32** | 2.0 | 64 |
| draw(後換) | 17,051 | 114 | 603 | **32** | 3.9 | 124 |
| postdraw | 186,842 | 3,152 | 127 | 2–5 | 141 | 368 |

讀法:
- **每次迭代，每個 draw public 節點只更新一個手牌 bucket**(這一局發到的那手牌)。draw 每次迭代只有約 6 次 regret 更新，分散在 22,404 個狀態上;每個狀態每次迭代的更新數，draw 2.7e-4,postdraw 7.6e-4,predraw 5.6e-4。
- **後換的人 public 節點多 6 倍**:key 裡有對手換幾張(0–5)。這是真實資訊，不能合併。
- **draw 的每次更新都很貴**:traverser 在 draw 節點要把 32 個換牌都往下走完整棵 postdraw 子樹。每次迭代的 458 次節點拜訪裡，postdraw 佔 372,幾乎全部來自 traverser 這 32 個分支。
- 每個 draw 節點有 32 個動作，下注節點只有 2–5 個：同樣的更新次數，draw 要離開均勻更難。

所以「每次迭代的 draw 更新數」是結構決定的(一局一手牌);能改的是**每次迭代的成本**:成本幾乎都花在把 32 個換牌全部展開，其中大部分是明顯錯誤的換牌(B2:v2 已訓練的 draw 狀態仍有 4–28% 機率放在可避免的錯誤上)。

## 2. 修法:traverser 的 draw 節點只展開一部分換牌，重要性加權

`CFRTrainer.draw_action_sampling = k`(`--draw-action-sampling k`,預設 0 = 原本的行為)。只在 traverser 的 draw 節點:
- 每個換牌動作 a 獨立地以機率 q(a) = min(1, max(0.05, k·σ(a))) 展開(σ = 目前的 regret-matching 策略),平均約 k 個。
- 展開的動作:v̂(a) = v(a)/q(a);沒展開的:v̂(a) = 0。節點值 û = Σσ(a)v̂(a),regret r̂(a) = v̂(a) − û。
- 展開的子樹帶權重 1/q(a) 往下傳：子樹裡 traverser 的 regret 和對手節點的 simple averaging 累積都乘上它。

E[v̂(a)] = v(a),所以節點值、每個 regret、每個平均策略的累積量都是不偏的(和 external sampling 本身一樣是不偏估計，只是變異數較大)。下限 0.05 保證每個換牌都還會被探索；好的換牌(σ 大)幾乎每次都展開。

這是 Average Strategy Sampling(Gibson et al. 2012)的同類做法，改用目前策略決定展開機率，只用在動作最多的 draw 節點。

限制:
- 只能配 `--average-mode simple`:reach averaging 在 traverser 節點用 traverser 的 reach 累積，沒展開的分支會漏掉。
- checkpoint 格式(v3)和 key 不變。

## 3. 為什麼應該有用

draw 更新數 / 小時 = 每次迭代的更新數(不變)× 每小時迭代數。實測(雲端、fast sizing、300 次迭代、三個同時跑):

| k | 秒 | 節點 | 相對速度 |
|---|---|---|---|
| 0(原本) | 197 | 66,562 | 1× |
| 8 | 52 | 26,294 | 3.8× |
| 4 | 35 | 18,385 | 5.6× |

**[推測]** 同樣時間可以多跑約 4–5 倍迭代，所以 draw(和其他每個階段)的更新次數也多約 4–5 倍；代價是每次更新的雜訊變大。淨效果要靠實驗。節點變少是因為很少被選的換牌之後的 postdraw 狀態還沒建立;coverage 量的是實際打到的路徑，要看它有沒有變差。

## 4. 測試(`tests/test_draw_action_sampling.py`)

- 預設是 0;負數、reach averaging、full traversal 會被拒絕。
- k = 0 和原本的 trainer 指紋完全相同(預設路徑 sample_weight 永遠是 1.0,乘 1.0 是精確的)。
- 展開機率：上限 1、下限 0.05。
- **精確不偏**:對 4 個動作列舉所有展開 / 不展開的組合，期望的節點值和 regret 剛好等於精確值(3 組策略，含有 0 機率的動作)。
- **整條 traversal 不偏**:凍結學習(add_regrets / accumulate_strategy 不改節點),從同一個 draw 節點跑 100 次全部展開、1,000 次 k=4,draw 節點的值和 32 個 regret 的平均都在 4 個合併 SE 內。
- 開抽樣訓練 30 次：同 seed 結果相同、和不抽樣不同、所有平均策略加總為 1、沒有 NaN / inf、權重非負。
- C1:manifest `abstraction.draw_action_sampling`(沒有這個欄位 = 0),`training_argv` 會傳給訓練 script;非 0 時寫進 training state 的 config(換設定續跑會被拒絕)。

## 5. 實驗與推翻條件

fast sizing、`max_draw=5`、bucket、stack 20、seed 42、simple + uniform,和 day74 / day75 同一串牌局。k = 4,存 8k / 16k / 24k / 32k。基準 = day74 的 `avgmodes__simple__008000`(k = 0)。A2 `standard`、seed 2027。

比較兩種:
- **同樣時間**(主要):k = 4 中訓練時間最接近基準 8k 的 milestone。
- 同樣迭代數(8k):看每次迭代的品質損失有多大。

推翻條件(同樣時間):
- draw 的近均勻比例沒有比較低 → 不採用。
- SBR、對打、baselines 任何一項顯著變差(> 2 SE)→ 不採用，先找原因。
- coverage 明顯下降(> 1 個百分點)→ 不採用，先找原因。

## 6. 實驗結果(day76,雲端)

設定如第 5 節。訓練(雲端，和其他工作同時跑，時間只能粗略比較):
- k = 4:8k 838 s / 207,535 節點;16k 1,744 s;24k 2,668 s;32k 3,610 s / 365,807 節點。每次迭代快約 5.8 倍。
- 基準 k = 0:8k 4,833 s / 358,987 節點(和 day74 simple 8k 節點數相同;A2 報告的數字也和 day74 完全一樣)。

同樣時間取 k = 4 的 **32k**(3,610 s,比基準 8k 少約 25% 時間，對抽樣不利)。報告在 `experiments/draw_sampling/eval/`,對打 = `--previous` 基準 8k(正值 = k = 4 贏)。

| | 基準 k=0 8k | k=4 8k(同迭代) | **k=4 32k(同時間)** |
|---|---|---|---|
| 訓練秒數 | 4,833 | 838 | 3,610 |
| coverage | 94.73% | 92.64% | **98.13%** |
| 近均勻(實際打到;pre / draw / post) | 8.36 / 26.07 / 12.13% | 8.73 / 24.28 / 45.71% | **2.90 / 9.10 / 12.66%** |
| 有任何 miss 的牌局 | 14.49% | 19.51% | 5.92% |
| SBR mean(per-run SE 約 0.65) | 3.76 | 4.12 | **2.22** |
| vs uniform | +1.82 ± 0.12 | +1.05 ± 0.12 | +1.94 ± 0.12 |
| vs call_station | +0.73 ± 0.15 | +0.37 ± 0.15 | +0.37 ± 0.15 |
| 對打(vs 基準 8k) | | −0.81 ± 0.14 | −0.14 ± 0.14 |
| gates 失敗 | Q1 Q2 Q3 Q6 | Q1 Q2 Q3 Q6 | **Q3(只剩 postdraw)、Q6** |

讀法:
- **[確認] 同樣迭代數比較差**(SBR 較高、postdraw 近均勻 45.7%、對打 −0.81,約 6 SE):每次更新雜訊大，且很少被選的換牌之後的 postdraw 狀態還沒建立。這是預期的代價。
- **[確認] 同樣(更少)時間比較好**:draw 近均勻 26.1% → 9.1%,predraw 8.4% → 2.9%,postdraw 持平;coverage +3.4 個百分點，Q1、Q2 第一次通過;SBR 3.76 → 2.22(差 1.54,約 3 SE 以上)。
- vs uniform、對打：差異在 1 SE 內。
- **vs call_station 低了 0.37(約 1.8 SE)**:沒到推翻門檻(2 SE),但方向不好，要在下一次跑留意。**[推測]** 可能和 postdraw 近均勻沒有改善有關(call_station 只在下注節點有差)。

依第 5 節推翻條件：三條都沒有觸發 → **建議採用 k = 4**。

限制:
- 只有一個 seed、fast sizing、雲端計時(同時跑多個工作)。
- full sizing 的加速倍數沒量過:postdraw 子樹更大，加速應該不會更小 **[推測]**,但要在筆電上實測。

## 7. 決定(day76)

使用者決定採用 k = 4。full sizing 雲端實測(前 300 次迭代):k = 4 56 s / 43,578 節點,k = 0 384 s(約 6.9 倍)。C1 新解 `hu_d5_full_bucket_s20_e70s_ds4`(e70s + k = 4)交給筆電跑(`docs/PENDING_RUNS.md` 第 2 項):同樣時間對 e70s 8k、同樣迭代數對 e70 32k。

## 8. C1 筆電結果(day77)

`hu_d5_full_bucket_s20_e70s_ds4`(e70s + k = 4)訓練到 32k,用 A2 評估。e70 是 reach averaging,e70s / ds4 是 simple,所以只有 e70s 8k 是只差一個變數的比較。

| | e70 8k | e70s 8k | **ds4 32k** | e70 16k | e70 32k |
|---|---|---|---|---|---|
| training s (laptop) | 16,341 | 28,011 | **23,374** | 44,779 | 80,143 |
| info sets | 1,342,329 | 1,342,329 | 1,242,223 | 1,691,842 | 2,047,494 |
| coverage | 92.35% | 92.98% | 97.03% | 95.65% | 97.71% |
| near-uniform when played (pre / draw / post) | 21.2 / 45.0 / 29.3% | 13.8 / 33.4 / 21.9% | 5.2 / 13.5 / 22.9% | 13.7 / 31.3 / 18.2% | 8.1 / 21.2 / 10.4% |
| deals with any miss | 21.79% | 20.29% | 9.93% | 13.22% | 7.36% |
| SBR mean | 3.63 | 3.49 | 2.58 | 3.01 | 1.77 |
| vs uniform / vs call_station | +1.32 / +0.15 | +1.77 / +0.19 | +2.11 / +0.48 | +1.97 / +0.72 | +2.66 / +1.09 |
| head-to-head (ds4 32k vs) | | +0.13 ± 0.14 | | | −1.08 ± 0.14 |

- **[確認] 筆電 full sizing 每次迭代快約 3.5 倍**(8k:4,553 s vs e70 16,341 s;32k:23,374 s vs 80,143 s),不是雲端前 300 次迭代的 6.9 倍。
- **[確認] 對 e70s 8k(時間較少)**:draw 近均勻 33.4 → 13.5%,predraw 13.8 → 5.2%,coverage +4 個百分點,SBR −0.9(約 2 SE),兩個 baseline 都比較好;對打 +0.13 ± 0.14(沒有差別)。第 5 節推翻條件都沒觸發;雲端 vs call_station 變差的疑慮沒有重現(+0.48 vs +0.19)。
- **[確認] postdraw 沒有變好**:打到時的近均勻 21.9% → 22.9%,postdraw coverage 95.95%(e70 32k 99.64%)。
  **[可能原因]** 訓練時間主要花在 postdraw 節點，所以每次迭代快 3.5 倍 ≈ 每次迭代的 postdraw 拜訪少 3.5 倍;每小時的 postdraw 更新數差不多不變。predraw 和 draw 每次迭代的更新數固定，所以拿到完整的 3.5 倍。還沒用節點計數驗證。
- 同樣迭代數(對 e70 32k,它花 3.4 倍時間):對打 −1.08 ± 0.14,每一項都比較差。

下一步：繼續訓練到 64k(累計約 42,000 s,和 e70 16k 的 44,779 s 差不多),再評估，看 postdraw 是否跟著時間改善(`docs/PENDING_RUNS.md`)。

## 9. postdraw 為什麼沒變好(day78,雲端診斷)

`scripts/diagnose_postdraw_updates.py`:k = 0 和 k = 4 各訓練 1,500 s(fast sizing、simple、seed 42,兩個同時跑),再用平均策略打 5,000 局(seed 2027),對每個實際打到的決策讀它在訓練中被更新幾次。結果在 `experiments/draw_sampling/postdraw_diag/`。

| fast sizing, 25 min each | k = 0 | k = 4 |
|---|---|---|
| iterations | 3,500 | 18,900 (5.4×) |
| traverser postdraw visits / iteration | 142 | 20 (7.1× fewer) |
| regret updates / hour: predraw / draw / postdraw | 35.7k / 48.9k / **1,172k** | 200k / 296k / **903k** |
| average-strategy updates / hour, postdraw | 1,869k | 1,443k |
| played postdraw states: median regret / average updates | 5 / 10 | 4 / 7 |
| played postdraw states: never regret-updated | 8.8% | 10.3% |
| played near-uniform (exact): predraw / draw / postdraw | 14.2 / 38.6 / 28.4% | 4.0 / 12.8 / 20.6% |
| k = 4 postdraw traverser visits below a draw action kept with q < 1 | – | 89% |

- **[確認] 抽樣沒有讓 postdraw 更新變多，反而少了約 23%**(regret 和平均策略的更新都是)。predraw 每小時多 5.6 倍,draw 多 6.1 倍。
- **[確認] 原因**:一次迭代裡 postdraw 的工作幾乎都來自 traverser 在 draw 節點的展開：每展開一個換牌，就要把整棵 postdraw 子樹走一遍(k = 0 每次迭代 142 次 traverser 的 postdraw 拜訪)。抽樣只留約 4 / 32 個換牌，每次迭代的 postdraw 工作少約 7 倍，但每小時迭代數只多 5.4 倍。省下來的時間就是砍掉的 postdraw 工作，所以 postdraw 不可能變快。
- 實際打到的 postdraw 狀態，每小時拿到的更新略少(regret 中位數 5 → 4,平均策略 10 → 7)。
- **[假設，未測]** k = 4 的 postdraw 更新有 89% 帶 > 1 的重要性權重，雜訊較大，有效學習量可能比次數少 23% 還差一點。
- 結論:postdraw 現在只靠訓練時間進步，速度跟原本差不多。對筆電 64k(約 42,000 s,和 e70 16k 時間相近)的預測：postdraw 打到時的近均勻接近 e70 16k 的 18%,不會更低。
- 要讓 postdraw 也變快，必須讓「每一次 postdraw 子樹」變便宜或變得更有用，draw 抽樣本身做不到。

## 10. C1 筆電 64k(day78)

`hu_d5_full_bucket_s20_e70s_ds4` 從 32k 接著訓練到 64k:這一段 27,661 s(每次迭代 0.86 s,前半段 0.73 s),累計 51,180 s;1,602,603 info sets;最後存檔時 peak RSS 5.06 GB(訓練中約 3.1 GB)。

| | ds4 32k | **ds4 64k** | e70 16k | e70 32k |
|---|---|---|---|---|
| 累計時間 | 23,374 s | **51,180 s** | 44,779 s | 80,143 s |
| coverage | 97.03% | **98.53%** | 95.65% | 97.71% |
| postdraw coverage | 95.95% | **98.32%** | 98.75% | 99.64% |
| 打到時近均勻(pre / draw / post) | 5.2 / 13.5 / 22.9% | **3.1 / 7.9 / 11.8%** | 13.7 / 31.3 / 18.2% | 8.1 / 21.2 / 10.4% |
| SBR mean(座位 0 / 1) | 2.58(2.99 / 2.17) | **3.54(2.68 / 4.41)** | 3.01 | 1.77 |
| SBR lower bound | 1.26 | **2.24** | | |
| vs uniform / vs call_station | +2.11 / +0.48 | **+2.52 / +0.56** | +1.97 / +0.72 | +2.66 / +1.09 |
| 對打(ds4 64k 對) | +0.29 ± 0.14 | | +0.10 ± 0.14 | |
| Gates | FAIL Q3、Q6 | **FAIL Q3(postdraw 11.8%)、Q6** | | |

- **[確認] postdraw 有變好，而且比第 9 節的預測好：** 打到時近均勻 22.9 → 11.8%(預測約 18%),postdraw coverage 95.95 → 98.32%。第 9 節「postdraw 只靠時間進步、速度和原本差不多」的預測方向對，但幅度錯：e70 花 44,779 s 只到 18.2%。
- **[假設，未驗證]** 差別可能來自分布：predraw / draw 的策略變尖之後，實際打到的 postdraw 狀態集中在少數常見的公開節點上，這些節點拿到的更新比平均多。沒有用 `scripts/diagnose_postdraw_updates.py` 在 full sizing 上量過。
- 和 e70 16k(時間少約 13%):對打 +0.10 ± 0.14,沒有差別;coverage、predraw / draw / postdraw 近均勻都比較好。
- 和 ds4 32k:對打 +0.29 ± 0.14(2.0 SE,64k 較好),vs uniform +0.41(約 2.3 SE)。
- **[確認] SBR 反而變高:** 2.58 → 3.54,幾乎都在座位 1(2.17 → 4.41)。單次 SE 約 0.65,四次平均的差約 2 SE。和對打的方向相反。
  - **[推測]** grouped SBR 是下界，策略越不均勻、越確定，越容易被同一個粗分組的回應抓到;也可能只是雜訊(32k 座位 1 兩次是 1.38 / 2.96)。需要同一個 checkpoint 換 seed 重跑 SBR 才能分辨。
- 停止規則：continue(gates FAIL,里程碑太少)。

### 10.1 SBR 換 seed 重跑(day79,筆電)

同兩個 checkpoint,`--sections sbr --seed 2028`(`experiments/eval/sbr_reseed/`)。

| SBR(grouped, standard) | seed | 座位 0 runs | 座位 1 runs | 座位 0 / 1 平均 | mean over seats |
|---|---|---|---|---|---|
| ds4 32k | 2027 | 2.60, 3.38 | 1.38, 2.96 | 2.99 / 2.17 | 2.58 |
| ds4 32k | 2028 | 2.36, 2.52 | 4.10, 4.68 | 2.44 / 4.39 | 3.41 |
| ds4 64k | 2027 | 2.52, 2.84 | 4.11, 4.70 | 2.68 / 4.41 | 3.54 |
| ds4 64k | 2028 | 1.61, 2.55 | 3.15, 2.96 | 2.08 / 3.05 | 2.57 |
| **ds4 32k,兩個 seed 合併** | | | | 2.71 / 3.28 | **3.00** |
| **ds4 64k,兩個 seed 合併** | | | | 2.38 / 3.73 | **3.05** |

- **[確認] seed 2027 的 SBR 差距是雜訊：** 換 seed 後方向反過來(座位 1:64k 3.05、32k 4.39)。兩個 seed 合併(每個 checkpoint 每座位 4 次):64k 3.05、32k 3.00,沒有差別;座位 1 差 0.45,約 1 SE(單次 SE 約 0.65,4 次平均約 0.33)。
- **[確認] 同一個 checkpoint 換 seed,mean over seats 會差約 1 chip/deal**(64k:3.54 vs 2.57;32k:2.58 vs 3.41),但報告裡的「± se over repeats」只有 0.19–0.23。每座位只有 2 次 repeat,這個 SE 低估了真實的不確定性;比較兩個 checkpoint 的 SBR 應該用單次 validation SE(約 0.65)換算，差距小於約 1 chip/deal 都看不出來。
- 結論:64k 沒有比 32k 更容易被 exploit;對打(+0.29 ± 0.14)和 vs uniform 都顯示 64k 較好。

