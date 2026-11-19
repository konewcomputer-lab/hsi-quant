# M4 Strategy Cards 草稿（v1.0）

依 m4_spec v1.0.0 揀模（**只用 1995–2019 WF validation folds**）。
**3 年 headline 欄同 test 欄一律留空**——單次 final evaluation run 留待 Qoder 下令先讀（2020+ 窗口至今未被任何迭代讀過）。
機讀版：`report/m4-candidates.json`（1,955 attempts＋全部 battery）。

## 揀模結果總覽

| 桶×模式 | 過約束 | 狀態 |
| --- | --- | --- |
| S1 long-flat／long-short | 0 | **null**（描述性最佳見下，全部 fails trades≥100） |
| S2 long-flat／long-short | 0 | **null** |
| S3 long-flat／long-short | 0 | **null** |
| L long-flat／long-short | 17 | top-3 全部同一家族，**DSR 全部 flag-fail（0.032–0.038 vs gate 0.95）** |

Long-short 名單與 long-flat 完全相同：**1,955 個候選中 133 個 short-direction 樣本冇一個入到任何 top-3**——空腿全滅（§9 懷疑再添一證，如實報告）。

---

## L 桶（唯一過約束；全部 DSR-flagged，唔係優勝者，係「最有嫌疑嘅倖存者」）

### L-1 `ma20_50_state_up | opposite | adx14_state_above_25 + price_above_ma200`
- 語義：MA20>MA50 趨勢狀態入場（持倉中跳過新觸發）；死叉出場（cap 250日）；過濾＝ADX14>25 ＋ 價格>MA200
- 執行：t 收市信號→t+1 收市；long leg 2800 復權（2008 前 ^HSI 代理）；成本 0.1%／邊；費率 WF default 2.5%（long 冇費率影響）
- WF val（1995–2019，25 folds）：Sharpe **+0.529**、total **+284%**、maxDD **−19.5%**（<25% ✓）、n=34（≥30 ✓）、win 58.8%、PF 3.78、曝光 35.4%
- fixed-val 2015–19：Sharpe +0.677、total +29.9%、maxDD −11.1%、n=5
- 成本電池：0.05%→0.54／0.15%→0.52／0.2%→0.50／0.3%→0.48（方向穩）
- Plateau：MA 對用戶鎖定，無網格（設計如此）
- **DSR p=0.038（gate 0.95 → FLAG-FAIL：1,955 次嘗試下唔夠突出）**
- 3 年 headline：**［留空待 final evaluation］**；test 2020+：**［留空］**

### L-2 `ma20_50_state_up | opposite | vol200d_pct_expanding_below_20`
- 過濾＝200日波動百分位（expanding-only）低於 20 分位＝低波動 regime 先入場
- WF val：Sharpe +0.514、total +170%、maxDD −21.7% ✓、n=32 ✓、PF 3.32
- fixed-val 2015–19：Sharpe +0.792、total +32.7%、n=5
- 成本電池：0.5294／0.4991／0.4839／0.4533（0.05→0.3%）
- **DSR p=0.032 → FLAG-FAIL**；headline／test 欄留空

### L-3 `ma20_50_state_up | opposite | vol200d_pct_expanding_below_20 + ma200_slope_up`
- 同 L-2 加 MA200 斜率向上過濾；WF val：Sharpe +0.513、total +170%、maxDD −21.9% ✓、n=32 ✓、PF 3.30
- fixed-val 2015–19：Sharpe +0.792、n=5；**DSR p=0.032 → FLAG-FAIL**；headline／test 欄留空

---

## S1 桶（null；描述性最佳，全部 fails trades≥100，僅供參考）

| # | 候選 | WF Sharpe | maxDD | n | PF | DSR |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| S1-d1 | ma20_50_state_up｜atr2.0｜ATR低20分位+WR超賣+MA200斜率上 | +0.750 | −8.8% | 28 | 5.72 | 0.248 |
| S1-d2 | 同上（兩個過濾器版本） | +0.728 | −8.8% | 29 | 5.27 | 0.215 |
| S1-d3 | 同上（ATR低+WR超賣+低波動200） | +0.683 | −10.4% | 26 | 5.04 | 0.156 |

（低波動 regime＋超賣確認先入場嘅 ATR trailing 短持——形態合理但樣本 26–29 筆遠低於 100 門檻，唔晉級。）

## S2 桶（null；描述性最佳）

| # | 候選 | WF Sharpe | maxDD | n | PF | DSR |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| S2-d1 | ma20_50_cross_up｜fixed20｜**價格<MA200** | +0.776 | −11.3% | 25 | **9.00** | 0.289 |
| S2-d2 | ma20_50_state_up｜fixed60｜ATR低20分位+Donchian下破 | +0.755 | −9.7% | 12 | n/a | 0.256 |
| S2-d3 | 同 d2（過濾器次序對調，同結果） | +0.755 | −9.7% | 12 | n/a | 0.256 |

（d1 係全場最有趣嘅描述性發現：**價格低於 MA200 之下嘅 MA20/50 金叉**＝熊市反彈買入，25 筆 84% 勝率 PF 9.0——但 25 筆遠唔夠。）

## S3 桶（null；描述性最佳）

| # | 候選 | WF Sharpe | maxDD | n | PF | DSR |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| S3-d1–d3 | ma20_50_state_up｜opposite（cap120）｜低波動200+Donchian下破（±第三過濾器） | +0.734 | **−15.5%（越過 15% 門檻）** | 26 | 6.36 | 0.223 |

（同 L 家族邏輯、短 cap 版本；maxDD 些微越界＋樣本不足。）

---

## 風險標註（所有卡片通用）

1. **DSR 全軍 flag-fail**：呢批候選喺 1,955 次預註冊嘗試中唔夠突出（pooled σ_daily=0.0163，e_max 高）——最誠實嘅解讀：**佢哋可能係選擇效應**。L 桶 17 個 passer 全部同一家族（ma20_50_state_up），集中度本身就係「家族運氣或真實」無法區分嘅證據。
2. m1b 獨立窗口觀察（MA20/50 long 喺 2023–26 表現好）同 L 家族方向一致——係描述性 corroboration，唔構成入圍理由。
3. 建議 spec v1.1（Qoder 決定，唔重跑）：DSR σ 改 per-bucket pool（S1 高離散拉高全局 e_max）。
4. Kill-switch（M5 前置）：任何每日信號 job 發現數據 gate 異常／指標 warm-up 缺口，先停後查。
