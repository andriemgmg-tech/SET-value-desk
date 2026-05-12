"""
Step 2 - Define Signal
Primary: P/E compression over a quarterly window (63 trading days).
Fallback: price momentum lag (ASW underperforms benchmark over 20 days).
Saves: output/signals_ASW.csv
"""

import os
import numpy as np
import pandas as pd

DATA_DIR   = os.path.join(os.path.dirname(__file__), "data")
OUTPUT_DIR = os.path.join(os.path.dirname(__file__), "output")
os.makedirs(OUTPUT_DIR, exist_ok=True)

# -- Signal parameters (tune these) ------------------------------------------
# P/E compression signal (quarterly window, matches quarterly P/E reporting)
PE_WINDOW         = 63    # ~1 quarter in trading days
PE_DROP_THRESHOLD = 0.05  # P/E must drop >= 5% over PE_WINDOW days
PRICE_CHANGE_MAX  = 0.05  # price must move less than 5% over same window

# Momentum lag fallback signal (when P/E data is static/unavailable)
MOM_WINDOW        = 20    # trading days
MARKET_RISE_MIN   = 0.03  # benchmark rose >= 3% over MOM_WINDOW
ASW_LAG_MAX       = 0.01  # ASW moved less than 1% over same window

# Deduplication
MIN_GAP = 15  # minimum trading days between consecutive signals


# -- Load data ----------------------------------------------------------------

prices = pd.read_csv(os.path.join(DATA_DIR, "asw_prices.csv"), index_col="Date", parse_dates=True)
pe     = pd.read_csv(os.path.join(DATA_DIR, "asw_pe.csv"),     index_col="Date", parse_dates=True)

df = prices[["Close"]].join(pe[["PE"]], how="left").sort_index()

# Detect whether P/E data is historically meaningful (>1 unique value)
pe_unique = df["PE"].dropna().nunique()
pe_is_useful = pe_unique > 1
print(f"P/E unique values: {pe_unique}  -> {'using P/E signal' if pe_is_useful else 'using momentum fallback'}")

if pe_is_useful:
    # -- Primary signal: quarterly P/E compression ----------------------------
    print(f"Signal: P/E compression over {PE_WINDOW}-day window")

    df["pe_change"]    = df["PE"].pct_change(PE_WINDOW)
    df["price_change"] = df["Close"].pct_change(PE_WINDOW)

    df["signal"] = (
        (df["pe_change"] < -PE_DROP_THRESHOLD) &
        (df["price_change"].abs() < PRICE_CHANGE_MAX)
    ).astype(int)

    signal_desc = (
        f"P/E dropped >{PE_DROP_THRESHOLD*100:.0f}% over {PE_WINDOW} trading days "
        f"AND price changed <{PRICE_CHANGE_MAX*100:.0f}% over same window"
    )
    col_rename = {"pe_change": "pe_5d_change", "price_change": "price_5d_change"}

else:
    # -- Fallback signal: momentum lag ----------------------------------------
    print(f"Signal: momentum lag over {MOM_WINDOW}-day window")

    set50 = pd.read_csv(
        os.path.join(DATA_DIR, "set50_prices.csv"),
        index_col="Date", parse_dates=True
    )
    df = df.join(set50[["Benchmark_Close"]], how="left")

    df["asw_ret"]   = df["Close"].pct_change(MOM_WINDOW)
    df["bench_ret"] = df["Benchmark_Close"].pct_change(MOM_WINDOW)

    df["signal"] = (
        (df["bench_ret"] > MARKET_RISE_MIN) &
        (df["asw_ret"].abs() < ASW_LAG_MAX)
    ).astype(int)

    signal_desc = (
        f"Benchmark rose >{MARKET_RISE_MIN*100:.0f}% over {MOM_WINDOW} days "
        f"AND ASW moved <{ASW_LAG_MAX*100:.0f}% (ASW lagging market)"
    )
    df.rename(columns={"asw_ret": "pe_5d_change", "bench_ret": "price_5d_change"}, inplace=True)
    col_rename = {}


# -- Deduplicate: keep first signal in any MIN_GAP window --------------------

raw_dates = df.index[df["signal"] == 1].tolist()
deduped = []
last = None
for d in raw_dates:
    if last is None or (d - last).days >= MIN_GAP:
        deduped.append(d)
        last = d

df["signal"] = 0
if deduped:
    df.loc[deduped, "signal"] = 1

# -- Save ---------------------------------------------------------------------

out_cols = ["Close", "PE", "pe_5d_change", "price_5d_change", "signal"]
out_cols = [c for c in out_cols if c in df.columns]
out = df[out_cols].copy()
out.to_csv(os.path.join(OUTPUT_DIR, "signals_ASW.csv"))

signals_only = out[out["signal"] == 1]
print(f"\nSignal definition: {signal_desc}")
print(f"Raw signals (before dedup) : {len(raw_dates)}")
print(f"Signal events (after dedup): {len(signals_only)}")

if not signals_only.empty:
    print(f"First: {signals_only.index[0].date()}  |  Last: {signals_only.index[-1].date()}")
    print(signals_only.to_string())
else:
    print("WARNING: No signal dates found.")
    print("Consider relaxing thresholds at the top of this file.")
