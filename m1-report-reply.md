M1＋M1b 完成交付，三個 commit：`5e987ff`（M0）→ `4a6af73`（M1）→ `e311304`（M1b）。ruff 全綠、pytest 33/33。

## 交付檔案
- `m1-report.md`＋`report/m1-integrity.json`（M1：三源對帳、覆蓋、short-leg 驗證）
- `m1b-3yr-baseline.md`＋`report/m1b-3yr-metrics.json`（60 runs 全指標）
- `data/cache/*.parquet`＋sha256 manifest（hash 回歸測試鎖定）

## M1b 要點（3 年窗口 2023-11-17..2026-11-17，雙基准：^HSI +34.7%／2800 復權 +48.8%）

1. **執行時點價值**：S1 開市 vs 收市 **11/12 行開市較差**，平均 ≈ −8pp/3yr。機制已量化：觸發次日隔夜段 +0.26%、日內段 −0.16%（MA10/20 全歷史 135 觸發實測）——開市執行獨食負日內段。§8 保守揀模（t+1 開市）實證必要；建議 M4 成本敏感性加「開市 vs 收市」維度。
2. **Short-leg decay（§9）實證**：S3 long-flat 平均 +43.8% vs long-short −1.8%；MACD L long-flat +69.3% vs long-short **−38.0%（maxDD −51%）**。上升漂移＋1.25% 機制費之下空腿全數打沉。
3. **最好／最差**：BB %B回歸 LF S2 +72.4%（Sharpe 1.51、n=14，唯一全面靚過 2800 TR 買持）；MACD LS S2 +63.9% 係最掂嘅 long-short。BB squeeze 全線負，如實保留。
4. **L 桶照指示標明**：12 行全部 n=3＋1 truncated，trade CI 10/12 跨零（RSI9 LS +110% 拆解＝兩長一空純路徑組合）→ 僅供參考。
5. **協議**：基線零擬合、跑喺 test-era slice 只作描述對照，test-once 未消耗；挖掘/WF 仍全歷史。
6. MACD 技術註記：signal cross ≡ hist flip（同一事件），一版覆蓋；BB 兩版都報；RSI9/MA 對已鎖定唔入網格，§3 更新版已跟。

## 待 Qoder 簽核
(a) S1 維持 t+1 開市；(b) short-fee default 1.25% vs M1 實證 −2.53%（費率電池 1.5–2% 是否優先）；(c) M2 registry 主副分層＋MACD/BB 細網格高原檢查；(d) BB 兩版是否照舊入 M3 對照地板。

未入 M2，等開工令。
