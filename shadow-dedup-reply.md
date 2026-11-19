Canonicalization 完成，commit `e0fde45`。pytest 101/101、ruff 全綠。**Idle。**

## 修訂令逐項落實

| 項 | 狀態 |
| --- | --- |
| Universe 去重 | ✓ L passers 按 **(entry, frozenset(filters))** 去重、WF val Sharpe 排名 top-3 **獨立策略**：①`{N225隔夜跌, WR14超買, HSCE相對強上}` shp 0.626／n=43；②`{N225隔夜跌, 低波動200d}` shp 0.565／n=30；③`{N225隔夜跌, ADX>25}` shp 0.564／n=39（三者共同成分＝N225 隔夜閘門——如實記錄，唔影響獨立性：entry＋其餘 filters 各異） |
| shadow-config **v1.1** | ✓ `config_history` 保存 v1.0 被取代原因（排列→1 個獨立策略）；`source_commit` 更新至 `c9308b7`；**start_date 2026-11-20 不變**（log 仍空＝零數據損失）；dedup 聲明＋dedup_key 寫入 |
| r3_spec lock | ✓ **零改動**（`31de1124` 驗證通過；config 內明文「canonicalization only, not a new search」） |
| daily_signal 同步 | ✓ `load_shadow_config()` 加 **distinct-set guard**（(entry, filter-set) 有重複即 raise——結構性禁止排列宇宙復發） |
| tests | ✓ 強斷言：從 r3-candidates attempts **重算** canonical top-3 同 config 完全一致；3 個 (entry, frozenset) 互異；v1.1＋history；start 不變 |
| r3b-report errata | ✓ §4 附註：原 top-3＝同一 filter-set 排列，新宇宙照修訂令，spec lock 零改動 |

Offline dry-run 確認：3 個 canonical 候選 PRE-SHADOW（as_of 2026-11-18）、kill-switch ok、log 未動。Nightly cron 由 **2026-11-20** 起逐日 append `shadow-log.jsonl`；最早裁決資格≈2027-11-20（12 個月＋L≥10 筆），裁決永遠係 Qoder 令。
