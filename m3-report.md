# M3 交付報告：全歷史 event study——原子條件 edge 表（執行側 GLM 5.3）

依 M3 開工令。方法預註冊喺 `research/m3_spec.yaml` v1.0.0（sha256 鎖 `16e4fb5a…`，`m3_spec.lock.json`＋測試強制）。**M3 只描述 edge，冇揀模、冇 beam；test-once 未消耗。**

## 1) 執行範圍與方法（全部預註冊）

- 樣本：^HSI 收市 **1986-12-31..2026-11-18**（9,843 日；2026-11-19 intraday 局部 bar 已剔除）。
- **>50bp gate 落實**：yf vs sina 對帳，2 日替換（`report/gate-log.jsonl` 逐行）：2015-01-02（57.2bp→用 sina 23,857.82）、2023-08-25（90.8bp→用 sina 17,956.38）。2013 前（sina 未覆蓋）單一源已披露。
- **1989-06-05 排除**：窗口 [t, t+h] 含該日嘅樣本行（事件＋基準兩邊）全部剔除；with/without 敏感性並列喺 JSON。
- 35 條件×7 horizon＝**245 tests**：h<60 用重疊窗口＋OLS+**NW-HAC（maxlags=h）**；h≥60 用**貪婪非重疊事件 vs 固定步長網格基準＋Welch t**（有效 N=事件數）。
- edge 口徑＝mean(y|cond)−mean(y|all)；**BH FDR** 全家族預註冊。
- 四子期（而家鎖死）：era1 1987–96／era2 1997–06／era3 2007–16／era4 2017–26；穩定＝四子期同號（每期 n≥5）＋≥2 期顯著（p<0.05）。

## 2) Headline 結果

| 指標 | 值 |
| --- | --- |
| 名義 p<0.05 | **12/245（4.9%——貼近純噪聲期望 5%）** |
| BH FDR 倖存（q<0.05） | **1**：`macd_cross_down` @ h=20 |
| 四子期穩定（§4 門檻） | **0/35**（任何 horizon） |
| Insufficient cells | 0（245 全部有效） |

**唯一 BH 倖存者細節**：`macd_cross_down` @20日——edge＝**−1.22%/20日**（MACD 死叉後嘅 20 日回報平均比無條件基準低 1.22%），NW t＝−3.92、名義 p＝8.7e-5、**q＝0.021**；四子期**符號全部「−」**（每個年代都係延續跌勢），但**只有 era1 顯著**→ 穩定門檻（≥2 期顯著）**不過** → 佢唔係「入圍策略」，只係 M4 組合搜索嘅自然第一入口候選（M4 揀模照紀律只准 validation）。

排除敏感性：最大影響喺 era1 事件少嘅長 horizon（例：`ma20_50_cross_down`@250 edge −4.2%→−1.4% 無排除版），**冇任何結論符號翻轉**，倖存者穩（t −3.92 vs 無排除 −3.96）。

## 3) 各 horizon 摘要（完整 245 格見 `report/m3-edge-table.json`）

| h | top \|t\|（條件） | stable | FDR 倖存 |
| --- | --- | --- | --- |
| 3 | bb_meanrev_short +3.15｜macd_cross_down −2.81｜donchian20_break_up +2.73 | 0 | 0 |
| 5 | macd_cross_down −2.60｜ma10_20_cross_down −2.35 | 0 | 0 |
| 10 | ma10_20_cross_down −2.74｜macd_cross_down −2.71 | 0 | 0 |
| 20 | **macd_cross_down −3.92** | 0 | **1（q=0.021）** |
| 60 | rsi9_state_below_30 +1.02 | 0 | 0 |
| 120 | bb_squeeze_long −1.57 | 0 | 0 |
| 250 | ma20_50_cross_down −0.63 | 0 | 0 |

## 4) 描述性型態（唔係揀模結論）

1. **跌勢延續家族最一致**：MACD/MA 死叉喺 h=3..20 全部負 edge、四子期同號「−」；但顯著性集中喺 era1（1987–96 高波動年代），era2–4 同號唔顯著——個 edge 可能係 80s-90s 波動驅動，regime filter（副指標）係 M4 驗證佢嘅自然路徑。
2. `bb_meanrev_short`@3 出**正** edge（+0.38%/3日）：上帶突破後 3 日仲升——即係話短線係突破延續、唔係均值回歸；「bb_meanrev」個名係策略意圖，數據唔支持 fade（副註：呢個正號同 m1b 窗口 BB %B回歸做長倉贏錢冇矛盾——m1b 係回歸下帶做長）。
3. **長 horizon 原子全滅**：h≥60 全部 |t|<1.6、q≈1——L 桶冇單條件 edge，符合預期（要靠組合/regime，或者根本冇）。
4. RSI9 超賣@60 edge +1.75% 但 era4 掉頭「−」——經典唔穩定。
5. 12/245≈5% 名義率＋只有 1 個過 BH：**呢張表大部分係噪聲**——呢個係反過擬合紀律想要嘅答案，唔係 pipeline 失敗。

## 5) 紀律與交付

- 揀模紀律：以上全部係**描述**；M4 beam 只可以用 primary 入場＋secondary 過濾，揀模只准 validation，test 只碰一次。`macd_cross_down@20` 唔因為「唯一倖存」而獲優待——M4 會照預註冊搜索空間跑，佢只係其中一個入口。
- 交付：`report/m3-edge-table.json`（每條件×horizon：edge、t/NW、有效 N、p、FDR q、四子期符號/顯著、with/without-exclusion）、`report/gate-log.jsonl`、`research/m3_spec.yaml`+lock、`research/event_study.py`、`ops/run_m3.py`、`tests/test_event_study.py`（10 項：BH 已知值、注入 edge 檢出、null 條件、非重疊貪婪、flag 窗口、gate 替換、era 邊界）。
- pytest **68/68 綠**、ruff 全過。**未入 M4**。
