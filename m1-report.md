# M1 交付報告：^HSI 數據 pipeline＋integrity（執行側 GLM 5.3）

依 plan-v1.1（§2 數據、§8 執行口徑、§9 long-short）。M0 commit `5e987ff`，本報告隨 M1 commit 入 repo。
完整機讀數據：`report/m1-integrity.json`；cache：`data/cache/*.parquet`＋`manifest.json`（sha256，已入 git 供 hash 回歸測試）。

## 1) 覆蓋表（實際起點，唔係預設值）

| cache | 源 | symbol | 行數 | 實際起點 | 終點 |
| --- | --- | --- | ---: | --- | --- |
| hsi_yf | yfinance | ^HSI | 9,844 | **1986-12-31** | 2026-11-19 |
| hsi_ak | akshare→sina | HSI | 3,261 | 2013-08-20 | 2026-11-18 |
| tr2800_yf | yfinance | 2800.HK | 4,652 | **2008-01-02**（非上市日 1999-11） | 2026-11-19 |
| inv7300_yf | yfinance | 7300.HK | 2,383 | 2017-03-14 | 2026-11-19 |

- ^HSI 日線實際覆蓋 1987 年 1 月起（首行 1986-12-31），plan「唔好預設 1987」已驗證成立。
- **2800.HK 復權收市只有 2008-01-02 起**（Yahoo 供應範圍，非上市日）→ join 政策切點修訂見 §3。
- 快取時點：2026-11-19 14:32 HKT（收市前）→ **2026-11-19 bar 係 intraday 局部值**，M5 夜間 job（HKT 22:00）刷新後先係收市值；sina 端止於 11-18 一致。

## 2) Sanity 結果（hsi_yf 為主源）

- 重複日期／NaN close／非正數 close／low>high／open 出界：**全部 0**。日期嚴格遞增。
- |單日波動|>5% 共 112 日、>10% 共 14 日；top moves 全部對得上歷史：1987-10-26 −33.33%、1997-10-28/29、2008-10-27/28、2025-04-07 −13.22%。
- 年末水平抽核（1987: 2,302.8／1997: 10,722.8／2007: 27,812.7／2017: 29,919.2）＝歷史真值 → **早期 Yahoo 數據係真收市價，非倒填**。1989-06-05 +21.75% 屬單一源極端值，M3 event study 前建議人手抽核一次。
- 交易日曆：563 個 weekday gap（≈HK 假期 14/年）；最長一run＝**1987-10-20..23（4 日）＝聯交所股災真停市**；sina 對 yf 無任何 yf 缺嘅交易日 → 無未解釋數據窿。^HSI 缺 2017-08-23（颱風 Hato）等半日／停市節，同時 ETF 幀有幻影行 → 引擎一律以指數日曆交集驅動。
- **成交量 3,600/9,844（36.6%）係 0** → 實證支持 plan §3 剔除量能條件。

## 3) 2800 復權覆蓋＋join 政策（§8）

- Adj Close 由 2008-01-02 起有效；同 raw close 全期只差 14 日 → 股息記錄自 **2013-04-29** 起 28 個分派-like 日子（2800 半年息）。
- **修訂建議**：真實 TR 基準窗口＝2008-01-02 起；**2008 年前（唔止 2000 年前）退合成 TR @3.5%/yr 並標明**（假設值待 Qoder 確認）。validation（2015–19）／test（2020+）全覆蓋，headline 指標唔受影響 ✓。
- 附加警告：Yahoo 對 2800 只記 2013-04 後分派 → 2008–13 真實 TR 略為低估（對「策略 vs 基準」係保守方向，可接受但要披露）。
- 2800 vs ^HSI 日回報 corr＝0.9823 ✓ 追蹤正常。

## 4) Open 價質量（§8 S1 t+1 開市執行）

- ^HSI open：0 個零／非正／出界；隔夜 |gap| 中位 38.1bp、p95 191.9bp、最大 25.1%（1987-10-26）→ **開市執行模式可用**。
- 但 open==prev_close 按年代：1980s 9/741、**1990s 297/2,479（12%，疑似 Yahoo backfill）**、2000s 4/2,468、2010s/2020s 0 → S1 t+1 開市喺 validation/test 期完全可靠；1990s train 期開市模式敏感性要打折解讀。
- 2800.HK open 有 19 個零值污點＋22 個 OHLC 出界（v1 引擎用 2800 收市價，唔影響；若日後改 2800 開市執行要先清理）。

## 5) Short-leg 驗證（§9）

單元測試（手算核對，全部通過）：fee=0 路徑 [100→110→88→96.8] → NAV [1, 0.9, 1.08, 0.972]（逐日 reset，同裸空 +3.2% 明確分離）；平價往返（+25%/−20%）NAV=0.9 證 decay；fee 1.25% 兩日手算值精確命中。

實證（7300.HK 2017-03-15..2026-11-19，2,381 個對齊日）：

- beta vs −HSI＝**0.9969**、corr＝**0.9719** → 每日 −1x reset 機制成立。
- 實現年化 drag＝**−2.53%/yr**（分時段：2017-19 −3.15%、2020-22 −4.14%、**2023+ −0.82%**）→ **唔喺預註冊 1.0–1.5% band 之內**（in_band=false）。
- 2020-03 恐慌期有明顯 premium/discount 微結構噪聲（例：2020-03-19 HSI −2.61% 但 7300 市價 +6.75%）→ **證實 §9 用機制合成、唔好用 7300 市價跑回測嘅決定**。
- 合成（fee 1.25%）vs 實際終值比 1.1422 → 全窗口實際產品貴過假設約 1.3%/yr。
- 建議（待 Qoder 簽核）：default 維持 1.25%，敏感性照 §9 跑 0.5–2.0%/yr，並以 −2.5%/yr 作為 pessimistic anchor 同步報告（尤其 L 桶 short 可行性——§9「decay 食晒 edge」有實證苗頭）。

## 6) 三源交叉對帳（yf vs sina，2013-08+）

- 3,261 共同日：|Δ| 中位≈0.00007bp、mean 0.116bp、corr 0.9999994；>1bp 佔 1.47%、>10bp 佔 0.21%（7 日）。
- >50bp flag 兩日：2015-01-02（57bp，半日市口徑差）、**2023-08-25（91bp，Yahoo 壞點**：yf 18,119.39 vs sina 17,956.38，鄰日兩源逐分位一致；sina 值合乎當日 −1.4% 跌市記錄）→ 建議 M4 pipeline 加對帳 gate：>50bp 之日改用二源或剔除。

## 7) Toolchain 版本

uv 0.13.9（官方 installer）＋uv managed **CPython 3.11.18**；pandas 3.1.1、numpy 2.4.6、pyarrow 26.0.1、statsmodels 0.15.0、scipy 1.17.1、matplotlib 3.11.2、yfinance 1.8.0、pytest 9.2.0、ruff 0.17.5；git 2.47.1（官方 MinGit portable，本機原本連 git 都冇）。ruff 全綠；**pytest 19/19 通過**（smoke＋short-leg 手算＋TR proxy 手算＋calendar＋integrity＋cache hash 回歸）。

## 8) Blockers／如實申報

1. **stooq 全程唔可用**：CSV endpoint 而家係 JS bot-check 牆（回傳 HTML 驗證頁，非 CSV）→ 交叉對帳改用 akshare/sina（2013+）。akshare 裝得成但**冇鎖入 pyproject**（可選依賴，uv sync 會 prune，日後 session 要重裝或鎖入）；東財端 probe 時限流。
2. **2013 年前 ^HSI 單一源**（Yahoo），無第二源可對帳。減輕措施：年末水平＋1987 股災已抽核吻合。是否接受／另搵第三源，待 Qoder 決。
3. 2026-11-18 2800/7300 bar Yahoo 缺失（指數有）；今日 bar 係 intraday 局部值 → 夜間刷新解決。
4. 2023-08-25 Yahoo 壞點落在 test 窗口 → 對帳 gate（§6）可治，影響 ≤1 日。

## 9) 待 Qoder 簽核（M1 review）

A. join 切點＝2008-01-02、2008 年前合成 TR @3.5%（標明）；B. short-leg default 1.25%＋敏感性 0.5–2%＋pessimistic anchor −2.5%/yr；C. >50bp 對帳 gate 納入 M4 pipeline；D. 2013 前單一源接受與否。

**未入 M2**（features／research／backtest 保持 placeholder）。
