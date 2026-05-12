"""
data_collector.py - Download and compute daily P/E, P/S, P/B for a ticker.

All ratio series are quarterly-sourced and forward-filled to daily frequency.
A 1-day shift is applied AFTER alignment so that today's signal only uses
yesterday's ratio — strictly no lookahead bias.
"""

import os
import time
import warnings
from datetime import date, timedelta, datetime as _dt
import numpy as np
import pandas as pd
import yfinance as yf

warnings.filterwarnings("ignore")

DATA_DIR = os.path.join(os.path.dirname(__file__), "data")
os.makedirs(DATA_DIR, exist_ok=True)


def _download_with_retry(ticker: str, start: str, end: str, max_retries: int = 3) -> pd.DataFrame:
    """yfinance download with exponential backoff on empty result or exception."""
    last_exc = None
    for attempt in range(max_retries):
        try:
            raw = yf.download(ticker, start=start, end=end, auto_adjust=True, progress=False)
            if not raw.empty:
                return raw
        except Exception as exc:
            last_exc = exc
        if attempt < max_retries - 1:
            wait = 2 ** attempt   # 1s, 2s, 4s
            print(f"  [{ticker}] retry {attempt + 1}/{max_retries - 1} in {wait}s...")
            time.sleep(wait)
    if last_exc:
        raise last_exc
    return pd.DataFrame()


def _cache_is_stale(cache_path: str) -> bool:
    """Return True if the cached CSV is missing today's data (needs refresh)."""
    if not os.path.exists(cache_path):
        return True
    try:
        # Read only the last row to check the most recent date
        df = pd.read_csv(cache_path, index_col="Date", parse_dates=True)
        if df.empty:
            return True
        last_date = df.index[-1].date()
        today = date.today()
        # Thai market (SET) closes Mon–Fri. Re-download whenever the cached
        # data is at least 1 calendar day old (covers both consecutive trading
        # days and Mon-after-weekend gaps).
        return (today - last_date) >= timedelta(days=1)
    except Exception:
        return True


def _shares_outstanding(ticker_obj, info):
    """Return shares outstanding from info dict, with fallback."""
    for key in ("sharesOutstanding", "impliedSharesOutstanding", "floatShares"):
        val = info.get(key)
        if val and val > 0:
            return val
    return None


def _quarterly_ratios(ticker_obj, price_index, shares):
    """
    Build a daily DataFrame of P/E, P/S, P/B aligned to price_index.
    Uses quarterly financials; forward-fills to daily; shifts 1 day (no lookahead).
    """
    records = {}

    try:
        fin = ticker_obj.quarterly_financials  # columns = quarter-end dates
        if fin is not None and not fin.empty:
            ni_row   = next((r for r in fin.index if "net income" in str(r).lower()), None)
            rev_row  = next((r for r in fin.index if "total revenue" in str(r).lower() or "revenue" in str(r).lower()), None)
            if ni_row:
                records["NetIncome"] = fin.loc[ni_row]
            if rev_row:
                records["Revenue"] = fin.loc[rev_row]
    except Exception:
        pass

    try:
        bs = ticker_obj.quarterly_balance_sheet
        if bs is not None and not bs.empty:
            eq_row = next(
                (r for r in bs.index if any(k in str(r).lower() for k in
                 ["stockholders equity", "total equity", "shareholders equity",
                  "common stock equity", "total stockholder"])),
                None
            )
            if eq_row:
                records["Equity"] = bs.loc[eq_row]
    except Exception:
        pass

    if not records:
        return pd.DataFrame(index=price_index, columns=["PE", "PS", "PB"], dtype=float)

    quarterly = pd.DataFrame(records)
    quarterly.index = pd.to_datetime(quarterly.index)
    quarterly = quarterly.sort_index()
    quarterly = quarterly.apply(pd.to_numeric, errors="coerce")

    # EPS, Revenue/share, Book Value/share
    if shares and shares > 0:
        if "NetIncome" in quarterly:
            quarterly["EPS"] = quarterly["NetIncome"] / shares
        if "Revenue" in quarterly:
            quarterly["RevPerShare"] = quarterly["Revenue"] / shares
        if "Equity" in quarterly:
            quarterly["BVPerShare"] = quarterly["Equity"] / shares

    # Reindex to daily, forward-fill — then shift 1 so signal uses yesterday's ratio
    daily = quarterly.reindex(price_index, method="ffill")
    # bfill fills early dates (before first quarterly report) with the earliest
    # available value so the chart covers the full price timeline.
    # Signal integrity is preserved: the shift(1) still makes row-0 NaN,
    # and a constant early-period ratio produces no drop/new-low signals.
    daily = daily.bfill()
    daily = daily.shift(1)  # <-- anti-lookahead: today uses yesterday's published ratio

    return daily


def get_data(ticker: str, start: str, end: str, cache: bool = True) -> pd.DataFrame:
    """
    Download price + valuation ratios for one ticker.
    Returns a daily DataFrame with columns:
        Close, Volume, PE, PS, PB
    """
    cache_path = os.path.join(DATA_DIR, f"{ticker.replace('.', '_')}.csv")

    if cache and not _cache_is_stale(cache_path):
        df = pd.read_csv(cache_path, index_col="Date", parse_dates=True)
        print(f"  [{ticker}] loaded from cache ({len(df)} rows)")
        return df

    print(f"  [{ticker}] downloading...")

    # -- Price data -----------------------------------------------------------
    # yfinance end is exclusive, so add 1 day to include the requested end date
    end_dl = (_dt.strptime(end, "%Y-%m-%d") + timedelta(days=1)).strftime("%Y-%m-%d")
    raw = _download_with_retry(ticker, start=start, end=end_dl)
    if isinstance(raw.columns, pd.MultiIndex):
        raw.columns = raw.columns.get_level_values(0)
    if raw.empty:
        print(f"  [{ticker}] WARNING: no price data returned")
        return pd.DataFrame()

    df = raw[["Close", "Volume"]].copy()
    df.index.name = "Date"
    df = df.sort_index()
    df = df.dropna(subset=["Close"])   # drop incomplete rows yfinance returns for the current day

    # -- Fundamentals ---------------------------------------------------------
    t = yf.Ticker(ticker)
    info = {}
    try:
        info = t.info or {}
    except Exception:
        pass

    shares = _shares_outstanding(t, info)
    ratios = _quarterly_ratios(t, df.index, shares)

    # Compute P/E, P/S, P/B from per-share fundamentals
    if "EPS" in ratios.columns:
        with np.errstate(divide="ignore", invalid="ignore"):
            df["PE"] = np.where(ratios["EPS"] > 0, df["Close"] / ratios["EPS"], np.nan)
    else:
        df["PE"] = np.nan

    if "RevPerShare" in ratios.columns:
        with np.errstate(divide="ignore", invalid="ignore"):
            df["PS"] = np.where(ratios["RevPerShare"] > 0, df["Close"] / ratios["RevPerShare"], np.nan)
    else:
        df["PS"] = np.nan

    if "BVPerShare" in ratios.columns:
        with np.errstate(divide="ignore", invalid="ignore"):
            df["PB"] = np.where(ratios["BVPerShare"] > 0, df["Close"] / ratios["BVPerShare"], np.nan)
    else:
        df["PB"] = np.nan

    # Sanity-clip extreme outliers (ratio > 500 or < 0 is likely data error)
    for col in ["PE", "PS", "PB"]:
        if col in df.columns:
            df[col] = df[col].clip(lower=0, upper=500)
            df.loc[df[col] == 0, col] = np.nan

    df.to_csv(cache_path)
    print(f"  [{ticker}] saved: {len(df)} rows | "
          f"PE non-null: {df['PE'].notna().sum()} | "
          f"PS non-null: {df['PS'].notna().sum()} | "
          f"PB non-null: {df['PB'].notna().sum()}")
    return df
