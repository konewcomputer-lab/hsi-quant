# R2 交付報告：User-Authorized In-Sample 自由搜索（執行側 GLM 5.3）

依 R2 開工令（用戶直接指令 2026-11-19）。規格預註冊：`research/r2_spec.yaml` v1.0.0（sha256 鎖 `023b04ec…`），用戶原文逐字收錄，override 只限本輪。

## 0) 授權與邊界（如實記錄）

> 用戶原文：『如果搵唔到,就係你地去任意測試條件去試,要求1)至少要用2個條件 2)最近3-5年內數據任試 3)要至少成功2次,獲利幅度有10%以上』
>
> **Errata（2026-11-19，Qoder 跟進令）**：初稿誤將『搵』錄作『損』。已於 r2_spec（bump **v1.0.1**＋重新 sha256 鎖 `1f1a3fdf…`）及 `r2-free-search.json` metadata 同步更正；**搜索空間、準則與全部結果數字零改動，無重跑**。

- 本輪係 **user-authorized IN-SAMPLE free search**：窗口 2021-01-04..2026-11-18（1,445 交易日）任試，全部結果標 IN-SAMPLE／未經驗證。
- **Round-1 工件凍結**：m1–m5 報告／spec／lock／結論零改動；round-1 final evaluation 仍然係唯一嘅 OOS 紀錄；本輪用同一批近期數據係明示授權嘅 in-sample 用途。
- 實盤未授權；nightly ops／kill-switch 介面照舊。

## 1) 方法

- 空間：17 primary 入場 ×18 secondary 過濾（AND，**每候選 ≥2 條件**）× round-1 出場網格（fixed S1[3,5,10]/S2[20,60]/S3[120]/L[250]＋opposite＋ATR trail k∈{2,3}，cap＝桶最大值）；方向 intrinsic（long 1,473 達標、short 96）。
- Beam：width 12／深度 3（1–3 filters）——L1 5,814＋L2 816＋L3 768＝**7,398 attempts 全記錄**（`report/r2-free-search.json`）。
- 引擎：round-1 已修正版本（blended leg 調整尺度＋缺市日 ffill 平持；S1 t+1 開市、其餘收市；成本 0.1%／邊；short fee 2.5%）。
- 3 年 headline slice（2023-11-17..2026-11-17）併報喺 winner evidence。

## 2) 結果（兩個讀法都報）

| 準則 | 達標 | 佔比 |
| --- | ---: | ---: |
| (a) ≥2 筆各淨 ≥+10% | **1,569**／7,398 | 21% |
| (b) 窗口總回報 ≥+10% | **1,828**／7,398 | 25%（達標者總回報中位數 +31%；最差 maxDD −61%） |

**榜首家族**（`report/r2-winners.md` 有逐筆證據）：`bb_meanrev_long`＋高波動 gate（ATR% expanding>80分位）＋Stoch 超賣，ATR3 trail——5 年 **+116.3%**、8 筆、3 筆 ≥+10%（2022-10-25→2023-02 +39.5%、2024-01-23→05 +20.0%、2025-04-08→08 +25.0%＝窗口內三次歷史大底全部食中）；headline slice +50.0%。Short 側最佳：`ma10_20_cross_down`＋價格<MA200，fixed60，+78.6%（9 筆、3 筆 ≥+10%）。Top-15 經去重後**獨立 filter-set 家族得 6 個**，全部集中於「高波動買恐慌底」。

## 3) 如實判讀（唔包裝）

1. **準則無鑑別力**：自由搜索下 21–25% 嘅任意組合「達標」、達標者中位數 +31%——用戶三條準則被滿足數以千計次，呢個正正係 round-1 紀律（WF＋DSR＋FDR＋test-once）存在嘅原因。
2. 榜首家族**經濟上可解讀**（高波動 regime 買恐慌底、闊 trail 食反彈）而且連 headline slice 都企得住（+50%）——但 8 筆樣本、in-sample 挑選、同窗 optimise，**唔係 OOS edge**；如要晉級必須未來一輪 fresh-split OOS＋per-bucket DSR（m4_spec v1.1 已預註冊路徑）。
3. Round-1 結論維持不變：**無可部署穩健策略**。本輪冇任何行為改變部署狀態（shadow only）。

## 4) 交付與測試

- `report/r2-free-search.json`（7,398 attempts＋winner evidence 逐筆）、`report/r2-winners.md`（達標卡＋IN-SAMPLE 標註＋去重聲明）、`research/r2_spec.yaml`+lock、`ops/run_r2.py`。
- `tests/test_r2.py`（spec 鎖＋用戶原文斷言＋trades_meeting 單元＋artifact 約束：每 attempt ≥1 filter、winner 逐筆證據齊）；全套 pytest 87/87 綠、ruff 全過。

完成後 idle，等 Qoder review。
