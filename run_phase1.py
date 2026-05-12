"""
run_phase1.py - Run the full Phase 1 pipeline for all 10 tickers.

Outputs:
  output/stats_table.csv         - combined stats for all tickers and signals
  output/signals_<TICKER>.csv    - per-ticker signal flags
  output/charts/<TICKER>_*.png   - price vs. ratio charts
"""

import os
import pandas as pd
from config import TICKERS, START_DATE, END_DATE
from data_collector import get_data
from signal_generator import calculate_signals
from stats_analyzer import generate_stats, print_stats_table
from visualizer import plot_all_ratios

OUTPUT_DIR = os.path.join(os.path.dirname(__file__), "output")
os.makedirs(OUTPUT_DIR, exist_ok=True)

all_stats = []
failed    = []

print("=" * 65)
print("TRINITY INTERNSHIP — Phase 1: 10-Stock Valuation Signal Backtest")
print("=" * 65)

for ticker in TICKERS:
    print(f"\n{'─' * 55}")
    print(f"Processing: {ticker}")
    print(f"{'─' * 55}")

    # 1. Load data
    df = get_data(ticker, start=START_DATE, end=END_DATE)
    if df.empty:
        print(f"  SKIP: no data for {ticker}")
        failed.append(ticker)
        continue

    # 2. Generate signals
    df = calculate_signals(df)

    # Signal summary
    for col in [c for c in df.columns if c.startswith("sig_")]:
        n = df[col].sum()
        print(f"  {col}: {n} signal events")

    # 3. Save per-ticker signal file
    sig_path = os.path.join(OUTPUT_DIR, f"signals_{ticker.replace('.', '_')}.csv")
    df.to_csv(sig_path)

    # 4. Compute stats
    stats = generate_stats(df, ticker)
    all_stats.append(stats)

    # 5. Charts
    print(f"  Generating charts...")
    plot_all_ratios(df, ticker)


# -- Combined stats table -----------------------------------------------------

print(f"\n{'=' * 65}")
print("SUMMARY TABLE — All 10 Tickers")
print(f"{'=' * 65}")

if all_stats:
    combined = pd.concat(all_stats, ignore_index=True)
    combined.to_csv(os.path.join(OUTPUT_DIR, "stats_table.csv"), index=False)
    print_stats_table(combined)
    print(f"\nSaved: output/stats_table.csv")
else:
    print("No statistics generated (all tickers failed).")

if failed:
    print(f"\nFailed tickers: {failed}")

print(f"\nCharts saved to: output/charts/")
print("Phase 1 complete.")
