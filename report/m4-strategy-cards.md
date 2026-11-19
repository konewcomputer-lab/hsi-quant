# HSI 策略卡 v2.0（定稿：含 final evaluation test-once 消耗）

揀模：M4 WF validation 1995–2019（`m4-candidates.json`，1,955 attempts）。
Final evaluation：**單一次 run**（2026-11-19，`report/final-eval.json`）讀取 test 2020+ 全段＋3 年 headline slice，結果如實、無重搜無迭代。
機讀版：`report/final-eval.json`；validation 明細：`report/m4-candidates.json`。

## Executive Summary（本輪最終結論）

> **無可部署嘅穩健策略。**
> - L 桶 flagged 家族（1,955 候選中唯一過約束嘅 17 個同族倖存者）喺 test 樣本外**全敗**：top-1 test 全段 **−9.2%／Sharpe −0.06／maxDD −28.5%（突破 25% 約束）**、n=8（LOW-CONF）。M4 嘅 DSR flag（p=0.018–0.038 vs 0.95）事後證明係正確警告。
> - S1/S2/S3 descriptive 最佳：multi-filter 組合喺 2020–26 **零 firing**（regime 過濾喺高波動年代唔齊）；唯一有交易嘅 S2-d1（熊市金叉）test 全段 +3.2%／Sharpe +0.10——同 2800 買持（+3.8%／0.14）打平，唔係邊際。
> - 三段證據鏈一致：M3 event study 245 tests 近零（12 nominal≈5% 噪聲率、1 BH 倖存唔穩定）→ M4 揀模近 null＋DSR flag → final test 敗。**HSI 日線單條件／簡單組合唔存在穩健可部署邊際——呢個係本輪嘅科學結論，唔係 pipeline 失敗。**
> - 下一輪（如進行）：m4_spec v1.1 已預註冊 per-bucket DSR σ；建議方向＝新數據維度（成份股／跨市場）而唔係喺同一空間加壓。

## 雙基准（final evaluation 實測）

| 基准 | test 2020-01..2026-11 | 3y headline 2023-11..2026-11 |
| --- | --- | --- |
| ^HSI 價格買持 | **−18.4%**／Sharpe −0.00／maxDD −52.8% | +34.7%／0.56／−20.0% |
| 2800.HK 復權買持 | **+3.8%**／0.14／−49.4% | +48.8%／0.71／−20.1% |

（2020–26 係 HK 殘酷十年：疫崩、21–22 熊、23–24 陰跌、25 關稅崩；headline 同 m1b 完全對上＝引擎一致性驗證 ✓）

## L 桶——FLAGGED 候選（test 已敗，狀態維持 FLAGGED，唔獲晉級）

| 卡 | WF val（1995–2019） | test 2020+ | 3y headline | 狀態 |
| --- | --- | --- | --- | --- |
| L-1 `ma20_50_state_up｜opposite｜ADX>25+價>MA200` | +284%／0.53／dd −19.5%／n=34 | **−9.2%／−0.06／−28.5%／n=8** | **−19.8%／−0.41／n=5** | DSR-FLAG（0.038）＋ **OOS-FAIL** ＋ LOW-CONF ＋ maxDD 突破 |
| L-2 `…｜opposite｜低波動200d` | +170%／0.51／−21.7%／n=32 | −1.9%／−0.09／n=1 | 無交易 | DSR-FLAG（0.032）＋ OOS-FAIL ＋ LOW-CONF |
| L-3 `…｜opposite｜低波動+MA200斜率` | +170%／0.51／−21.9%／n=32 | 無交易 | 無交易 | DSR-FLAG（0.032）＋ LOW-CONF |

成本電池（validation）：0.05→0.3% Sharpe 0.54→0.48 方向穩——但方向穩嘅係一個 OOS 為負嘅策略，無意義。

## S1 桶——NULL（描述性最佳：test 零 firing）

| 卡 | WF val | test／headline | 狀態 |
| --- | --- | --- | --- |
| S1-d1..d3 `ma20_50_state_up｜ATR trail k=2｜ATR低20分位+WR超賣（±MA200斜率/低波動）` | Sharpe 0.68–0.75／n=26–29 | **全部 0 筆交易** | NULL（validation 已 fails trades≥100；test regime 唔齊） |

## S2 桶——NULL

| 卡 | WF val | test | 3y headline | 狀態 |
| --- | --- | --- | --- | --- |
| S2-d1 `ma20_50_cross_up｜fixed20｜價格<MA200` | +0.776／PF 9.0／n=25 | **+3.2%／0.10／−17.3%／n=11** | +1.3%／n=3 | NULL：test 同買持打平，descriptive 光環熄滅 |
| S2-d2/d3 `state_up｜fixed60｜低ATR+Donchian下破` | 0.755／n=12 | 0 筆 | 0 筆 | NULL |

## S3 桶——NULL

| 卡 | WF val | test | 狀態 |
| --- | --- | --- | --- |
| S3-d1..d3 `state_up｜opposite cap120｜低波動+Donchian下破（±第三過濾）` | 0.734／n=26／dd −15.5% | **全部 0 筆** | NULL（validation 已 maxdd+trades fails） |

## Null 聲明（全卡通用）

- S1/S2/S3＝**null result**；L＝flagged＋OOS-fail。**冇任何卡獲部署狀態。**
- Long-short 名單＝long-flat 名單（1,955 候選 133 個 short-direction 樣本冇一個入 top-3）。
- 夜間信號 script 對 L-3 卡做 **dry-run shadow**（kill-switch 預註冊：5 連蝕／窗口 maxDD≥1.5×validation maxDD／data gate 異常→停訊號＋報告，manual restart only）——因為無可部署策略，shadow 純為監察基建而設，**唔構成任何交易訊號**。
