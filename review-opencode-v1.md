# HSI 方案 Review（執行側反提案 v1）

## 1) 致命缺陷與修正
- **數據**：yfinance ^HSI 未必有 1987 起完整日線，品質存疑 → M1 先做三源（yfinance/stooq/akshare）交叉對帳，以實際覆蓋定起點，唔好預設 1987。基準除註明股息拖曳外，應用合成 total-return 代理（約 3–4%/yr）先公平。
- **Lookahead**：草案「top 3 用 validation PF＋**test Sharpe** 揀」＝用 test 選模，污染樣本，係最嚴重錯誤 → 揀模只准 validation，test 全程只碰一次。embargo 不足：L 桶 horizon 達 250 日，walk-forward 邊界要 purge ≥ 250 日。regime 百分位必須 expanding-only；MA200 warm-up 前 200 日不入樣。
- **過擬合**：NW t-stat 救唔到重疊樣本有效樣本量塌縮（250 日 forward、~7000 日 → 有效 N≈28）→ 長 horizon 改非重疊事件，同報有效 N＋FDR；beam 總嘗試數必須記錄並入 deflated Sharpe 校正。「跨年代穩定」要量化（如四個年代子期全部同號、≥2 期顯著）。
- **成本／執行**：t 收市出信號、t+1 **收市**執行對 3 日桶會食晒成個 edge → S 桶改 t+1 開市執行（引擎要加 open 價同隔夜 gap）。
- **Horizon**：S 桶 3 日–3 個月太闊，3 日動量同 60 日趨勢係唔同動物 → 拆 S1（3–10日）／S2（10–60日）／S3（60–250日），各自出 top。

## 2) 執行側補充
- **模組**：data（多源 fetcher、parquet cache、交易日曆、integrity）→ features（指標庫＋condition registry（YAML 預註冊＋版本鎖）＋warm-up）→ research（event study、統計層、beam search、walk-forward orchestrator）→ backtest（自寫 numpy 向量化引擎、成本、metrics）→ report → ops（每日增量＋信號 script）。
- **Stack**：Python 3.11＋uv、pandas/numpy、pyarrow、statsmodels（NW）、scipy、matplotlib、pytest＋ruff。自寫引擎為可審計性，唔用 vectorbt。
- **測試**：指標用合成數據驗已知答案；no-lookahead 斷言＝shuffle 未來數據後信號必須不變；玩具情景手算核對引擎；parquet hash 回歸測試。
- **Compute/quota**：event study＝~100 條件×7 horizon×9000 日＝分鐘級；beam 數萬組合×WF 折≈本地 1–3 小時，**唔使雲端 batch**。model quota 主要耗喺編排/review/報告，估每 milestone 1–2 個長 session，M4 最多，唔會爆。

## 3) 反對嘅點
1. 用 test Sharpe 參與揀模（樣本污染）。
2. embargo 無按最長 horizon purge。
3. NW 令長 horizon 統計效力虛高。
4. t+1 收市執行令 S 桶回測失真。
5. 指數成交量「低權重」唔夠果斷 → v1 應直接剔除量能條件。

## 4) 里程碑
M1–M5 確認，修訂：M1 加三源對帳＋覆蓋報告；M2 加 registry 鎖定；M3 加有效 N＋FDR；M4 揀模只准 validation、purge 250 日、記錄總嘗試數；M5 信號 script 加 dry-run 監控＋kill-switch 準則。另加 M0（半日）：環境與 repo 規範。

## 5) 要用戶決定
1. 可交易工具：2800.HK／期貨／純指數 paper？
2. S 桶改 t+1 開市執行，接受嗎？
3. 只做 long-flat，定係容許 long-short？
4. 量能條件 v1 剔除，確認？
5. 基準用合成 total-return？
6. test「只碰一次」協議＋成分股 phase 2，確認？
