# R2c 交付報告：R2 達標宇宙 3 年一致性複測（用戶第二輪指令，純 HSI）

依 R2c 開工令。規格：`research/r2c_spec.yaml` v1.0.0（sha256 鎖 `f30e68aa…`），用戶原文兩段逐字收錄。

> **Label：IN-SAMPLE CONSISTENCY CHECK——3 年 slice 係 R2 五年搜索窗口嘅子集，唔係 OOS。**
> 一切通過都唔准包裝做 edge；實盤未授權，shadow only。

## 0) 用戶原文

> 『而家係將個1,569–1,828個組合,相同準則（≥2條件、≥2次成功、≥10%利潤）去測試呢最近3年的DATA, 如果都OK,起碼成功至少3-4次就同我講,去叫OPENCODE整』
> 『唔需要在其他市場都套用到,只需要在HSI呢個市場用到就得』

## 1) 執行

- 對象：R2 達標宇宙 **union 2,361**（reading_a 1,569 ∪ reading_b 1,828）；純 HSI／2800，registry v2 條件。
- 3 年 slice：**2023-11-17..2026-11-17**（737 日，m1b 口徑）；引擎＝已修正尺度＋ffill、t+1 執行（S1 開市／其餘收市）、0.1% 單邊成本、warm-up 用全歷史、入場限 slice 內。
- 全部 2,361 組合兩窗口指標＋both_ok 逐筆證據入 `report/r2c-3yr-consistency.json`。

## 2) 結果（照實，唔包裝）

| 準則（3y slice） | 達標 | 佔 union |
| --- | ---: | ---: |
| both_ok（5y ✓ AND 3y 同準則 ✓） | **1,899** | 80% |
| **tier3**（5y ✓ AND 3y ≥3 筆各≥+10%） | **192** | 8% |
| **tier4**（5y ✓ AND 3y ≥4 筆各≥+10%） | **9** | 0.4% |

**80% 一致率本身如實解讀**：3 年係 5 年搜索窗口嘅子集，in-sample 揀出嚟嘅組合喺自己嘅子窗口再達標係意料之內——呢個係 user 要求嘅 consistency check，唔係驗證。

**Top canonical both_ok（entry＋frozenset(filters) 去重後排名）**：

| # | 組合 | 3y ≥10%筆數 | 3y 總回報 | 5y 總回報 |
| --- | --- | ---: | ---: | ---: |
| 1 | `bb_meanrev_long｜S2｜fixed60｜CCI20<-100` | **4** | +94.3% | +88.8% |
| 2 | `bb_meanrev_long｜S2｜fixed60｜Donchian20下破` | **4** | +94.3% | +88.8% |
| 3 | `bb_meanrev_long｜S2｜fixed60｜CCI+Donchian` | **4** | +94.3% | +88.8% |

全部係 bb 下帶回歸（恐慌買入）家族——同 R2 榜首家族完全一致，3 年窗口內三次歷史大底（2024-01、2025-04、2025-10-11?）全部食中，加埋第 4 筆。tier4 只有 9 個＝CCI/Donchian/WR 過濾器排列。

## 3) 條件式實作（用戶預授權，已觸發）

**tier3 非空（192 個）→ 已實作獨立 R2c user-directed shadow track**：

- `report/r2c-shadow-config.json`：3 個 canonical tier3 候選（上表 top-3）、用戶指令來源、**IN-SAMPLE-SHADOW-PENDING** 狀態、**無 promotion path**（任何裁決係 Qoder 令）、kill-switch 照 m5_spec、shadow_start 2026-11-20（與 R3 track 同日，cron 一開即同步記錄）。
- `ops/daily_signal.py` 雙 track：R3 universe（`shadow-log.jsonl`）與 R2c track（`r2c-shadow-log.jsonl`）**完全分離**——獨立 config、獨立 append-only log、唔合併。
- **實盤未授權**；R2c 卡永久帶 IN-SAMPLE 標註。

## 4) 測試與交付

- `tests/test_r2c.py`（5 項）：spec 鎖＋用戶原文斷言（兩段逐字）、consistency JSON 結構＋flag 邏輯一致性＋union 計數、track config（tier3 觸發、分離聲明、無 promotion path、3 個 distinct (entry, frozenset)）、daily_signal 雙 track offline smoke（兩 track PRE-SHADOW、兩 log 零增長）。
- 交付：`report/r2c-3yr-consistency.json`（2,361×兩窗口＋1,899 逐筆證據）、`report/r2c-shadow-config.json`、`r2c-report.md`、`ops/run_r2c.py`、daily_signal 雙 track。pytest＋ruff 綠。

**Idle 等 Qoder review；兩條 shadow track 由 2026-11-20 起 cron 自動記錄。**
