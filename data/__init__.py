"""Data layer: fetchers, parquet cache, trading calendar, integrity checks.

M1 scope per plan-v1.1 §2/§8/§9:
- yfinance primary (^HSI, 2800.HK, 7300.HK), stooq cross-check, akshare optional
- parquet cache + sha256 manifest (hash regression fixture)
- coverage/gap/open-price quality checks; short-leg synthesizer (daily -1x reset)
"""
