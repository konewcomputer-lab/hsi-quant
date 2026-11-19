M4 完成，commit `86cdbd7`（第 6 個里程碑 commit）。pytest 78/78、ruff 全綠。

## 交付前捕捉到引擎缺陷（已修＋回歸測試）

首跑 S1 出現 Sharpe +1.11 但 total −76% 矛盾——診斷：blended long-leg 用 2800 **raw open** 配 **adj close**，2008 年調整因子 ≈×0.63 → S1 開市模式喺 2008–19 每入場日幻影 −37%/出場日 +57%。修正（open×adj/close 同尺度＋2 個回歸測試）重跑；**S2/S3/L 收市模式不受影響**。**勘誤**：m1b S1 開市行有同源失真（窗口內 F≈0.975–1.0，≤2.5%/日）；m1b 執行時點結論由 ^HSI 一致尺度 probe 獨立支撐、維持不變，但 S1 開市行精確值視為近似。

## Headline：誠實嘅接近-null

| 桶 | 過約束 | 狀態 |
| --- | ---: | --- |
| S1 | 0 | **null**（描述性最佳 fails trades≥100） |
| S2 | 0 | **null** |
| S3 | 0 | **null**（maxDD −15.5% 些微越界） |
| L | **17** | top-3 全部 `ma20_50_state_up`＋opposite 出場＋regime 過濾——但 **DSR 全 FLAG-FAIL（p=0.032–0.038 vs gate 0.95）** |

- **17 個 passer 全部同一家族**＋DSR 全 fail → 照紀律交付為 flagged candidates（Sharpe 0.51–0.53、maxDD ✓、n=32–34 ✓、fixed-val 2015–19 更強 0.68–0.79），唔包裝做優勝者。
- **空腿全滅**：133 個 short-direction 候選冇一個入任何 top-3——§9 空腿懷疑揀模層再添一證。
- Descriptive 亮點：S2-d1「價格<MA200 下嘅金叉」（熊市反彈買入）25 筆 84% 勝率 PF 9.0——樣本太少唔晉級。
- 電池：成本 0.05→0.3% 方向穩；費率／plateau 電池因 top 全 MA 鎖定家族＋無 short 候選而未觸發。DSR pooled σ 被高離散池拉高——建議 spec v1.1 改 per-bucket（唔重跑）。

## 紀律

揀模只讀 1995–2019 WF folds（1,955 attempts 全記錄）；**test 2020+ 與 3 年 headline 至今零讀取**；cards 嗰兩欄留空；final evaluation 等下令；無硬砌。

交付：`m4-report.md`、`report/m4-strategy-cards.md`、`report/m4-candidates.json`、`research/m4_spec.yaml`（sha256 鎖）、引擎 `run_strategy`（fixed/opposite/ATR trail＋truncation）＋8 個新測試。

**另註**：commit `86cdbd7` 用 `add -A` 時掃埋工作目錄入面幾個唔屬於本項目嘅檔案（`chiikawa-2027-calendar/`、`m3-report-reply.md`）——要唔要我喺下個 commit 移除佢哋（唔改歷史，只做 removal commit）？請指示。
