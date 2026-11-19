Shadow 起始令完成，commit `c9308b7`。pytest **101/101**、ruff 全綠。**Idle 等 Qoder（裁決令／cron 排程另令）。**

## 五項逐條落實

| # | 項 | 狀態 |
| --- | --- | --- |
| 1 | daily_signal 更新 | ✓ shadow universe＝R3 L top-3（`shadow-config.json` 凍結 ids）；R1 L-3 退出 active shadow、歷史 artifact 已存檔（`report/signal-dryrun-r1-era.json`）；R2 明文唔入（config `retired_universe` 段記錄） |
| 2 | shadow config | ✓ `start_date＝2026-11-20`（2026-11-19 後下一個 HK 交易日：週五、11 月無港假；nightly refresh 用實際 ^HSI bar 日期自我矯正）；3 個凍結 ids＋**source commit `9973178`**；eligibility＝start+12 個月 **AND** L≥10 筆；promotion criteria 照 r3_spec 原文；kill-switch 照 m5_spec；**r3_spec lock `31de1124` 零改動**（config 內明文記錄） |
| 3 | append-only log | ✓ `report/shadow-log.jsonl`：每日一 record（date、每候選 position／entry/exit_trigger／trades_to_date／kill_switch_status）；同日重跑 skip、永不改寫（測試做 byte-prefix 斷言）；nightly.py 串接照舊——cron 一開就自動接管，2026-11-20 起逐日累積 |
| 4 | Ruling guard | ✓ `demand_promotion()`：未到期（<12 個月或 <10 筆）**直接 raise**；即使到期都只輸出「ELIGIBLE-FOR-RULING — awaiting Qoder ruling order」——**任何自動晉級輸出都被結構性禁止**；status 由 PRE-SHADOW→SHADOW-PENDING→ELIGIBLE-FOR-RULING，永遠唔會自己變 PROMOTED |
| 5 | tests | ✓ config ids==selected（3 個）；start-date 斷言（含週末跳躍 Fri→Mon、假日 skip）；log append-only（同日 冪等＋前綴不變）；guard 單元（11 個月 raise／12 個月+9 筆 raise／13 個月+10 筆 OK 但仍非自動晉級）；offline smoke（committed cache as_of=2026-11-18 → **PRE-SHADOW**、log 零增長）|

實跑確認：3 個候選全部 PRE-SHADOW（as_of 2026-11-18 < 2026-11-20）、kill-switch ok、`shadow-log.jsonl` 正確未創建——nightly 由 11-20 開始寫第一筆。

**當前系統狀態**：R1 test-once 已消耗（L 家族 OOS 敗）、R2 in-sample 唔算數、R3 揀模完成（2,738 attempts、per-bucket DSR 全 fail）——唯一存活路徑係 forward shadow：**最早裁決資格≈2027-11-20**（12 個月＋≥10 筆前提），裁決本身永遠係 Qoder 令。
