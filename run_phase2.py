"""
run_phase2.py - Scale the Phase 1 logic to the full SET100.

Reuses all Phase 1 functions unchanged (get_data, calculate_signals,
generate_stats, plot_all_ratios). Only additions:
  - Loops over TICKERS_SET100 from config.py
  - Saves everything to SQLite via database.py
  - Skips tickers with insufficient data gracefully
  - Prints a live progress counter
"""

import os
import time
import pandas as pd
from datetime import datetime

from config import TICKERS_SET100, START_DATE, END_DATE
from data_collector import get_data
from signal_generator import calculate_signals
from stats_analyzer import generate_stats
from visualizer import plot_all_ratios
from database import init_db, save_stats, save_signal_events, log_ticker, query_stats

OUTPUT_DIR = os.path.join(os.path.dirname(__file__), "output")
os.makedirs(OUTPUT_DIR, exist_ok=True)

RUN_TS = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
MIN_ROWS = 60  # skip ticker if fewer than this many trading days


def run_ticker(ticker: str, idx: int, total: int) -> dict:
    """Process one ticker. Returns a status dict."""
    print(f"\n[{idx}/{total}] {ticker}")

    # 1. Data
    t0 = time.time()
    df = get_data(ticker, start=START_DATE, end=END_DATE)

    if df.empty or len(df) < MIN_ROWS:
        msg = f"only {len(df)} rows"
        print(f"  SKIP: {msg}")
        log_ticker(ticker, "skipped", len(df), msg, RUN_TS)
        return {"ticker": ticker, "status": "skipped"}

    # 2. Signals
    df = calculate_signals(df)

    total_signals = sum(df[c].sum() for c in df.columns if c.startswith("sig_"))
    print(f"  {len(df)} rows | {total_signals} total signal events | {time.time()-t0:.1f}s")

    # 3. Stats
    stats = generate_stats(df, ticker)
    save_stats(stats, RUN_TS)
    save_signal_events(df, ticker, RUN_TS)
    log_ticker(ticker, "ok", len(df), f"{total_signals} signals", RUN_TS)

    # 4. Save per-ticker CSV (for quick inspection)
    sig_path = os.path.join(OUTPUT_DIR, f"signals_{ticker.replace('.', '_')}.csv")
    df.to_csv(sig_path)

    # 5. Charts
    plot_all_ratios(df, ticker)

    return {"ticker": ticker, "status": "ok", "rows": len(df), "signals": int(total_signals)}


# ── Main ─────────────────────────────────────────────────────────────────────

def main():
    print("=" * 65)
    print(f"TRINITY — Phase 2: SET100 Valuation Signal Backtest")
    print(f"Tickers  : {len(TICKERS_SET100)}")
    print(f"Period   : {START_DATE} to {END_DATE}")
    print(f"Run time : {RUN_TS}")
    print("=" * 65)

    init_db()

    results = []
    for i, ticker in enumerate(TICKERS_SET100, start=1):
        try:
            res = run_ticker(ticker, i, len(TICKERS_SET100))
        except Exception as e:
            print(f"  ERROR: {e}")
            log_ticker(ticker, "failed", 0, str(e), RUN_TS)
            res = {"ticker": ticker, "status": "failed", "error": str(e)}
        results.append(res)

    # ── Final summary ─────────────────────────────────────────────────────────

    ok      = [r for r in results if r["status"] == "ok"]
    skipped = [r for r in results if r["status"] == "skipped"]
    failed  = [r for r in results if r["status"] == "failed"]

    print(f"\n{'=' * 65}")
    print(f"Phase 2 Complete")
    print(f"  Processed : {len(ok)} tickers")
    print(f"  Skipped   : {len(skipped)} tickers (insufficient data)")
    print(f"  Failed    : {len(failed)} tickers")

    if failed:
        print(f"  Failed tickers: {[r['ticker'] for r in failed]}")

    # Write combined CSV
    stats_all = query_stats()
    csv_path  = os.path.join(OUTPUT_DIR, "stats_table_set100.csv")
    stats_all.to_csv(csv_path, index=False)
    print(f"\n  Stats saved  : {csv_path}")
    print(f"  Database     : output/trinity.db")
    print(f"  Charts       : output/charts/")

    # Top 10 signals by win rate at 20 days
    if not stats_all.empty and "win_rate_20d" in stats_all.columns:
        top = (
            stats_all[stats_all["occurrences"] >= 3]
            .sort_values("win_rate_20d", ascending=False)
            .head(10)[["ticker", "signal", "occurrences", "win_rate_20d", "avg_ret_20d"]]
        )
        if not top.empty:
            print(f"\n  TOP 10 signals by 20-day win rate (min 3 occurrences):")
            print(top.to_string(index=False))

    print("=" * 65)


if __name__ == "__main__":
    main()
