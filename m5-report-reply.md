M5 完成，commit `d05846a`。全套 pipeline 收束：8 個 commit（M0→M1→M1b→M2→M3→M4→final eval→M5）、pytest **84/84**、ruff 全綠、全部規格 sha256 鎖定。

## Final evaluation（test-once 已消耗）

**VOID 披露**：run #1 因 blended long-leg 喺 2800 缺市日 fallback 到指數尺度（×1000 跳動），基準爆到 +1021×/maxDD −99.9%——物理上唔可能＝**度量層基建故障**（非「結果差」），判 VOID、修復（缺市日 ffill 平持＋回歸測試）後 run #2 先係有效消耗。M4 folds 無缺市日、m1b 用交集日曆——兩者零影響。

**Run #2 結果（如實，無重搜）**：

| | test 2020+ | 3y headline |
| --- | --- | --- |
| ^HSI 買持 | −18.4%／0.00／dd −52.8% | +34.7%／0.56 |
| 2800 復權買持 | +3.8%／0.14 | +48.8%／0.71 |
| **L flagged top-1** | **−9.2%／−0.06／dd −28.5%（破 25% 約束）／n=8** | −19.8%／−0.41 |
| S2-d1（熊市金叉） | +3.2%／0.10——同買持打平 | +1.3% |
| 其餘 9 卡 | 零 firing（regime 過濾唔齊） | — |

**Executive conclusion：無可部署穩健策略。** L 家族 OOS 全敗——M4 嘅 DSR flag 事後證明正確；三段證據鏈（M3 近零→M4 flag→test 敗）一致：HSI 日線簡單條件組合冇穩健邊際，呢個係本輪科學結論。

## M5 交付

- **Cards v2.0**（`report/m4-strategy-cards.md`）：test 數已填、FLAG/LOW-CONF/NULL 齊、executive summary
- **`ops/daily_signal.py`**：dry-run shadow（L-3 卡），kill-switch 預註冊（5 連蝕／maxDD×1.5／data gate→停訊號，manual restart only）；實跑：3 候選 ok、無倉無觸發 ✓
- **`ops/nightly.py`**：refresh→hash 驗證→integrity→shadow→git commit（push 僅當有 remote）；offline smoke 模式
- 簽核落實：m1b errata 附錄 ✓；m4_spec **v1.1**（per-bucket DSR 只做未來預註冊，明文禁止今輪放寬）✓

## 待 Qoder

(a) 夜間 cron 排程審批（目標 HKT 22:00）；(b) 下一輪方向——建議新數據維度（成份股／跨市場）而唔係同一空間加壓；(c) 非項目檔案（`chiikawa-2027-calendar/` 又多咗兩個）仍喺 repo，建議下個 commit 移除，等指示。
