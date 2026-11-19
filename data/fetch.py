"""Source fetchers for M1 (plan-v1.1 §2): yfinance primary, stooq cross-check, akshare optional.

All fetchers return a normalized daily frame:
    index    : tz-naive normalized DatetimeIndex, sorted, unique
    columns  : open/high/low/close/adj_close/volume (float64, missing source cols = NaN)

Rows with NaN close are dropped. No cleaning happens here; data/integrity.py is
the single place that flags data problems for the report.
"""

import io
import urllib.parse
import urllib.request

import pandas as pd

STOOQ_DAILY_URL = "https://stooq.com/q/d/l/?s={symbol}&i=d"
_UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) hsi-quant/0.1"}
_NORMAL_COLS = ["open", "high", "low", "close", "adj_close", "volume"]

# akshare column alias map (optional third source; may return Chinese headers)
_AK_ALIASES = {
    "date": "Date", "Date": "Date", "日期": "Date", "time": "Date",
    "open": "Open", "Open": "Open", "开盘": "Open", "开盘价": "Open",
    "high": "High", "High": "High", "最高": "High", "最高价": "High",
    "low": "Low", "Low": "Low", "最低": "Low", "最低价": "Low",
    "close": "Close", "Close": "Close", "收盘": "Close", "收盘价": "Close",
    "volume": "Volume", "Volume": "Volume", "成交量": "Volume",
}


def _normalize(raw: pd.DataFrame, date_col: str) -> pd.DataFrame:
    df = raw.rename(columns={date_col: "date"})
    s = pd.to_datetime(df["date"])
    if s.dt.tz is not None:
        s = s.dt.tz_convert(None)
    df["date"] = s.dt.normalize()
    df.columns = [str(c).strip().lower().replace(" ", "_") for c in df.columns]
    df["close"] = pd.to_numeric(df["close"], errors="coerce")
    df = df.dropna(subset=["close"]).sort_values("date")
    df = df.drop_duplicates(subset="date").set_index("date")
    return df.reindex(columns=_NORMAL_COLS)


def fetch_yf(symbol: str, period: str = "max") -> pd.DataFrame:
    """yfinance daily bars; auto_adjust=False keeps raw OHLC plus explicit Adj Close."""
    import yfinance as yf

    raw = yf.download(symbol, period=period, auto_adjust=False, progress=False, threads=False)
    if raw is None or len(raw) == 0:
        raise RuntimeError(f"yfinance returned no rows for {symbol}")
    if isinstance(raw.columns, pd.MultiIndex):
        raw.columns = raw.columns.get_level_values(0)
    raw = raw.reset_index()
    date_col = "Date" if "Date" in raw.columns else raw.columns[0]
    return _normalize(raw, date_col)


def fetch_stooq(symbol: str) -> pd.DataFrame:
    """stooq.com daily CSV download; close is the reconciliation column."""
    url = STOOQ_DAILY_URL.format(symbol=urllib.parse.quote(symbol))
    req = urllib.request.Request(url, headers=_UA)
    with urllib.request.urlopen(req, timeout=60) as resp:
        text = resp.read().decode("utf-8", errors="replace")
    if not text.strip() or "No data" in text or "Brak danych" in text:
        raise RuntimeError(f"stooq returned no data for {symbol}")
    df = pd.read_csv(io.StringIO(text))
    if "Close" not in df.columns:
        raise RuntimeError(f"stooq unexpected columns for {symbol}: {list(df.columns)}")
    return _normalize(df, "Date")


def fetch_akshare(symbol: str = "HSI") -> pd.DataFrame:
    """Optional third source. akshare is NOT a locked dependency; failure is non-fatal."""
    import akshare as ak

    last_err: Exception | None = None
    for fn_name in ("index_hk_daily_sina", "index_hk_daily_em"):
        fn = getattr(ak, fn_name, None)
        if fn is None:
            continue
        try:
            raw = fn(symbol=symbol)  # type: ignore[misc]
        except Exception as exc:
            last_err = exc
            continue
        raw = raw.rename(columns=_AK_ALIASES)
        if "Date" not in raw.columns or "Close" not in raw.columns:
            last_err = RuntimeError(f"{fn_name}: unexpected columns {list(raw.columns)}")
            continue
        return _normalize(raw, "Date")
    raise RuntimeError(f"akshare: no working HSI fetcher (last error: {last_err!r})")
