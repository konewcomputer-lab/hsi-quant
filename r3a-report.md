# R3a 交付報告：新數據維度可行性＋預註冊 proposal（執行側 GLM 5.3）

依 R3a 開工令：**可行性＋預註冊 ONLY**——零搜索、registry v2.0.0 零改動、**零策略績效計算**（`tests/test_r3a.py` 用結構斷言強制：feasibility JSON 任何 candidate 都唔可以有 sharpe／total_return 等鍵）。

## 0) 禁令遵守

- 本輪只讀價格做 coverage/sanity 統計（`report/r3-feasibility.json`，16 候選已入 cache＋manifest hash 鎖）。
- 2020+ HSI 歷史數據零策略評估；forward shadow 係 R3 唯一可能嘅最終裁決路徑（R1 已消耗 test-once、R2 已 in-sample 污染 2021–26——歷史冇干淨 OOS，如實記錄於 spec draft）。

## 1) 跨市場候選可行性表（13/16 可行）

| 候選 | 符號 | 覆蓋 | 行數 | WF 1995-ready | 二源 |
| --- | --- | --- | ---: | :---: | --- |
| S&P500 | ^GSPC | 1927-12..今 | 24,839 | ✓ | 無（sina 函數不存在→單源披露） |
| Nasdaq | ^IXIC | 1971-02..今 | 14,065 | ✓ | 無 |
| VIX | ^VIX | 1990-01..今 | 9,291 | ✓ | 無 |
| 美債10Y | ^TNX | 1962-01..今 | 16,209 | ✓ | 無 |
| 美元指數 | DX-Y.NYB | 1971-01..今 | 14,190 | ✓ | 無 |
| 日經 | ^N225 | 1965-01..今 | 15,210 | ✓ | 無 |
| 國企指數 | ^HSCE | 1993-07..今 | 8,226 | ✓ | **sina 2013+** ✓→>50bp gate 適用 |
| 韓國 | ^KS11 | 1996-12..今 | 7,369 | ✗（近） | 無 |
| 金/油/銅 | GC/CL/HG=F | 2000-08..今 | ~6,586 | ✗ | 無 |
| A50 ETF | 2822/3188.HK | 2012-07/08..今 | ~3,510 | ✗ | 無 |
| HSTECH 指數 | ^HSTECH | **FAIL 404** | — | — | sina 有（2020-08+） |
| HSTECH ETF | 3033.HK | 2020-08..今 | 1,530 | ✗✗ | — |
| USDCNH | USDCNH=X | **FAIL：Yahoo FX 只准 1d/5d** | — | — | akshare 未探 |

其他 sanity：DXY/TNX volume 99.7–99.9% 係零（量能家族本已剔除，無影響）；^N225 volume 60.7% 零（同上）；VIX vs HSI 日曆重疊 8,878 共同日／413 candidate-only（US 假期差）——alignment 必須 shift(1)（美市收市先至係 HSI 當日開市前已知資訊）。

## 2) 個股層裁定：OUT OF SCOPE（明文）

- akshare 無任何 point-in-time HSI membership API（introspection 紀錄喺 JSON）；websearch 確認**冇免費 PIT 成份史**（S&P500 有 Wikipedia 項目，HSI 冇等效源；恒指公司只出 current factsheets＋近期變動通知）。
- HSI 33→52→100 成份大改版＋8% 上限改革＝重構風險重大→**survivorship bias 不可接受**→R3 只做指數層面，呢個係數據現實嘅硬約束，唔係選擇。

## 3) 條件設計 proposal（`features/registry-v3-proposal.yaml`——PROPOSAL ONLY，未 apply）

- **2 個新 primary 入場**：`gap_down_reclaim_long`（恐慌跳空低開收市收復；close t 評估→t+1 執行，嚴格因果）＋`a50_hsi_relstr_cross_up`（A50/HSI 相對強弱轉上，離岸領先＝內地驅動 risk appetite；**2012-08 先有數據→era rule 適用**）。
- **11 個 cross-market regime filters**（經濟理由全部寫入 proposal）：US 隔夜（risk-on/off）、VIX expanding 百分位（stress/calm gate）、TNX/DXY 20日動量（利率渠道／強美元 EM outflow）、N225 隔夜（亞洲風險傳導）、KS11/GC/CL 動量（後覆蓋來源）、HSCE/HSI 相對強弱（國企 vs 本地輪動——同日曆✓ WF-ready）。
- **Alignment 紀律**：US/commodity/FX 源一律 `shift_1`；HK-listed（A50/3033）同日曆。全部復用 conditions.py 約定（expanding percentile、warm-up 硬剪、no-lookahead 電池喺 R3b 對新 kinds 照跑）。
- **剔除／擱置**：HSTECH ratio＝EXCLUDED（2020-08 先有數據，撐唔起 1995–2019 WF 驗證）；CNH 動量＝DROPPED（Yahoo FX 封歷史；akshare 替代源未探——若 Qoder 要 CNH 須另做可行性 probe）。
- **Era rule 二選一待 Qoder 揀**：A）遲覆蓋來源（KS11/GC/CL/A50）全部剔除；B）保留＋覆蓋前時期 neutral-passthrough（True）＋每張結果表硬披露。建議 B（訊息量大啲）但 A 更純。

## 4) r3_spec DRAFT（`research/r3_spec.yaml`——**唔 lock，測試斷言 lock 檔唔存在**）

- 搜索空間（凍結於 R3b lock 時）：v2 primary 17＋v3 primaries、v2 secondary 18＋v3 filters、≤4 條件、桶/出場網格照 R1。
- WF validation 1995–2019＋**強制披露 cross-round reuse**（呢批年份已經係 R1 揀模基礎——任何「fresh validation」講法都要打折）；減輕措施預設：per-bucket DSR（m4_spec v1.1 路徑首次啟用）＋同 R1 一樣嘅硬約束。
- **最終裁決＝FORWARD SHADOW ONLY**：起始日＝Qoder 簽核 R3b 揀模後下一個交易日；最少 12 個月；最少交易數 S≥30／L≥10 先有裁決資格；kill-switch 照 m5_spec；晉級準則＝shadow Sharpe>0＋maxDD 合約＋交易數達標＋裁決時 DSR_p>0.95（per-bucket）。失敗＝closed as unvalidated。
- **硬禁**：R3 候選永不在歷史 2020+ HSI 數據上做績效評估。

## 5) 待 Qoder 簽核

(a) registry v3.0.0（2 primary＋11 secondary＋2 剔除）；(b) era rule A 或 B；(c) r3_spec lock（凍結搜索空間）；(d) HSCE（sina 2013+ 對帳）同 A50（單源）gate 適用範圍確認；(e) 下 R3b 開工令先郁手搜索。

交付：`report/r3-feasibility.json`、`features/registry-v3-proposal.yaml`、`research/r3_spec.yaml`（DRAFT）、`ops/run_r3_feasibility.py`、`tests/test_r3a.py`（3 項：ban 結構斷言＋proposal 結構＋draft 解鎖狀態）。pytest＋ruff 綠＋commit 後 **idle 等 Qoder 簽核，唔入 R3b**。
