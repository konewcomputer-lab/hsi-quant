# R3b 交付報告：跨市場輪 WF 揀模（執行側 GLM 5.3）

依 R3b 開工令。規格：`research/r3_spec.yaml` **v1.0.0 已鎖**（sha256 `31de1124…`）；registry **v3.0.0 已 apply＋鎖**（sha256 `c31a8468…`）。

## 0) 簽核落實清單

| 裁決項 | 落實 |
| --- | --- |
| (a) registry v3.0.0（era A 版） | ✓ ＋1 primary（gap_down_reclaim_long）＋8 個 WF-ready cross-market filters；a50/ks11/gc/cl/hstech/cnh 全部唔入 registry（測試斷言 banned-ids 不存在） |
| (b) era rule A＋理由 | ✓ 寫入 spec `era_rule`（WF 純度＝僅餘可信歷史證據；neutral-passthrough 會令 pre-2012 folds 變相裸 primary） |
| (c) r3_spec v1.0.0 lock | ✓ 空間凍結 18×26、≤4 條件、beam 8/4、約束照 R1、per-bucket DSR 0.95 首次啟用、forward-shadow-only、2020+ 硬禁 |
| (d) gates | ✓ HSCE 50bp gate 2013+（sina）、pre-2013 單源披露；US 源單源＋sanity 減輕（aligned NaN 斷言＝0，見 JSON `source_alignment`） |
| (e) R3b 搜索 | ✓ 見下 |

## 1) 方法與紀律

- 對齊：US/其他非 HK 源**自身日曆 shift(1) 後先 reindex+ffill 上 HSI 日曆**（HSI 第 t 日只讀到外部 t−1 或更早收市——因果結構保證，假期亦正確）；HK-listed（HSCE）同日曆。**有專門測試**：外部第 k 日跳升必須第 k+1 日先影響條件（`test_shift1_alignment_is_causal`）。
- 新 kinds no-lookahead 電池：9 個 v3 條件全部行 future-mutate＋future-shuffle 前綴不變斷言＋warm-up 硬剪＋已知答案（gap reclaim 手算、N225/US 對齊、HSCE relstr）；全套 44 條件（v2+v3）統一走 `build_any` 電池。
- 引擎：round-1 修正版（blended ffill）＋ `gap_down_reclaim_long` 冇 opposite 出場（spec 明文：frozen registry 內冇自然配對，發明新條件會超出簽核空間——出場只有 fixed/ATR）。
- **硬禁遵守**：2,738 attempts 全部只讀 WF folds 1995–2019；JSON 每張 selected 卡有 provenance 字段；2020+ 零讀取。

## 2) 搜索結果（2,738 attempts）

| 桶 | 過約束 | 結論 |
| --- | ---: | --- |
| S1 | 0 | **null** |
| S2 | 0 | **null** |
| S3 | 0 | **null** |
| L | **39** | top-3 過約束但 **per-bucket DSR 全 FAIL（p=0.228 vs gate 0.95）** → SHADOW-PENDING |

- **L top**：`ma20_50_state_up`＋opposite＋**跨市場 gates**（N225 隔夜跌＋HSCE/HSI 相對強弱上＋WR 超買）：WF Sharpe **+0.626**、maxDD −23.9% ✓、n=43 ✓、PF 3.45。去重後 L 桶 27 個獨立 filter-set，家族集中 `ma20_50_state_up`（31/39）——**與 R1 同一族，換上跨市場 gates 後 WF Sharpe 略升（0.529→0.626）但 DSR 依然不過**。
- **跨市場維度實證有效參與**：8 個 v3 filters 全部出現喺 beam 路徑（n225 751 attempts、hsce 307、vix 215、tnx 119、dxy 96、us_overnight 入 S1/L top 名單）；新 primary `gap_down_reclaim_long` 66 attempts、best +0.495 但 n=6 太疏——恐慌跳空係稀有事件，記錄在案唔晉級。
- **連續第三輪：short 方向零晉級**（1,955+7,398+2,738 attempts 冇一個 short 入任何 top-3）。

## 3) 如實判讀

1. per-bucket DSR（比 R1 pooled 寬鬆）都救唔到 L top（p=0.228）——2,738 次嘗試下 +0.626 唔夠突出；加上 WF folds 係 R1 用過嘅（reuse 已披露、緩解措施只有 DSR＋同約束＋shadow-only），**揀模結果嘅統計地位唔可能靠歷史數據升級**。
2. `ma20_50_state_up` 趨勢家族連續兩輪唯一過約束——真實結構定同批 folds 家族運氣，**只有 forward shadow 能裁決**（呢個正正係 spec 將最終裁決定為 shadow-only 嘅原因）。
3. 一切 selected＝**SHADOW-PENDING**：shadow 起始日＝Qoder 簽核本揀模後下一個交易日（另令）、≥12 個月、S≥30/L≥10、晉級準則＝shadow Sharpe>0＋maxDD 合約＋DSR_p>0.95。**冇任何卡獲部署；實盤未授權。**

## 4) 交付與測試

- `report/r3-candidates.json`（2,738 attempts＋selected＋per-bucket DSR inputs＋source alignment 報告）、`report/r3-strategy-cards.md`（SHADOW-PENDING 狀態）、`features/registry.yaml` v3.0.0＋lock、`features/cross_conditions.py`（5 個新 kinds＋對齊器）、`research/r3_spec.yaml` v1.0.0＋lock、`ops/run_r3b.py`。
- 測試：新增 9 項（v3 電池 6＋r3a spec 鎖定更新＋registry v3 斷言）；全套 **pytest 96/96 綠**、ruff 全過。測試過程捕捉並修正 1 個語義 bug（`gap_pct` 百分數 vs 絕對分數）——known-answer 測試即刻抓到。

### Errata（2026-11-19，Qoder shadow 修訂令：canonicalization）

- 本報告 §2 所列 L「top-3」係**同一 filter-set 嘅 3 個 AND 排列**（commutative → 實際 1 個獨立策略）。Shadow universe 已照修訂令改為 **L passers 去重（entry＋frozenset(filters)）後按 WF val Sharpe 排名嘅 top-3 獨立 filter-set**（見 `report/shadow-config.json` **v1.1**）：
  1. `{N225 隔夜跌, WR14 超買, HSCE/HSI 相對強上}` shp 0.626／n=43
  2. `{N225 隔夜跌, 低波動200d百分位}` shp 0.565／n=30
  3. `{N225 隔夜跌, ADX14>25}` shp 0.564／n=39
- 揀模 metric／搜索空間／**r3_spec lock `31de1124` 零改動**（canonicalization 唔係新搜索）；start_date 2026-11-20 不變，shadow log 當時未開始＝零數據損失。三個獨立 set 共同成分＝N225 隔夜跌閘門（如實記錄，唔影響獨立性判定——entry 同另外嘅 filter 各異）。

完成後 **idle 等 Qoder review；shadow 起始另令**。
