"""
Step 1 - Load Data
Downloads ASW.BK price data, Thai market benchmark, and P/E ratios.
Saves: data/asw_prices.csv, data/set50_prices.csv, data/asw_pe.csv
"""

import os
import requests
import pandas as pd
import yfinance as yf
from bs4 import BeautifulSoup
from datetime import datetime

DATA_DIR = os.path.join(os.path.dirname(__file__), "data")
os.makedirs(DATA_DIR, exist_ok=True)

START = "2020-01-01"
END   = datetime.now().strftime("%Y-%m-%d")


# -- 1. ASW price data --------------------------------------------------------

print("Downloading ASW.BK price data...")
asw_raw = yf.download("ASW.BK", start=START, end=END, auto_adjust=True, progress=False)

if asw_raw.empty:
    raise RuntimeError("yfinance returned no data for ASW.BK. Check ticker or internet connection.")

if isinstance(asw_raw.columns, pd.MultiIndex):
    asw_raw.columns = asw_raw.columns.get_level_values(0)

asw = asw_raw[["Open", "High", "Low", "Close", "Volume"]].copy()
asw.index.name = "Date"
asw.to_csv(os.path.join(DATA_DIR, "asw_prices.csv"))

print(f"  ASW: {asw.index[0].date()} to {asw.index[-1].date()}  |  {len(asw)} trading days")
print(asw.head())


# -- 2. Benchmark data --------------------------------------------------------
# ^SET50 and ^SETI are not reliably available on free APIs.
# THD (iShares MSCI Thailand ETF, NYSE) is a liquid proxy for Thai large-caps
# and is commonly used in research when direct SET50 data is unavailable.

print("\nDownloading Thai market benchmark...")
benchmark_name = None
set50_raw = pd.DataFrame()

candidates = [
    ("^SET50", "SET50"),
    ("^SETI",  "SET Index"),
    ("^SET",   "SET Index"),
    ("THD",    "iShares MSCI Thailand ETF (THD)"),
]

for ticker, name in candidates:
    print(f"  Trying {ticker} ({name})...")
    raw = yf.download(ticker, start=START, end=END, auto_adjust=True, progress=False)
    if isinstance(raw.columns, pd.MultiIndex):
        raw.columns = raw.columns.get_level_values(0)
    if not raw.empty and len(raw) > 100:
        set50_raw = raw
        benchmark_name = name
        print(f"  OK: {name} - {len(raw)} rows")
        break
    else:
        print(f"  {ticker} returned {len(raw)} rows - skipping")

if set50_raw.empty:
    raise RuntimeError("Could not download any benchmark. Check internet connection.")

set50 = set50_raw[["Close"]].rename(columns={"Close": "Benchmark_Close"}).copy()
set50.index.name = "Date"
set50.to_csv(os.path.join(DATA_DIR, "set50_prices.csv"))

print(f"  {benchmark_name}: {set50.index[0].date()} to {set50.index[-1].date()}  |  {len(set50)} rows")
print(set50.head())


# -- 3. P/E ratio data --------------------------------------------------------

print("\nFetching ASW P/E ratio data...")
pe_df = pd.DataFrame()

# Primary: scrape SET website for quarterly P/E history
try:
    headers = {
        "User-Agent": (
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
            "AppleWebKit/537.36 (KHTML, like Gecko) "
            "Chrome/120.0.0.0 Safari/537.36"
        ),
        "Accept-Language": "en-US,en;q=0.9",
    }
    url = (
        "https://www.set.or.th/en/market/product/stock/quote/"
        "ASW/financial-statement/company-highlights"
    )
    resp = requests.get(url, headers=headers, timeout=15)
    resp.raise_for_status()

    tables = pd.read_html(resp.text)
    pe_table = None
    for t in tables:
        cols_lower = [str(c).lower() for c in t.columns]
        if any("p/e" in c or "pe" in c for c in cols_lower):
            pe_table = t
            break

    if pe_table is not None:
        pe_table.columns = [str(c).strip() for c in pe_table.columns]
        pe_col   = next((c for c in pe_table.columns if "p/e" in c.lower() or "pe" in c.lower()), None)
        date_col = next((c for c in pe_table.columns if any(k in c.lower() for k in ["date", "year", "quarter"])), None)
        if pe_col and date_col:
            pe_df = pe_table[[date_col, pe_col]].rename(columns={date_col: "Date", pe_col: "PE"})
            pe_df["Date"] = pd.to_datetime(pe_df["Date"], errors="coerce")
            pe_df = pe_df.dropna(subset=["Date", "PE"]).sort_values("Date").set_index("Date")
            print(f"  SET scrape succeeded: {len(pe_df)} P/E data points")
        else:
            print("  SET scrape: P/E column not identified in table")
    else:
        print("  SET scrape: no P/E table found")

except Exception as e:
    print(f"  SET scrape failed: {e}")

# Fallback: yfinance trailing P/E (single static value)
if pe_df.empty:
    print("  Falling back to yfinance trailing P/E...")
    try:
        info = yf.Ticker("ASW.BK").info
        trailing_pe = info.get("trailingPE") or info.get("forwardPE")
        if trailing_pe:
            pe_df = pd.DataFrame({"PE": trailing_pe}, index=asw.index)
            print(f"  yfinance trailing P/E: {trailing_pe:.2f} (static value broadcast to all dates)")
            print("  WARNING: This is static. Step 2 will use a momentum-based signal instead.")
        else:
            raise ValueError("No PE found in yfinance info")
    except Exception as e:
        print(f"  yfinance P/E fallback failed: {e}")
        pe_df = pd.DataFrame({"PE": float("nan")}, index=asw.index)
        print("  WARNING: No P/E data. Step 2 will use momentum signal.")

# Align to daily price index with forward-fill
if not pe_df.index.equals(asw.index):
    pe_daily = pe_df.reindex(asw.index, method="ffill")
else:
    pe_daily = pe_df

pe_daily.index.name = "Date"
pe_daily.to_csv(os.path.join(DATA_DIR, "asw_pe.csv"))

print(f"  P/E saved: {pe_daily['PE'].notna().sum()} non-null / {len(pe_daily)} rows")
print(pe_daily.head())


# -- 4. Summary ---------------------------------------------------------------

print("\n" + "=" * 60)
print("Data download complete.")
print(f"  asw_prices.csv   : {len(asw)} rows  ({asw.index[0].date()} to {asw.index[-1].date()})")
print(f"  set50_prices.csv : {len(set50)} rows  (benchmark: {benchmark_name})")
print(f"  asw_pe.csv       : {len(pe_daily)} rows")
print("=" * 60)
