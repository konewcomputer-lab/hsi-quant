# M5 交付報告：final evaluation＋信號/夜間 ops（執行側 GLM 5.3）

依 M5 開工令＋m5_spec v1.0.0（sha256 鎖 `8c0f4dc4…`）。commits 鏈：M0 `5e987ff`→M1 `4a6af73`→M1b `e311304`→M2 `5c74826`→M3 `407338c`→M4 `86cdbd7`。

## 0) 簽核落實

- **m1b errata 附錄**已加（`m1b-3yr-baseline.md` 附錄：S1 開市行數值近似、結論維持、S2/S3/L 不受影響）。
- **DSR per-bucket**：m4_spec 升 **v1.1.0**（sha256 `622e63e8…`）只做未來預註冊（`future_revisions_v1_1`），明文「no post-hoc gate relaxation」——**今輪 gate 未動、結果未重算**。

## 1) Final evaluation：VOID run #1 如實披露＋run #2＝唯一有效消耗

- **Run #1（VOID）**：blended long-leg 喺 2800 缺市日（2025-10-24、2026-11-18 颱風/缺失 bar）fallback 用 ^HSI 值（尺度 ×1000）→ 基準爆到 tr2800 買持 +1021×、maxDD −99.9%——**物理上唔可能＝度量層基建故障，唔係「結果差」**。判定 VOID，全程披露。修復：缺市日改 **ffill 平持**（ETF 冇交易就持平，永不混尺度）＋回歸測試（`test_blended_carries_flat_on_etf_missing_days`＋final-eval 基準物理性斷言）。**M4 folds（1995–2019 無缺市日）與 m1b（交集日曆）零影響**，無重跑。
- **Run #2（記錄在案嘅 test-once 消耗）**：12 候選＋雙基準，test 2020-01-02..2026-11-18（1,693日）＋headline 2023-11-17..2026-11-17（737日）。

## 2) Final evaluation 結果（如實，無重搜無迭代）

| 基準 | test 2020+ | 3y headline |
| --- | --- | --- |
| ^HSI 買持 | −18.4%／Sharpe −0.00／maxDD −52.8% | +34.7%／0.56／−20.0% |
| 2800 復權買持 | +3.8%／0.14／−49.4% | +48.8%／0.71／−20.1% |

- **L flagged top-1**：test **−9.2%／Sharpe −0.06／maxDD −28.5%（突破 25% 約束）／n=8**；headline **−19.8%／Sharpe −0.41／n=5**。L-2：test −1.9%、n=1；L-3：零交易。**家族 OOS 全敗——M4 嘅 DSR flag（0.032–0.038 vs 0.95）事後證明正確。**
- **S1/S3 descriptive**：全部零 firing（multi-filter 喺 2020–26 高波動 regime 唔齊）。
- **S2-d1**（熊市金叉，validation PF 9.0 嗰個）：test +3.2%／Sharpe +0.10／dd −17.3%／n=11——同 2800 買持打平，descriptive 光環熄滅。
- **Executive conclusion：無可部署穩健策略。** 三段證據鏈一致（M3 近零→M4 DSR flag→test 敗）——呢個係本輪科學結論，唔係 pipeline 失敗。§9 空腿全滅＋L 家族 OOS 敗，印證「HSI 日線簡單條件組合冇穩健邊際」。

## 3) M5 交付

1. **Strategy cards 定稿**：`report/m4-strategy-cards.md` v2.0——test 數已填、DSR FLAG／LOW-CONF／NULL 狀態齊、executive summary 明示「無可部署」。
2. **每日信號 script**：`ops/daily_signal.py`——**dry-run shadow only**（L-3 卡）；輸出 `report/signal-dryrun.json`（position_open／entry/exit_trigger_today／近5筆／kill_switch_status）；**kill-switch 預註冊**：5 連蝕、窗口 maxDD ≥1.5×validation maxDD、data gate 異常→停訊號＋報告，**manual restart only**。實跑範例：3 候選全 ok、無倉、無觸發（當前 regime 過濾唔齊，符合預期）。
3. **夜間 ops**：`ops/nightly.py`——update_data→cache hash 驗證→integrity recheck→shadow signal→git commit（push 僅當 remote 配置）；offline smoke 模式（`--no-refresh --no-git`）。**cron 排程留待 Qoder review 後另令**（目標 HKT 22:00 本地）。
4. **測試**：`tests/test_m5.py`（spec 鎖／kill-switch 單元／final-eval 紀錄物理性斷言——防止 VOID 類錯誤復發／dry-run smoke）；全套 **pytest 84/84 綠**、ruff 全過。

## 4) 里程碑收束＋未決

| 里程碑 | 狀態 |
| --- | --- |
| M0–M4 | 完成（見各報告；M4 引擎兩個 scale bug 均交付前捕捉＋回歸鎖死） |
| Final evaluation | **test-once 已消耗**（run #1 VOID 披露、run #2 有效） |
| M5 | 完成——cards 定稿、shadow 信號、夜間 ops 介面 |

未決（Qoder）：(a) 夜間 cron 排程審批；(b) 下一輪研究方向（per-bucket DSR 已預註冊；建議新數據維度——成份股/跨市場——而非同一空間加壓）；(c) 上輪提過嘅非項目檔案（`chiikawa-2027-calendar/`）仍在 repo，待指示是否移除。
