# R2c 交付報告（v1.1.0 最終令）：R2 達標宇宙 3 年一致性複測＋有效策略排名榜

依 Qoder R2c 最終令（用戶 MC 確認，覆蓋前兩令）。規格：`research/r2c_spec.yaml` **v1.1.0**（sha256 鎖 `23228d5c…`）。

> **Label：IN-SAMPLE CONSISTENCY CHECK——3 年 slice 係 R2 五年搜索窗口嘅子集，唔係 OOS。**
> 一切通過都唔准包裝做 edge；實盤未授權。**等用戶逐個揀——唔准自動實作。**

## 0) 用戶 MC 原文

> 『當有3筆交易都賺10%而冇違反(即用相同策略輸錢>15%/次數更多)即叫有效的策略,交易成功次數越多越好』
> 『你報俾我逐個揀』
> 『Shadow模擬追蹤』

## 1) 修訂執行

| 項 | v1.0.0（已推翻） | v1.1.0（當前） |
| --- | --- | --- |
| gate | tier3（5y✓ AND 3y≥3筆各≥10%） | **新三合一 gate**：(i)≥3筆各淨≥+10%；(ii)冇單筆虧損<−15%；(iii)贏≥蝕 |
| 實作 | 自動起 shadow track | **取消——等用戶逐個揀** |
| daily_signal | 雙 track（R3＋R2c） | **回復 R3-only** |
| r2c-shadow-config.json | 存在（3 候選） | **已移除** |
| R3 universe/log/spec | — | **零改動** |

## 2) 編碼披露（寫入 spec 待用戶確認）

- 『輸錢>15%』＝**單筆虧損>15%**（gate 用單筆讀法）；另報 maxDD 欄＋maxDD≤15% 替代讀法（兩口徑都報）。
- 『次數更多』＝**蝕錢筆數>贏錢筆數**（gate 要求 wins ≥ losses）。

## 3) 結果（union 2,361→新 gate 78 個有效）

| 準則 | 達標 | 註 |
| --- | ---: | --- |
| **新 gate 全部三條** | **78** | 3.3% of union |
| ≥4 筆各淨≥+10% | **9** | 0.4% of union |
| maxDD≤15% 替代讀法 | 1,622 | 參考欄（gate 用單筆讀法） |
| 舊 both_ok（5y AND 3y 同準則） | 1,899 | 參考欄 |
| 舊 tier3 | 192 | 參考欄 |

## 4) 有效策略排名榜（去重 entry＋frozenset(filters)，n_ge10 多→少，同數按 3y 總回報）

| # | 策略 | n≥10% | 3y 總 | 最大單筆蝕 | 贏/蝕 | maxDD | ≥4檔 | maxDD≤15%替代 |
| --- | --- | ---: | ---: | ---: | ---: | ---: | :---: | :---: |
| **1** | `bb_meanrev_long｜S2｜fixed60｜CCI20<-100` | **4** | **+94.3%** | **−3.5%** | 7/2 | −14.8% | ✓ | ✓ |
| 2 | `bb_meanrev_long｜S2｜fixed60｜Donchian20下破` | 4 | +94.3% | −3.5% | 7/2 | −14.8% | ✓ | ✓ |
| 3 | `bb_meanrev_long｜S2｜fixed60｜CCI+Donchian` | 4 | +94.3% | −3.5% | 7/2 | −14.8% | ✓ | ✓ |
| 4 | `bb_meanrev_long｜S2｜fixed60｜WR14超賣` | 4 | +93.1% | −3.5% | 7/2 | −14.8% | ✓ | ✓ |
| 5-6 | 同上＋CCI/Donchian/WR 組合 | 4 | +93.1% | −3.5% | 7/2 | −14.8% | ✓ | ✓ |
| 7-10 | `bb_meanrev_long｜S1｜ATR3｜Stoch超賣`（±CCI/WR/Donchian） | 3 | +75.3% | −5.2% | 5/5 | −14.9% | — | ✓ |
| **11** | `ma10_20_state_up｜S3｜fixed120｜Stoch超賣` | 3 | **+71.4%** | **−3.8%** | **4/1** | −17.5% | — | ✗ |
| 12 | `ma10_20_state_up｜S2｜fixed60｜EMA10/30死叉` | 3 | +69.0% | −2.8% | 5/2 | −16.6% | — | ✗ |
| 13 | `ma10_20_state_up｜S3｜fixed120｜EMA10/30金叉` | 3 | +67.1% | −5.4% | 4/1 | −17.4% | — | ✗ |
| 14 | `bb_meanrev_long｜S1｜ATR3｜價格<MA200` | 3 | +66.4% | −5.4% | 5/3 | −12.6% | — | ✓ |
| 15 | `macd_state_up｜S3｜fixed120｜EMA金叉` | 3 | +65.1% | −5.4% | 3/2 | −17.4% | — | ✗ |
| 16-18 | `bb_meanrev_long｜S2｜fixed60｜CCI/Donchian/WR＋價<MA200` | 3 | +61.7% | −5.7% | 4/3 | −12.8% | — | ✓ |
| 19 | `bb_meanrev_long｜S1｜ATR3｜Stoch超賣＋價<MA200` | 3 | +60.1% | −5.2% | 4/3 | −12.6% | — | ✓ |
| 20 | `rsi9_state_below_30｜S1｜ATR3｜CCI<-100` | 3 | +54.8% | −3.7% | 6/6 | −15.0% | — | ✓ |

**≥4 檔（9 個）**全部係 bb_meanrev_long｜S2/60 日 filter 變體（CCI/Donchian/WR 各排列）。3 筆檔入面 #11 `ma10_20_state_up` 係唯一非 bb 家族入 top-20 嘅（趨勢＋超賣確認，勝率 4/1 極靚但 maxDD −17.5% 觸發替代讀法不過——gate 用單筆所以佢有效）。

## 5) 等用戶揀選

**呢 78 個有效策略而家係候選名單——等你逐個揀。**

- 完整排名＋逐筆證據（入場/出場日期＋淨回報）：`report/r2c-3yr-consistency.json`
- 揀選後：另令實作 Shadow 追蹤（獨立 config＋log，唔碰 R3 universe）
- **冇自動實作任何嘢**：daily_signal 已回復 R3-only；`r2c-shadow-config.json` 已移除
- **實盤未授權**

## 6) 測試

pytest 全綠、ruff 全過（見 commit）。R3 shadow universe／shadow-log／r3_spec lock 零改動（測試斷言）。
