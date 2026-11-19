# M4 交付報告：beam search＋walk-forward 揀模（執行側 GLM 5.3）

依 M4 開工令。規格預註冊：`research/m4_spec.yaml` v1.0.0（sha256 鎖 `0a9b0aee…`）。**test 2020+ 與 3 年 headline slice 全程零讀取**；single final evaluation run 留待下令。

## 0) 交付前捕捉到嘅引擎缺陷（如實申報＋勘誤）

首跑 S1（開市模式）出現 Sharpe +1.11 但 total −76% 嘅矛盾——診斷證實：blended long-leg 用咗 2800 **raw open** 配 **adjusted close**，Yahoo 調整因子 2008 年 ≈×0.63 → 2008–19 每個 S1 入場日幻影 −37%、出場日 +57%，日度序列全毀（交易層面近互相抵銷、總回報主要係 874×0.2% 成本拖曳）。**修正**：開市價按日縮放至調整後尺度（open×adj/close，`build_blended_long_leg`）＋兩個回歸測試（真實 cache 尺度斷言＋合成 intraday ratio 保持）。重跑後 S1 數字回復正常；**S2/S3/L 收市模式只讀 adj close，完全不受影響**。
**勘誤（m1b）**：同源失真存在於 m1b S1 開市行——但 m1b 窗口內 F≈0.975–1.0，幅度 ≤2.5%/日且窗口尾部歸零，S1 總數±20% 內被吸收；m1b 嘅「開市 vs 收市 ~10pp 差」結論中，方向由 ^HSI open/close 一致尺度嘅機制 probe（隔夜 +0.26%／日內 −0.16%）獨立支撐，**結論維持**，惟 m1b S1 開市行嘅精確數值視為近似。S2/S3/L 行不受影響。

## 1) 搜索與揀模口徑（全部預註冊）

- 空間：primary 17 入場（cross＝事件、state＝狀態日再入場，語義有別）×secondary 18 過濾（AND，0–3 個）×出場（fixed：S1[3,5,10]/S2[20,60]/S3[120]/L[250]；opposite：配對反向觸發＋cap；ATR trail：k∈{2,3}＋cap）；beam width 8、深度 4。
- **總嘗試數＝1,955**（全部記錄入 `report/m4-candidates.json`，DSR N=1,955）。
- WF：25 個 val fold（**1995–2019**，每 fold 入場限該年、fold 末截斷→任何 validation 指標讀唔過 2019-12-31）、train 5y＋purge 250 日（無擬合參數，purge 照協議執行）；fixed-val 2015–19 併報。
- 約束：maxDD S<15%/L<25%、交易數 S≥100/L≥30（validation 口徑）；揀模 metric＝WF val Sharpe。
- 電池（top-3）：成本 0.05–0.3%／費率三 anchors／S1 開市vs收市／plateau（MACD/BB 網格；MA 家族鎖定無網格）。

## 2) Headline 結果：誠實嘅接近-null

| 桶×模式 | 過約束 | 揀出 | 狀態 |
| --- | ---: | --- | --- |
| S1（兩模式） | **0** | 描述性 top-3 | **null**（fails trades≥100） |
| S2（兩模式） | **0** | 描述性 top-3 | **null** |
| S3（兩模式） | **0** | 描述性 top-3 | **null**（maxdd −15.5% 些微越界＋樣本） |
| L（兩模式） | **17** | top-3 | 過約束但 **DSR 全 FLAG-FAIL（p=0.032–0.038 vs gate 0.95）** |

- **L 桶唯一家族**：`ma20_50_state_up`＋opposite 出場＋regime 過濾（ADX>25+價格>MA200／低波動百分位／+MA200 斜率）。WF val：Sharpe 0.51–0.53、total +170~+284%、maxDD 19.5–21.9% ✓、n=32–34 ✓、PF 3.3–3.8；fixed-val 2015–19 仲好（Sharpe 0.68–0.79）。
- **17 個 passer 全部同一家族**＋DSR 全 fail——最誠實解讀：**可能係 1,955 次嘗試下嘅選擇效應**。照預註冊紀律交付為 flagged candidates（strategy cards 有 DSR 標註），唔包裝做勝利者。
- **空腿全滅**：133 個 short-direction 候選冇一個入任何桶嘅 top-3——§9「short decay 食 edge」喺揀模層面再添一證。
- Descriptive 亮點（唔晉級）：S2-d1「價格<MA200 下嘅 MA20/50 金叉」（熊市反彈買入）25 筆、勝率 84%、PF 9.0——形態最有趣但樣本太少。
- DSR 方法註記：pooled σ_daily=0.0163 被 S1 高離散嘗試池拉高 → e_max 保守偏嚴；建議 spec v1.1 改 per-bucket pool（**建議而已，唔重跑**——結果差都如實報）。

## 3) 電池結果摘要（top-3，全部 validation 口徑）

- 成本：L top-1 由 0.05%→0.3% Sharpe 0.54→0.48，**方向穩**；全部描述性 best 同號存活。
- 費率 anchors：無 short 候選入 top-3 → 電池未觸發（long 冇費率）。
- 執行（S1 開市vs收市）：S1 冇 passing 候選；描述性 S1 全部以開市模式為準（保守口徑）。
- Plateau：top 候選全部 MA 鎖定家族（用戶鎖定無網格，設計如此）；MACD/BB 冇入任何 top-3 → 網格電池未觸發。

## 4) 紀律聲明

- 揀模只讀 1995–2019 validation；**test-once 協議仍未消耗**（2020+ 零讀取，m4-candidates.json 可查證 fold 年份）。
- 單次 final evaluation（test 2020+ ＋ 3 年 headline slice）**未跑**，等 Qoder 下令。
- 無硬砌：S1/S2/S3 交 null＋descriptive best（照開工令 point 4）；L 交 flagged top-3。
- m1b 觀察（MA20/50 於 2023–26 表現好）與 L 家族方向一致＝描述性 corroboration，唔構成入圍理由。

## 5) 交付與測試

- `report/m4-candidates.json`（1,955 attempts 全記錄＋選出＋電池＋DSR）、`report/m4-strategy-cards.md`（headline／test 欄**留空**）、`research/m4_spec.yaml`+lock、`research/walk_forward.py`、`backtest/engine.py`（新增 `run_strategy`：fixed／opposite／ATR trail＋truncation＋交易記錄）、`ops/run_m4.py`。
- 新增測試 8 項（引擎等價、opposite／ATR／cap 手算、fold、DSR、**blended-leg 尺度回歸×2**）；pytest **78/78 綠**、ruff 全過。
- **未入 M5；唔准跑 final test evaluation。**
