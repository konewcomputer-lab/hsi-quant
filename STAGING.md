# STAGING.md — Runbook（2026-11-20，OpenCode GLM 5.3 自主完成後 idle）

## 而家狀態

**今日＝2026-11-20＝R3 shadow 起始日。** Qoder session 已結束（用戶 close desktop 離開）。所有里程碑已 commit＋push。

| 里程碑 | 狀態 | 報告 |
| --- | --- | --- |
| M0–M5 | ✅ 完成 | 各 `m*-report.md` |
| Final evaluation | ✅ test-once 已消耗（L 家族 OOS 敗） | `m5-report.md` |
| R2 free search | ✅ 7,398 attempts；結論＝無穩健 edge | `r2-report.md` |
| R3a/R3b | ✅ registry v3.0.0＋跨市場 WF 揀模＋SHADOW-PENDING | `r3a-report.md`、`r3b-report.md` |
| R3 shadow | ✅ 起始日今日（2026-11-20）cron 自動記錄 | `report/shadow-config.json` |
| R2c v1.0.0 | ⛔ 已推翻（commit `5fd636b` 留 git 歷史） | — |
| **R2c v1.1.0** | ✅ **最新完成＋等用戶揀** | `r2c-report.md` |

## 新 gate 有效策略名單摘要（R2c v1.1.0）

- **78 個**有效策略（新 gate：≥3筆各淨≥+10%＋冇單筆蝕>15%＋贏≥蝕）
- **9 個** ≥4 筆檔
- Top 榜（去重後）全部係 `bb_meanrev_long`（保力加下帶回歸）＋`ma10_20_state_up` 家族
- 完整排名＋逐筆證據：`report/r2c-3yr-consistency.json`
- 詳細報告＋排名表：`r2c-report.md`

## 待定決策

| # | 決策 | 誰決 | 觸發條件 |
| --- | --- | --- | --- |
| 1 | **R2c 有效策略逐個揀**（用戶從 78 個名單揀邊啲做 shadow） | 用戶 | 用戶返嚟睇 `r2c-report.md` 排名榜 → 講邊個 rank # |
| 2 | 揀選後 R2c shadow track 實作 | 另令 | 用戶揀完 → Qoder/用戶出實作令 |
| 3 | cloud hybrid read-only PAT | Qoder | 未決；`plan-v1.md` §10 有記錄 |
| 4 | 私人機 tunnel URL | 用戶 | 未提供 |
| 5 | 夜間 cron 排程（HKT 22:00） | Qoder | `ops/nightly.py` 已寫好，等排程令 |

## 用戶返嚟時點接手

1. **睇 `r2c-report.md` §4 排名榜**（20 個 top 有效策略＋逐筆證據）
2. **揀邊啲做 shadow 追蹤**（用戶原文『你報俾我逐個揀』）——報 rank # 即可
3. 揀完 → 出實作令 → OpenCode 加入 R2c shadow track（獨立 config＋log，唔碰 R3）
4. R3 shadow 自動跑緊：`ops/nightly.py` 由 cron（未排）或手動 `uv run python -m ops.nightly` 觸發

## 系統結構（冇改動嘅關鍵鎖）

| 檔案 | 版本 | sha256（首 12） |
| --- | --- | --- |
| `features/registry.yaml` | v3.0.0 | `c31a8468` |
| `research/r3_spec.yaml` | v1.0.0 | `31de1124` |
| `research/r2_spec.yaml` | v1.0.1 | `1f1a3fdf` |
| `research/r2c_spec.yaml` | **v1.1.0** | `23228d5c` |
| `research/m5_spec.yaml` | v1.0.0 | `31129aba` |
| `research/m4_spec.yaml` | v1.1.0 | `622e63e8` |
| `research/m3_spec.yaml` | v1.0.0 | `16e4fb5a` |

## 冪等重跑指令

```powershell
uv run pytest -q                          # 全部測試
uv run python -m ops.run_r2c             # R2c consistency check（重跑得，結果同）
uv run python -m ops.daily_signal --no-refresh  # R3-only dry-run（唔會寫 log）
uv run python -m ops.nightly --no-refresh --no-git  # offline smoke
```
