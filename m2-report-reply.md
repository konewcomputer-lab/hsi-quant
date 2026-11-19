M2 完成，commit `5c74826`（第 4 個里程碑 commit）。pytest 58/58、ruff 全綠。

## Ruling D 執行結果（M3 前完成）：1989-06-05 判定壞點

- **歷史記錄相反**：NYT 1989-06-05 當日報導 HSI 收市 2,265（**−15.3%**），日內低位 2,086（−22%）；官方十大單日升幅最大＝1997-10-29 +18.82%，1989-06-05 唔在榜。
- **Cache 值 2,093.6（−21.75%）**＝日內低位，唔係官方收市 → Yahoo 疑似將 panic low 當收市。現代年代（2013 後有 sina 對帳）cache 同官方榜完全一致，問題只集中單一源早期。
- 照 ruling D 預定協議處置：**flag＋剔除敏感性，唔手改價格**，鎖入 registry `data_gates.manual_flags`；另補勘誤——m1-report 當時寫「+21.75%」符號錯（top10 表係 abs 值）。

## M2 交付

| 項目 | 內容 |
| --- | --- |
| `features/registry.yaml` v2.0.0 | sha256 鎖（`registry.lock.json`＋測試強制）；**主 17 條／副 18 條**分層；RSI9＋MA 對 locked=true **永不入網格**（斷言）；MACD/BB 細網格高原檢查（各 5 鄰參數含默認） |
| data_gates（ruling C 而家鎖死） | >50bp 對帳 gate→用二源收市＋`gate-log.jsonl` 逐行紀錄、no_silent_drop；known_flags 2015-01-02/2023-08-25；manual_flags 1989-06-05 |
| cost_assumptions（v1.2） | 三 anchors 1.0%/2.5%/3.0%＋敏感性 0.5–3.0%（含 anchors，代碼↔YAML 一致性測試）；`FEE_M1_SNAPSHOT=1.25%` 釘死令 M1 報告保持可複現；m1b 快照差異 ≈+0.25%/yr×短倉曝光 已披露、唔重跑 |
| features 層 | 指標原語搬去 `features/indicators.py`（backtest/ 變 shim，m1b 零改動）；32 kind dispatcher；warm-up 硬剪；regime **expanding-only**（vol 百分位 warmup 420 日） |
| 測試 | no-lookahead 電池：**35 條條件×（未來 mutate＋未來 shuffle）→過去信號不變**；35 條全部喺真實 cache buildable；已知答案 12 式 |

## 下一步（未入 M3）

M3 開工令需要時我會照 v1.2 執行：horizon 網格 [3,5,10,20,60,120,250]、短 horizon NW、**長 horizon 非重疊＋有效 N＋FDR**、1989-06-05 排除＋敏感性、gate log 落實、全歷史窗口。另建議 Qoder 同步 plan-v1.md §9 費率段（v1.2 anchors）保持 plan/registry 一致。
