# M2 交付報告：條件庫＋預註冊 registry（執行側 GLM 5.3）

依 M2 開工令＋plan-v1.1 §3（主副分層更新版）＋v1.2 裁決。M0/M1/M1b commits：`5e987ff`／`4a6af73`／`e311304`。

## 1) Ruling D 執行：1989-06-05 人手抽核（M3 前完成）——**核唔到，判定壞點**

- 歷史記錄：NYT 1989-06-05 報導 HSI **收市 2,265（−15.3% vs 06-02）**，日內低位 ~2,086（−22%）；百度/Wiki 十大單日升幅榜最大＝**1997-10-29 +18.82%**，1989-06-05 唔在榜。
- Cache 實際值：**2,093.6（−21.75%）**≈日內低位，唔係官方收市 → Yahoo 疑似將 panic low 當收市。
- 現代時期對照：cache 嘅 1997-10-29 +18.82%、2008-10-28 +14.35%、2008-01-23 +10.72% 同官方榜**完全一致** → 問題只集中喺 2013 前（sina 未覆蓋）單一源年代。
- **Errata**：m1-report.md §2 寫「1989-06-05 +21.75%」——符號錯（top10 表係 abs 值，當時推錯正負）。該錯唔影響 M1 其他結論（1987/1997/2007 年末水平核對獨立成立）。
- 處置（照 ruling D 預定協議）：**flag＋剔除敏感性，唔手改價格**，已鎖入 registry `data_gates.manual_flags`；M3 event study／WF fold／headline slice 一律排除該日並報 with/without-exclusion 敏感性。

## 2) Registry（`features/registry.yaml` v2.0.0，sha256 鎖）

- 鎖：sha256 `d1c8fdfe…`（`features/registry.lock.json`），`tests/test_registry.py` 強制驗證；任何改動要 bump version＋Qoder 簽核。
- **主指標 17 條**（entry-priority family）：MA10/20×3、MA20/50×3、RSI9×4、MACD×3、BB %B回歸×2、BB squeeze×2。
- **副指標 18 條**（role=filter）：Stoch14×2、CCI20×2、WR14×2、Donchian20×2、ATR% expanding×2、ADX14、EMA10/30×2、MA200 斜率、vol200 expanding×2、price vs MA200×2。
- **鎖定紀律**：RSI9＋兩個 MA 對 locked=true，**永唔入搜索網格**（測試斷言）；MACD/BB 默認參數預註冊＋**細網格高原檢查**（各 5 個鄰參數、含默認本身、3≤格數≤6 斷言）。
- **量能家族剔除**（§3）寫死喺 rules。
- **data_gates（ruling C 而家鎖死，M4 唔准改）**：>50bp 對帳 gate（yf vs sina）→ 用二源收市＋逐行寫 `report/gate-log.jsonl`（date/兩價/diff_bp/action/source_pair），no_silent_drop=true；known_flags 2015-01-02＋2023-08-25；manual_flags 1989-06-05。
- **cost_assumptions（v1.2）**：short-fee 三 anchors＝3yr headline 1.0%／WF default 2.5%／pessimistic 3.0%，敏感性 0.5–3.0%（含三 anchors，測試斷言）；成本單邊 0.1% 基線＋0.05–0.3% 敏感性；S1 t+1 open、其餘 t+1 close＋開市vs收市維度。
- **search_protocol**：primary 先入場、secondary 只做過濾、beam ≤4、selection validation-only、test-once。

## 3) Features 層實作

- 指標原語搬到 `features/indicators.py`（主五件＋副件：stoch/CCI/WR/Donchian/ATR/ADX/EMA/expanding 百分位/rolling vol）；`backtest/indicators.py` 變 re-export shim——**m1b 代碼同測試零改動照綠**。
- `features/conditions.py`：32 個 kind dispatcher，統一保證——嚴格向後（Donchian/slope 用 shift(1)）、regime 用 **expanding percentile only**、warm-up 硬剪（`out.iloc[:warmup]=False`）、輸出 bool 無 NaN。
- warm-up 預註冊：MA200 家族 210–230 日、vol200 expanding 百分位 420 日（=200 rolling+200 expanding min_periods）。

## 4) 測試電池（pytest 58/58 綠，ruff 全過）

| 檔案 | 數 | 內容 |
| --- | ---: | --- |
| test_conditions.py | 12 | **no-lookahead 電池**：全部 35 條 registry 條件 ×（未來 mutate×3＋未來 shuffle）→ 過去信號必須不變；warm-up 全 False 斷言；已知答案（Donchian 嚴格升勢全 True、MA200 斜率、Stoch/WR 超賣、CCI/ADX 強趨勢、expanding 百分位唔會早過 warmup 起旗、RSI 潛水、BB 破帶＋squeeze 觸發） |
| test_registry.py | 12 | 鎖 hash 驗證、unique ids、kind 全實作、**主指標=用戶五件套斷言**、locked=RSI9+MA 對（10 條）且永不入 grid、grid 含默認＋細格、gates 鎖死（1989-06-05 剔除 action 斷言）、cost anchors 同代碼常數一致、search_protocol、secondary 全 filter、**35 條全部喺真實 ^HSI cache 上 buildable** |
| 其餘（M0/M1/M1b 累積） | 34 | smoke、cache hash、short-leg（+v1.2 anchors 一致性測試）、tr_proxy、calendar、integrity、engine 手算、indicators——全部保持綠 |

## 5) v1.2 成本修訂落碼＋m1b 快照披露

- `data/short_leg.py`：`FEE_ANCHORS={1.0%, 2.5%, 3.0%}`、`FEE_ANNUAL_DEFAULT=2.5%`（WF default）、敏感性 0.5–3.0%；`FEE_M1_SNAPSHOT=1.25%` 釘死俾 `ops.m1_integrity.py`——**已交付 M1 報告保持可複現**（m1_integrity 用快照值，唔會 float）。
- m1b（已 commit）用 1.25% 屬 v1.1 快照；v1.2 對 3yr headline 改用 1.0% anchor → long-short 行約靚 **+0.25%/yr×短倉曝光**（S2 LS 曝光 0.5–0.7 → 3 年 +0.4~0.5pp 總回報），方向只會令 LS 稍好、**唔改變任何 m1b 結論**（decay/擠壓/執行時點發現全部照舊成立）。照紀律：成本假設唔係揀模對象，m1b 唔重跑、只披露。

## 6) 未決／下一步

- **未入 M3**（event study 未開工）；M3 開工令要求：horizon 網格 [3,5,10,20,60,120,250]、短 horizon NW t-stat、**長 horizon（≥60日）非重疊事件＋有效 N＋FDR**、1989-06-05 排除＋敏感性、>50bp gate log 落實、全歷史窗口。
- 建議 Qoder 同步 plan-v1.md §9 費率段（v1.2 anchors）以保持 plan/registry 一致。
