"""
Step 3 — Event Study
Computes abnormal return (AR) and cumulative abnormal return (CAR) for each signal event.
Uses OLS market model: R_ASW = alpha + beta * R_SET50 estimated on pre-event window.
Bull/Bear classification: SET50 above/below its 200-day MA on signal date.
Saves: output/event_study_ASW.csv
"""

import os
import sys
import numpy as np
import pandas as pd
from statsmodels.regression.linear_model import OLS
from statsmodels.tools import add_constant

DATA_DIR   = os.path.join(os.path.dirname(__file__), "data")
OUTPUT_DIR = os.path.join(os.path.dirname(__file__), "output")

# ── Event study parameters ───────────────────────────────────────────────────
PRE_WINDOW   = 10    # trading days before signal (t-10)
POST_WINDOW  = 10    # trading days after signal  (t+10)
EST_WINDOW   = 100   # estimation window length (trading days)
MIN_EST_DAYS = 60    # skip event if fewer estimation days available


# ── Load data ────────────────────────────────────────────────────────────────

prices = pd.read_csv(
    os.path.join(DATA_DIR, "asw_prices.csv"),
    index_col="Date", parse_dates=True
)
set50 = pd.read_csv(
    os.path.join(DATA_DIR, "set50_prices.csv"),
    index_col="Date", parse_dates=True
)
signals = pd.read_csv(
    os.path.join(OUTPUT_DIR, "signals_ASW.csv"),
    index_col="Date", parse_dates=True
)

signal_dates = signals.index[signals["signal"] == 1].tolist()
if not signal_dates:
    print("No signal dates found. Writing empty event_study_ASW.csv and continuing.")
    empty_cols = [
        "event_id", "signal_date", "t_offset", "date", "R_ASW",
        "R_SET50", "expected_R", "AR", "CAR", "market_phase",
        "alpha", "beta"
    ]
    pd.DataFrame(columns=empty_cols).to_csv(os.path.join(OUTPUT_DIR, "event_study_ASW.csv"), index=False)
    print("Saved empty event_study_ASW.csv")
    sys.exit(0)

# Align both series to common trading days
combined = prices[["Close"]].join(set50[["Benchmark_Close"]], how="inner").dropna()
combined = combined.sort_index()

# Daily log returns (more stable for OLS than simple returns)
combined["R_ASW"]  = np.log(combined["Close"] / combined["Close"].shift(1))
combined["R_SET50"] = np.log(combined["Benchmark_Close"] / combined["Benchmark_Close"].shift(1))
combined = combined.dropna()

all_dates = combined.index.tolist()

# ── Bull/Bear classification via SET50 200-day MA ───────────────────────────

set50_ma200 = combined["Benchmark_Close"].rolling(200, min_periods=100).mean()

def get_market_phase(signal_date):
    if signal_date not in set50_ma200.index:
        return "Unknown"
    ma = set50_ma200.loc[signal_date]
    price = combined.loc[signal_date, "Benchmark_Close"] if signal_date in combined.index else np.nan
    if np.isnan(ma) or np.isnan(price):
        return "Unknown"
    return "Bull" if price > ma else "Bear"


# ── Event study loop ─────────────────────────────────────────────────────────

records = []
skipped = 0

for event_id, sig_date in enumerate(signal_dates, start=1):
    # Find position of signal date in sorted index
    if sig_date not in combined.index:
        # Find nearest available trading day
        future = [d for d in all_dates if d >= sig_date]
        if not future:
            skipped += 1
            continue
        sig_date = future[0]

    pos = all_dates.index(sig_date)

    # Estimation window: positions [pos - PRE_WINDOW - EST_WINDOW, pos - PRE_WINDOW - 1]
    est_start = pos - PRE_WINDOW - EST_WINDOW
    est_end   = pos - PRE_WINDOW  # exclusive

    if est_start < 0 or (est_end - max(0, est_start)) < MIN_EST_DAYS:
        print(f"  Skipping event {event_id} ({sig_date.date()}): insufficient estimation data")
        skipped += 1
        continue

    est_slice = combined.iloc[max(0, est_start):est_end]
    X = add_constant(est_slice["R_SET50"].values)
    y = est_slice["R_ASW"].values

    try:
        model = OLS(y, X).fit()
        alpha, beta = model.params[0], model.params[1]
    except Exception:
        skipped += 1
        continue

    # Event window: positions [pos - PRE_WINDOW, pos + POST_WINDOW]
    evt_start = pos - PRE_WINDOW
    evt_end   = pos + POST_WINDOW + 1  # inclusive

    if evt_start < 0 or evt_end > len(all_dates):
        skipped += 1
        continue

    evt_slice = combined.iloc[evt_start:evt_end]
    market_phase = get_market_phase(sig_date)

    car = 0.0
    for t_offset, (date, row) in enumerate(evt_slice.iterrows(), start=-PRE_WINDOW):
        r_asw   = row["R_ASW"]
        r_set50 = row["R_SET50"]
        expected = alpha + beta * r_set50
        ar  = r_asw - expected
        car += ar

        records.append({
            "event_id":    event_id,
            "signal_date": sig_date.date(),
            "t_offset":    t_offset,
            "date":        date.date(),
            "R_ASW":       round(r_asw, 6),
            "R_SET50":     round(r_set50, 6),
            "expected_R":  round(expected, 6),
            "AR":          round(ar, 6),
            "CAR":         round(car, 6),
            "market_phase": market_phase,
            "alpha":       round(alpha, 6),
            "beta":        round(beta, 4),
        })

print(f"\nEvent study complete.")
print(f"  Signal dates processed : {len(signal_dates) - skipped}")
print(f"  Signal dates skipped   : {skipped}")
print(f"  Total rows in output   : {len(records)}")


# ── Save ─────────────────────────────────────────────────────────────────────

result = pd.DataFrame(records)
result.to_csv(os.path.join(OUTPUT_DIR, "event_study_ASW.csv"), index=False)
print(f"\nSaved to output/event_study_ASW.csv")
print(result.head(21).to_string(index=False))
