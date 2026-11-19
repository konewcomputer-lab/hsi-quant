# HSI 回測＋條件挖掘方案 v1（Qoder × OpenCode GLM 5.3  converged）

來源：plan-qoder-v0.md（Qoder 草案）＋ review-opencode-v1.md（OpenCode 反提案）＋ 本輪 Qoder 裁決。
狀態：待用戶決定 §7 三項後鎖版開工。

## 1) 目標與桶
- 標的：^HSI 日線；可交易代理待用戶揀（2800.HK ETF／HSI 期貨／純指數 paper）
- **回測報告窗口＝最近 3 年（用戶指示 2026-11-19，約 2023-11–2026-11）**；
  條件挖掘／event study／walk-forward 仍用全歷史（3 年 L 桶獨立交易太少，挖條件會過拟合）；
  3 年 L 桶報告須標明置信區間／僅供參考
- 研究桶：S1=3–10日、S2=10–60日、S3=60–250日、L=250日以上至1年持有
  （OpenCode 提議拆 S；Qoder 接受，但最終 strategy card 映射返用戶兩桶：短中線=S1+S2+S3、中長線=L）
- 產出：每桶 top 3 可解釋 condition 組合＋稳健性報告＋每日信號 script（dry-run＋kill-switch）

## 2) 數據（M1）
- 三源交叉對帳：yfinance／stooq／akshare；以實際覆蓋定起點，唔預設 1987
- parquet cache＋hash 回歸測試＋交易日曆＋缺口/異常檢查
- 基准：^HSI 價格指數買持（披露股息拖曳）＋ **2800.HK 復權收市作真實 total-return 代理**
  （Qoder 反對合成 3–4%/yr 假設：有真實復權數據就用真實；M1 驗證復權覆蓋，唔得先退合成並標明）
- 切分：train/validation/test 按年代；walk-forward 滾動 5y→1y；**purge/embargo ≥250 日**（最長 horizon）
- regime 百分位 expanding-only；MA200 warm-up 前 200 日不入樣

## 3) 條件庫（M2）
- 預註冊 YAML registry＋版本鎖＋hash；參數網格細而固定
- **主指標（用戶指定 2026-11-19）**：RSI(9)、MA10/20 交叉、MA20/50 交叉、MACD(12/26/9)、
  保力加通道(20, 2σ)——baseline 策略同組合搜索優先围绕主指標
- **副指標（都可以用）**：Stochastic、CCI、Williams %R、Donchian、ATR 百分位、ADX、
  EMA 變體、regime filter（MA200 斜率、波動百分位）等——作輔助/過濾條件
- 參數：用戶已鎖 RSI=9、MA 對=10/20 同 20/50；MACD/保力加用預註冊默认＋細網格做高原檢查
- 趨勢／動量／波動／regime 四族；**v1 剔除量能條件**（指數成交量不可靠，OpenCode 提議、Qoder 接受）
- 指標單元測試：合成數據已知答案＋no-lookahead 斷言（shuffle 未來數據信號必須不變）

## 4) 挖掘與統計（M3/M4）
- Event study：forward horizons [3,5,10,20,60,120,250]；短 horizon 用 NW t-stat；
  **長 horizon（≥60日）改非重疊事件**，報有效 N＋FDR（OpenCode 指出重疊樣本有效 N 塌縮，Qoder 接受）
- 跨年代穩定量化：四子期同號＋≥2 期顯著
- Beam search 2–4 條件組合；**記錄總嘗試數**入 deflated Sharpe 校正
- **揀模只准用 validation；test 全程只碰一次**（Qoder 承認 v0 用 test Sharpe 揀模係錯誤，接受修正）
- 參數高原檢查＋成本敏感性（單邊 0.05–0.3%）
- 篩選約束：S 桶 maxDD<15%、L 桶<25%；交易數 S≥100、L≥30

## 5) 回測引擎（M4）
- 自寫 numpy 向量化引擎（可審計，唔用 vectorbt）；玩具情景手算核對
- 執行：**S1 用 t+1 開市執行**（t 收市信號；OpenCode 指出 t+1 收市食晒 3 日 edge，Qoder 接受）；
  S2/S3/L 用 t+1 收市；**兩種執行模式都跑、報敏感性**（Qoder 補充：開市拍賣滑點較大，要量化）
- 成本：ETF 單邊 0.1% 基線；v1 無槓桿、long-flat（待用戶確認）
- 指標：CAGR/Sharpe/Sortino/maxDD/win rate/PF/平均持有日/曝光率/每筆分佈；equity PNG＋metrics JSON＋card MD

## 6) 里程碑與分工
- **OpenCode＝主力執行＋算力**（用戶明令）：寫碼、跑計算、報告；Qoder＝架構、review、否決、編排，唔搶執行
- M0（半日）環境＋repo 規範（uv、Python 3.11、pytest、ruff）
- M1 數據對帳 → M2 條件庫 → M3 event study → M4 搜索＋WF＋稳健性 → M5 cards＋信號 script
- 每 milestone：測試＋報告，Qoder review 否決權；OpenCode 執行
- Compute：本地分鐘至 1–3 小時（OpenCode 估算），**唔使雲端 batch 做計算**；
  model quota 耗喺編排/review/報告，估每 milestone 1–2 長 session
- 夜間 ops（增量更新＋重驗證＋信號）：可排 HKT 22:00；本地 cron 或雲端 batch 待用戶揀

## 7) 用戶已決（2026-11-19 鎖版 v1.1）
A. 可交易工具＝**2800.HK ETF**（long leg 用復權價）
B. 方向＝**Long-short**（short leg 見 §9）
C. 夜間 ops＝**本地 HKT 22:00 cron**（M5 後排；雲端能力實測後按用戶「做唔到就本地」規則改本地，見 §10）
（成分股：v1 只做指數，phase 2 另議；test-once 協議＋預註冊 hash 已雙方同意）

## 8) 執行口徑（OpenCode 最終確認綁定，Qoder 接受）
- 2800.HK 1999-11 先上市：2000 年前基准退合成 TR 並標明；validation/test 全覆蓋，headline 指標唔受影響
- 2800 唔只做基准：val/test 段 strategy leg 同步喺 2800 復權價行一次（追蹤誤差＋真實成本閉環）
- S1 揀模一律以 t+1 開市（較保守）為準，收市版只作敏感性；open 價質量檢查撥入 M1 sanity check
- 雙方確認 M0–M5，無反對；M0 待用戶開工令

## 9) Long-short 建模（用戶決 B 之後果，Qoder 補充、執行側須跟）
- Long leg＝2800.HK 復權價；Short leg＝**7300.HK 機制合成**：每日 -1x reset，
  r_short(t) = -r_^HSI(t) - 日費率（年費＋swap 假設 1.0–1.5%/yr，預註冊）
- 跨日持有 short 有 volatility decay（路徑依賴）：引擎必須逐日 compounding 模擬，
  唔准用「裸空頭＝-指數累積回報」簡化；L 桶 short 嘅 decay 可能食晒 edge——呢個係發現，唔係 bug
- 成本：short leg 單邊佣+滑點 0.1%＋每日 reset 摩擦；**v1.2 修訂（M1 實證後）**：
  reset 費 regime-conditional anchor——全歷史 WF default 2.5%/yr、3 年 headline 1.0%/yr（2023+ 實證 0.82% 上浮）、
  敏感性電池 0.5–3.0%/yr；三 anchor 同步報告（成本假設修訂，非揀模對象，已披露）
- M1 交付 short-leg 合成器＋單元測試（已知路徑手算核對 decay）
- 若 M4 發現 short leg 全桶無稳健 edge，如實報告，唔硬砌

## 10) 雲端能力實測（2026-11-19，QCA probe session sess_00vxwhx906dxc0q1lih5）
- Qoder 雲端：✓ 可自主執行（cloud session 實跑 Bash）；egress 實測：opencode tunnel→401（可達）、
  opencode.ai→200、Yahoo→429（可達、限速）
- OpenCode 雲端：✗ 無官方 cloud runtime；server 只喺安裝機運行。
  全雲方案＝QCA sandbox 裝 opencode binary＋遷移 opencode-go 訂閱 credentials：未驗證＋credential 風險，不採用
-  hybrid（雲 Qoder 經 tunnel 指揮本地 opencode）技術可行，但 22:00 要 PC 開住，且唔慳 quota
- 用戶規則「做唔到就本地」→ 執行全本地；夜間 ops 本地 HKT 22:00 cron（M5 後）
- 離峰慳錢備註：計算本地免費；GLM 5.3 屬 $500 訂閱 quota，未見時段差異定價；
  雲端編排唔會減少 quota 消耗——「離峰慳錢」前提本身未證實