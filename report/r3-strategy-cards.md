# R3 Strategy Cards（狀態＝SHADOW-PENDING，唔准晉級）

依 r3_spec v1.0.0 揀模：**WF validation 1995–2019 ONLY**（2,738 attempts 全記錄 `report/r3-candidates.json`）。
**2020+ 歷史數據零讀取**（硬禁生效；每張卡 provenance 字段可查證）。
**一切候選只賺 forward shadow 資格**——shadow 起始日＝Qoder 簽核本揀模後下一個交易日（另令）；最少 12 個月、S≥30/L≥10 交易先可裁決；kill-switch 照 m5_spec；**DSR gate 0.95（per-bucket，首次啟用）全數 FAIL（p=0.228–0.362）**。

## 揀模總覽

| 桶×模式 | 過約束 | 揀出 | 狀態 |
| --- | ---: | --- | --- |
| S1（兩模式） | 0 | 描述性 top-3 | **null**（fails trades≥100） |
| S2（兩模式） | 0 | 描述性 top-3 | **null** |
| S3（兩模式） | 0 | 描述性 top-3 | **null** |
| L（兩模式） | **39** | top-3 | **SHADOW-PENDING**＋DSR-FAIL flag（p=0.228） |

Long-short 名單＝long-flat 名單（冇 short 候選入任何 top-3——連續第三輪空腿零晉級）。

## L 桶 top-3（同一 filter-set 嘅排列去重後其實係同一策略）

### L-1 `ma20_50_state_up + {N225 隔夜跌, WR14 超買, HSCE/HSI 相對強弱上}`｜opposite 出場
- **跨市場 gates 首次入選**：日經隔夜跌（亞洲 risk-off 後 HSI 相對抗跌嘅 trend 環境）＋國企對恒指相對強（內地資金主導 regime）。
- WF val（1995–2019，25 folds）：Sharpe **+0.626**、total +?（見 JSON）、maxDD **−23.9%**（<25% ✓）、n=**43**（≥30 ✓）、PF 3.45
- **per-bucket DSR p=0.228 → FLAG-FAIL**（gate 0.95；N=2,738）
- 狀態：**SHADOW-PENDING**——等 Qoder 簽核後 forward shadow 起始另令；shadow 期 <12 個月或 S/L 交易數未達標之前，任何裁決無效。

### L-2/L-3 ＝ L-1 同 filter-set 嘅次序排列（指標完全相同）——去重後 L 桶獨立 (entry, filter-set) 有 27 個，全部集中 `ma20_50_state_up`（31/39）＋`ma20_50_cross_up`（7）＋`bb_squeeze_long`（1）。

## 其他桶描述性最佳（唔晉級，僅供 Qoder 參考）

| 桶 | 最佳描述性候選 | WF Sharpe | maxDD | n | 失敗約束 |
| --- | --- | ---: | ---: | ---: | --- |
| S1 | `macd_state_up＋{低ATR20分位, N225隔夜跌, US隔夜升}`｜opposite | +0.694 | −7.2% | 33 | trades<100 |
| S2 | `ma20_50_cross_up＋{價格<MA200}`｜fixed20（R1 同款） | +0.776 | −11.3% | 25 | trades<100 |
| S3 | `ma10_20_state_up＋{低波動200, WR超賣, DXY動量上}`｜fixed120 | +0.751 | −21.3% | 17 | maxdd+trades |

## 新數據維度使用情況（可行性→實戰驗證）

- **8 個 v3 filters 全部被 beam 採用過**（attempts 中出現次數：n225 751、hsce 307、vix 215、tnx 119、dxy 96、us_overnight 升/跌 在 S1/L top 名單）——跨市場 regime 資訊確實參與咗揀模。
- **新 primary `gap_down_reclaim_long`**：66 attempts、best Sharpe +0.495（L/fixed250＋低VIX＋低波動，total +121%、dd −18.5%、**n=6**）——恐慌跳空事件太稀疏，過唔到交易數門檻；家族記錄在案，唔晉級。

## 風險標註（全卡通用）

1. **DSR 全 FAIL**：即使 per-bucket σ（v1.1 路徑）已比 R1 pooled σ 寬鬆，L top 嘅 p 仍只有 0.228——2,738 次嘗試下 +0.626 Sharpe 依然唔夠突出；同時 WF 年份係 R1 用過嘅（cross-round reuse 已披露），揀模優勢可能再誇大。
2. R1/R3 一致信號：`ma20_50_state_up` 趨勢家族連續兩輪係唯一過約束家族——**可能係真實結構，亦可能係同一批 folds 嘅家族運氣**；forward shadow 係唯一能夠分開兩者嘅裁決。
3. **冇任何卡獲部署狀態**；實盤未授權；kill-switch 照 m5_spec（5 連蝕／maxDD×1.5／data gate）。
