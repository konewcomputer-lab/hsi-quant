# hsi-quant

HSI 技術指標條件挖掘＋回測（依 `plan-v1.md` v1.1 鎖版執行）。

## 結構

| 目錄 | 內容 |
| --- | --- |
| `data/` | fetchers（yfinance 主／stooq 對帳／akshare 可選）、parquet cache＋hash manifest、交易日曆、integrity 檢查、short-leg 合成器、TR proxy |
| `features/` | M2：預註冊條件 registry（placeholder） |
| `research/` | M3/M4：event study、搜索、walk-forward（placeholder） |
| `backtest/` | M4：自寫 numpy 向量化引擎（placeholder） |
| `report/` | 生成報告 artifacts（m1-integrity JSON 等） |
| `ops/` | 數據更新、integrity 報告、M5 夜間信號（placeholder） |
| `tests/` | pytest：smoke、cache hash 回歸、short-leg 手算 decay、integrity／calendar 單元測試 |

## 常用指令

```powershell
uv sync                              # 裝依賴（uv managed Python 3.11）
uv run pytest                        # 全部測試
uv run ruff check .                  # lint
uv run python -m ops.update_data     # 刷新 parquet cache＋manifest（網絡）
uv run python -m ops.m1_integrity    # 生成 report/m1-integrity.json
```

## 里程碑

- M0 環境＋repo 規範（uv、Python 3.11、pytest、ruff）— 完成（commit `5e987ff`）
- M1 數據 pipeline＋integrity 報告 → 見 `m1-report.md`（commit `4a6af73`）
- M1b 3 年窗口主指標基線回測（用戶指示 2026-11-19）→ 見 `m1b-3yr-baseline.md`（commit `e311304`）
- M2 條件庫＋預註冊 registry（主副分層、sha256 鎖、no-lookahead 電池、v1.2 成本 anchors）→ 見 `m2-report.md`
- M3 全歷史 event study（245 tests：NW-HAC／非重疊＋FDR＋四子期；1 個 BH 倖存、0 個穩定）→ 見 `m3-report.md`
- M4 beam search＋WF 揀模（1,955 attempts；S1/S2/S3 null、L 17 個過約束但 DSR 全 flag-fail）→ 見 `m4-report.md`＋`report/m4-strategy-cards.md`
- Final evaluation（test-once 已消耗：L flagged 家族 OOS 全敗）＋M5 cards 定稿／shadow 信號／夜間 ops → 見 `m5-report.md`
- R2 user-authorized in-sample 自由搜索（7,398 attempts；準則被 21–25% 組合滿足＝無鑑別力；榜首「高波動買恐慌底」家族未驗證）→ 見 `r2-report.md`＋`report/r2-winners.md`
- R3a 新數據維度可行性＋預註冊（13/16 跨市場源可行、個股層 OUT OF SCOPE、registry v3 proposal＋r3 spec DRAFT 未鎖）→ 見 `r3a-report.md`
- R3b 跨市場輪 WF 揀模（registry v3.0.0 鎖定、2,738 attempts、L 39 過約束但 per-bucket DSR 全 FAIL→SHADOW-PENDING）→ 見 `r3b-report.md`＋`report/r3-strategy-cards.md`
- R3 shadow 起始（2026-11-20）：`report/shadow-config.json`（凍結 ids＋commit hash）、append-only `report/shadow-log.jsonl`、ruling guard（12 個月＋L≥10 前拒絕任何晉級輸出）
- R2c 3 年一致性複測 **v1.1.0 最終令**（union 2,361→**新 gate 78 個有效策略**／9 個 ≥4 檔；**等用戶逐個揀，唔准自動實作**；daily_signal 回復 R3-only）→ 見 `r2c-report.md`＋`STAGING.md`
- Ruling 裁決令／夜間 cron 排程／下一輪：待 Qoder
