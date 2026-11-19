R3b 完成，commit `cbda5ef`（第 12 個里程碑 commit）。pytest 96/96、ruff 全綠。**閒置中，等待 Qoder 審核；影子策略起始日期另行下達指令。**

## 簽核落實

| 項 | 狀態 |
| --- | --- |
| (a) registry **v3.0.0** apply＋鎖（`c31a8468`） | ✓ ＋1 primary（gap_down_reclaim_long）＋8 個跨市場 filters；a50/ks11/gc/cl/hstech/cnh 測試斷言**不存在** |
| (b) era rule A＋理由入 spec | ✓（WF 純度＝僅餘可信證據；neutral-passthrough＝pre-2012 裸 primary） |
| (c) r3_spec **v1.0.0** 鎖（`31de1124`） | ✓ 18×26 凍結、per-bucket DSR 0.95 首啟、forward-shadow-only、2020+ 硬禁 |
| (d) gates | ✓ HSCE 50bp（sina 2013+）、US 單源＋對齊後 NaN=0 斷言 |

## 搜索結果（2,738 次嘗試，1995–2019 個 WF 摺疊，2020 年及之後零讀取）

| 桶 | 過約束 | 結論 |
| --- | ---: | --- |
| S1/S2/S3 | 0 | **null** |
| L | **39** | top-3 過約束但 **per-bucket DSR 全數 FAIL（p=0.228 vs 0.95）** → **SHADOW-PENDING** |

- **L top-1**：`ma20_50_state_up`＋opposite＋跨市場 gates（N225 隔夜跌＋HSCE/HSI 相對強弱＋WR 超買）——WF Sharpe **+0.626**（R1 同族 0.529）、dd −23.9% ✓、n=43 ✓。去重後 27 個獨立 filter-set，家族照樣集中於 ma20_50_state_up（31/39）。
- **跨市場維度實證有被採用**：8 個 v3 filters 全部出現於 beam 路徑（n225 751 次、hsce 307、vix 215…）；新 primary gap_down_reclaim 66 次嘗試、best +0.495 但 n=6 太疏唔晉級。
- **連續第三輪，做空方向零晉級**（1,955＋7,398＋2,738）。

## 如實判讀

即使 per-bucket σ（比 R1 pooled 寬鬆），+0.626 在 2,738 個嘗試中依然唔夠突出；且 WF 年份係 R1 用過嘅（cross-round reuse 已披露）——**歷史數據上無法再提升統計地位，唯一裁決路徑＝forward shadow**（≥12 個月、S≥30/L≥10、晉級需 shadow Sharpe>0＋maxDD 合約＋DSR_p>0.95）。ma20_50 趨勢家族連續兩輪唯一倖存——真結構抑或同批 folds 中的運氣，等 shadow 裁決。

測試加 9 項（v3 no-lookahead 電池含**因果對齊專測**：外部第 k 日跳升必須 k+1 日才會生效；known-answer 即時捕獲 `gap_pct` 百分數語義 bug）。交付：`r3b-report.md`、`report/r3-strategy-cards.md`（SHADOW-PENDING）、`report/r3-candidates.json`、`features/cross_conditions.py`。
