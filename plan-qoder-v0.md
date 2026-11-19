# HSI 技術指標條件挖掘＋回測方案（Qoder 草案 v0）

## 目標
- 標的：恒生指數 ^HSI 日線（1987–今）；可交易代理＝2800.HK ETF／HSI 期貨（成本模型用）
- 兩個持有期桶：S 桶＝3日–3個月；L 桶＝3個月–1年
- 產出：可解釋嘅 condition 組合策略（入場／出場／regime filter）＋稳健性報告＋每日收市後信號 script

## 數據
- yfinance ^HSI 日線 OHLCV（後備：stooq／akshare）；parquet cache＋每日增量更新
- 注意：^HSI 係價格指數，L 桶要註明股息拖曳（長線會低估買持基准回報）
- 切分：train 1990–2014／validation 2015–2019／test 2020–今（含 2020 崩盤、2021–22 熊、2024–25 波動）
- Walk-forward：滾動 5 年 train → 1 年 test，train/test 之間加 embargo 防泄漏

## 指標與原子條件庫（預註冊，唔好釣魚）
- 趨勢：MA/EMA 交叉、價對 MA20/50/200 位置、MACD hist 符號/翻轉、ADX>25
- 動量：RSI 閾值/交叉、ROC、Stochastic K/D、CCI、Williams %R
- 波動：Bollinger %B、bandwidth squeeze、ATR 百分位、Donchian 突破
- 量能：OBV 斜率、量比（指數成交量可靠性存疑，標記低權重）
- Regime：MA200 斜率、200 日波動百分位（牛熊/高低波動開關）
- 每個條件＝布尔日序列；參數網格細而預註冊（例如 RSI 14 只試 30/40/60/70）

## 挖掘方法（反過拟合核心）
1. Event study：每個原子條件喺 [3,5,10,20,60,120,250] 日 forward return 對比無條件基線；
   重疊樣本用 Newey-West t-stat；只留跨年代穩定且顯著嘅 edge
2. 組合搜索：beam search 2–4 個條件 AND/OR 入場；出場＝固定持有期／反向信號／ATR trailing stop
3. 驗證：walk-forward＋參數高原檢查（鄰參表現相近）＋deflated Sharpe／按試過組合數做多重檢驗校正
   ＋成本敏感性（單邊 0.05–0.3%）
4. 篩選：每桶揀 top 3（validation profit factor＋test Sharpe＋回撤約束：S 桶 maxDD<15%、L 桶<25%；
   交易數下限 S≥100、L≥30；曝光率報告）

## 回測引擎
- 向量化日線 close-to-close：t 收市出信號、t+1 收市執行（杜絕 lookahead）
- 成本：ETF 單邊 0.1%（佣+滑點）；v1 無槓桿；期貨 roll cost 留 phase 2
- 指標：CAGR、Sharpe、Sortino、maxDD、win rate、profit factor、平均持有日、曝光率、每筆分佈
- 基准：^HSI 買持；輸出 equity curve PNG＋metrics JSON＋strategy card MD

## 執行里程碑（OpenCode 負責）
- M1 數據 pipeline＋cache＋sanity check（缺口/異常/復權）
- M2 指標條件庫＋單元測試（含 no-lookahead 斷言）
- M3 event study 報告（原子條件 edge 表）
- M4 組合搜索＋walk-forward＋稳健性電池
- M5 strategy cards＋每日信號 script
- 每個 milestone 交測試＋報告，Qoder review 後先入下一關

## 分工與算力
- Qoder：架構、review、稳健性否決權；OpenCode GLM 5.3：寫碼、跑、報告
- 回測計算＝本地 Python 向量化（分鐘級）；model quota 主要用於搜索編排／報告／review
- 如需要：HKT 22:00 離峰開雲端 batch（Qoder cloud agent＋opencode automation），夜間增量更新＋重驗證

## 風險與未決
- 指數成交量可靠性；價格指數股息拖曳；2019–20 結構性 regime 轉變；多重檢驗；ETF 追蹤誤差
- 未決：可交易工具揀 2800.HK／期貨／純指數 paper？成分股 phase 2 要唔要？