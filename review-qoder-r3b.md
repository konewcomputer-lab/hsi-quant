# Qoder R3b 裁決（architect review，2026-11-19）

## 1) 獨立覆核（Qoder 亲自跑）

- registry **v3.0.0**：44 條件（18 primary＋26 secondary），banned ids（a50/ks11/gc/cl/hstech/cnh）**零存在** ✓，v3 新 kinds 齊 ✓，lock 檔存在 ✓。
- r3_spec **v1.0.0 lock** 存在 ✓；`fold_val_years`＝1995–2019 精確 ✓；`hard_ban` 明文（2020+ 永不績效評估，違者 round void）✓；era rule A＋理由照裁決寫入 ✓。
- **2,738 attempts** ✓；L 39 passers／top-3 picks ✓；L top＝`ma20_50_state_up|L|opposite|n225_overnight_state_down,wr14_state_overbought,hsce_hsi_relstr_state_up`，WF Sharpe **0.6260**、maxDD −23.92%、n=43 ✓。
- **per-bucket DSR 首次啟用核實**：L pool sigma_daily=0.01385（細過 R1 pooled 0.0163 ✓）、N=2,738、L top `dsr_p_perbucket`=**0.2282**、flag FAIL ✓——同報告吻合。
- 每張 selected 卡 provenance＝「WF validation 1995–2019 only; 2020+ untouched」✓。
- `test_shift1_alignment_is_causal` 存在（外部第 k 日跳升→第 k+1 日先影響）✓。
- **pytest 96/96（exit 0）＋ ruff 全過，Qoder 重跑確認** ✓。gap_pct 語義 bug 被 known-answer 測試捕捉＋修正——紀律運作正常。

## 2) 結果裁決

1. S1/S2/S3 **null**（第三輪一致）；L 39 passers 全部 **per-bucket DSR FAIL**——比 R1 pooled 寬鬆嘅 gate 都救唔到，+0.626 喺 2,738 次嘗試下唔夠突出。
2. 跨市場維度**實證有效參與**（8 個 v3 filters 全部入 beam 路徑；n225 751 attempts），L top WF Sharpe 0.529→0.626 略升——但統計地位唔可能靠歷史數據升級（folds 係 R1 用過嘅，reuse 已披露）。
3. `ma20_50_state_up` 趨勢家族連續兩輪唯一過約束——真實結構定同批 folds 家族運氣，**只有 forward shadow 能裁決**。
4. **Short 連續三輪零晉級**（1,955＋7,398＋2,738＝12,091 attempts）——long-only 方向結論穩固。
5. `gap_down_reclaim_long` 66 attempts、best n=6——恐慌跳空係稀有事件，記錄在案唔晉級。
6. 一切 selected＝**SHADOW-PENDING，冇任何卡獲部署；實盤未授權**。

## 3) Shadow 起始裁決（本文件即係簽核）

- **批准 R3b 揀模**：L top-3 進入 forward shadow，起始日＝簽核日（2026-11-19）後下一個 HK 交易日（由 exchange calendar 計算並記錄入 shadow config）。
- Shadow universe＝R3 L top-3（凍結 ids）；**R1 L-3 退出 active shadow**（R1 已 closed unvalidated），歷史 log 保留。
- **R2 winners 唔入 shadow**（用戶未下令；in-sample 地位不變）。
- 裁決資格：≥12 個月＋L≥10 筆；晉級＝shadow Sharpe>0＋maxDD 合約＋DSR_p>0.95（per-bucket）；失败＝closed unvalidated。**最早裁決日 ≈2027-11**，之前任何「晉級」輸出必須被 script 拒絕。
- Kill-switch 照 m5_spec；append-only shadow log；nightly cron 自動接管。

## 4) 狀態

Round-1 null／R2 in-sample／R3 shadow-pending——三輪結論各自成立、互不污染。項目而家係**長期 forward 驗證狀態**：夜間 cron 每日記錄，裁決係 12 個月後嘅事。