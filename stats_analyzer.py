"""
stats_analyzer.py - Generate the statistical summary table P'Dollar requested.

For each (ticker, signal_type) combination:
  - Total occurrences
  - Times price rose after N days and win rate %
  - Average return after N days
"""

import numpy as np
import pandas as pd
from config import FORWARD_WINDOWS
from signal_generator import SIGNAL_LABELS


def generate_stats(df: pd.DataFrame, ticker: str) -> pd.DataFrame:
    """
    Compute win-rate statistics for each signal type in df.
    Returns a DataFrame with one row per (ticker, signal_type).
    """
    rows = []
    signal_cols = [c for c in df.columns if c.startswith("sig_")]

    for sig_col in signal_cols:
        signal_dates = df.index[df[sig_col] == 1].tolist()
        label = SIGNAL_LABELS.get(sig_col, sig_col)

        row = {
            "Ticker":       ticker,
            "Signal":       label,
            "Occurrences":  len(signal_dates),
        }

        for n in FORWARD_WINDOWS:
            up_count  = 0
            ret_sum   = 0.0
            valid     = 0

            for sig_date in signal_dates:
                pos = df.index.get_loc(sig_date)
                future_pos = pos + n
                if future_pos >= len(df):
                    continue

                price_now    = df["Close"].iloc[pos]
                price_future = df["Close"].iloc[future_pos]
                if price_now <= 0 or np.isnan(price_now) or np.isnan(price_future):
                    continue

                ret = (price_future - price_now) / price_now
                valid   += 1
                ret_sum += ret
                if ret > 0:
                    up_count += 1

            win_rate   = (up_count / valid * 100) if valid > 0 else float("nan")
            avg_return = (ret_sum / valid * 100)   if valid > 0 else float("nan")

            row[f"Price Up {n}d"]    = up_count if valid > 0 else "N/A"
            row[f"Win Rate {n}d %"]  = f"{win_rate:.1f}%" if valid > 0 else "N/A"
            row[f"Avg Return {n}d %"]= f"{avg_return:.2f}%" if valid > 0 else "N/A"

        rows.append(row)

    return pd.DataFrame(rows)


def print_stats_table(stats_df: pd.DataFrame) -> None:
    """Pretty-print the stats table to console."""
    if stats_df.empty:
        print("  No statistics to display.")
        return
    print(stats_df.to_string(index=False))
