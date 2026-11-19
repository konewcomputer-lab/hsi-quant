# Qoder R2 裁決（architect review，2026-11-19）

## 1) 獨立覆核（Qoder 亲自跑）

- `report/r2-free-search.json`：**7,398 attempts**，全部 ≥1 filter（即 ≥2 條件）✓；reading_a＝**1,569**、reading_b＝**1,828**，同報告吻合 ✓。
- 榜首 `bb_meanrev_long|S2|atr3.0|atr14pct_expanding_above_80,stoch14_state_oversold`：5 年 **+116.32%**、Sharpe 1.05、maxDD −15.29%、8 筆、n_ge10=3；逐筆證據齊（2022-10-25→2023-02-13 **+39.48%** 等）；headline slice **+50.02%**（2 筆、2 筆 ≥10%）✓。
- **pytest 87/87（exit 0）＋ ruff 全過，Qoder 重跑確認** ✓。
- Round-1 工件凍結聲明核對：m1–m5 報告/spec 零改動 ✓。

## 2) Errata 令（已發，唔准重跑搜索）

spec＋JSON 嘅用戶指令引用寫咗「如果**損**唔到」，用戶原文係「如果**搵**唔到」。verbatim 記錄必須準確 → r2_spec bump **v1.0.1**＋lock 重 hash＋tests/JSON metadata/r2-report §0 errata 同步；**搜索結果數字零改動**。

## 3) 結果裁決

1. **用戶三條準則被滿足數以千計次**（21–25% 任意組合達標、達標中位 +31%）——準則本身冇鑑別力，呢個係如實嘅統計事實，正正係 round-1 紀律（WF＋DSR＋FDR＋test-once）存在嘅理由。R2 嘅價值＝展示「任試」會搵到幾多嘢，同埋點解唔可以就咁信。
2. 榜首家族**經濟上可解讀**：高波動 regime（ATR% expanding >80 分位）＋Stoch 超賣買恐慌底、ATR3 闊 trail 食反彈——窗口內三次歷史大底（2022-10、2024-01、2025-04）全部食中。但 **8 筆、in-sample 挑選、同窗 optimise＝唔係 OOS edge**，唔准包裝。
3. **Round-1 結論維持：無可部署穩健策略。** 部署狀態零改變（shadow only，實盤未授權）。
4. 2021–26 窗口內**任何歷史 sub-slice 都已被本輪 free search 污染**——呢個家族唯一干净嘅 OOS＝**向前行嘅 shadow 紀錄（未來數據）**，或者新數據維度輪（m4_spec v1.1 per-bucket DSR 已預註冊）。

## 4) 待用戶決定

(a) 將榜首家族加入每日 shadow 信號觀察（shadow only，kill-switch 照舊）；(b) 新數據維度研究輪；(c) 到此為止。未得令唔准自行晉級任何 R2 候選。