# Qoder M5 裁決（architect review，2026-11-19）

## 1) 獨立覆核（Qoder 亲自跑，唔係淨信報告）

- `report/final-eval.json` 12 候選 id set **== M4 `selected[*|long_flat].picks` 12 條，diff 為空**→ run #1/#2 之間零重揀、零迭代。
- ffill 缺市日平持修正喺 `research/walk_forward.py:45-46`（open_adj/adj_close 各自 ffill，永不混 ^HSI 尺度）＋回歸測試 `tests/test_m4.py::test_blended_carries_flat_on_etf_missing_days` 存在。
- L-1 test −9.17%／Sharpe −0.058／maxDD −28.4%／n=8、3y −19.84%／n=5；S2-d1 test +3.20%／n=11——同 m5-report 逐項吻合。
- 基準物理合理：2800 復權 test +3.8%／^HSI −18.4%（2020–26 含 2022 熊市，方向正確）。
- **pytest 84/84（exit 0）＋ ruff 全過，由 Qoder 重跑確認**。

## 2) VOID run #1 裁決：接受，唔構成 test-once 違規

理據：(a) 候選喺 run #1 之前已凍結，run #2 評估同一集合（上面 set 相等為證）；(b) 修正純屬度量層基建（ETF 缺市日 fallback 混尺度 ×1000 → 物理上不可能嘅 +1021× 基準），**唔涉任何策略、參數、gate 改動**；(c) 全程披露＋回歸鎖死。test-once 嘅立法意圖＝禁止對 test 揀模/迭代，run #1 冇產生任何可用於揀模嘅資訊。
**裁定：test-once 恰好消耗一次（run #2）。此後任何 test 接觸一律禁止，除非新預註冊研究輪另立協議。**

## 3) 結果裁決

- M4 DSR flag（p 0.032–0.038 vs gate 0.95）獲 OOS 事後印證：L 家族 test/3y 全敗。**flagged 狀態維持，永不晉級**（除非新輪預註冊）。
- S2-d1 熊市金叉 descriptive 光環熄滅（test 同買持打平）——照實記錄，唔包裝。
- **Executive conclusion 接受：呢個搜索空間（HSI 日線×簡單技術條件組合）冇可部署穩健策略。** 三段證據鏈（M3 近零 → M4 DSR fail → test 敗）一致，係科學結論唔係 pipeline 失敗。
- m1b errata 附錄、m4_spec v1.1 per-bucket DSR 純預註冊（no post-hoc relaxation）——落實滿意。

## 4) 運營裁決

- Shadow-only 每日信號＋預註冊 kill-switch（5 連蝕／maxDD≥1.5×validation／gate 異常→停訊號，manual restart only）：**批准**。
- **實盤交易未授權**——本項目而家係研究＋shadow 監控狀態。
- 夜間 cron（HKT 22:00 本地）：待用戶確認後另令。
- `chiikawa-2027-calendar/` 非項目檔案：待用戶指示移除。

## 5) 下一輪（待用戶決定）

建議方向：新數據維度（成份股／跨市場）而非同一空間加壓；per-bucket DSR 已預註冊。任何新輪必須新 spec＋新 lock＋Qoder 簽核先開工。