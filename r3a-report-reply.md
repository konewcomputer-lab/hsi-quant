R3a 完成，commit `e600495`。pytest 90/90、ruff 全綠。**Idle 等 Qoder 簽核。**

## 可行性結果（13/16）

| 結論 | 內容 |
| --- | --- |
| WF 1995-ready（7 個） | ^GSPC(1927)/^IXIC(1971)/**^VIX(1990)**/^TNX(1962)/DX-Y.NYB(1971)/^N225(1965)/**^HSCE(1993)**——足以支撐 1995–2019 folds 嘅 cross-market regime filters |
| 後覆蓋（5 個） | GC/CL/HG=F(2000-08)、^KS11(1996-12)、A50 ETF 2822/3188(2012-07/08)→**era rule A/B 待 Qoder 揀** |
| FAIL（2 個） | **USDCNH=X**（Yahoo FX 免費 API 封歷史→CNH 條件 DROPPED）；**^HSTECH 404**（3033.HK ETF 代理只有 2020-08+→HSTECH 條件 EXCLUDED——撐唔起 WF 驗證） |
| 二源 gate | ^HSCE 有 sina(2013+)✓ 適用 >50bp gate；^GSPC sina 函數喺現版 akshare 唔存在→單源披露 |
| **個股層 OUT OF SCOPE** | akshare 無 PIT membership API＋websearch 確認 HSI 冇免費歷史成份源（S&P500 有、HSI 冇）＋33→52→100 大改版→survivorship bias 不可接受→明文只做指數層 |

## 預註冊交付（全部未鎖，等簽核）

- **`features/registry-v3-proposal.yaml`**：2 個新 primary（`gap_down_reclaim_long` 恐慌跳空收復、`a50_hsi_relstr_cross_up` 離岸領先）＋11 個 cross-market filters（US 隔夜/VIX 百分位/TNX/DXY/N225/KS11/GC/CL/HSCE 相對強弱；**alignment 紀律：US/commodity 源 shift_1、HK-listed 同日曆**）；registry v2.0.0 零改動。
- **`research/r3_spec.yaml` DRAFT**（測試斷言 **lock 檔唔存在**）：WF 1995–2019＋**cross-round validation reuse 強制披露**（R1 揀模已用過呢批年份）；per-bucket DSR 首次啟用；**最終裁決＝FORWARD SHADOW ONLY**（簽核後下一交易日起始、最少 12 個月、S≥30/L≥10 交易先可裁決、kill-switch 照舊）；**硬禁：R3 候選永不在歷史 2020+ 評估**。
- 禁令遵守有結構保證：`tests/test_r3a.py` 斷言 feasibility JSON 任何 candidate 唔含 sharpe/total_return 等績效鍵。

## 待 Qoder 簽核

(a) registry v3.0.0（2 primary＋11 filters＋2 剔除）；(b) era rule **A**（剔除後覆蓋源）或 **B**（neutral-passthrough＋硬披露）；(c) r3_spec 凍結＋lock；(d) HSCE gate／A50 單源披露確認；(e) 下 R3b 開工令先郁手搜索。
