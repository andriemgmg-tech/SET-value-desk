"""
signal_generator.py - Compute trading signals from valuation ratios.

Three signal conditions (P'Dollar spec):
  1. pe_drop      : P/E fell quarter-over-quarter (dynamic, no fixed %)
  2. pe_new_low   : P/E breaks its lowest level in the past N quarters
  3. combined_drop: P/E, P/S, and P/B all fell quarter-over-quarter simultaneously

All comparisons use the ratio series that was already shifted by 1 day in
data_collector.py, so no lookahead bias is introduced here.
Deduplication: consecutive signals within MIN_SIGNAL_GAP days are collapsed
to the first occurrence.
"""

import numpy as np
import pandas as pd
from config import MIN_SIGNAL_GAP, PE_LOW_LOOKBACK_QUARTERS


# One quarter ≈ 63 trading days
QUARTER_DAYS = 63


def _dedup(signal_series: pd.Series, min_gap: int) -> pd.Series:
    """Keep only the first signal when consecutive signals are within min_gap days."""
    out = signal_series.copy() * 0
    last = None
    for date in signal_series.index[signal_series == 1]:
        if last is None or (date - last).days >= min_gap:
            out[date] = 1
            last = date
    return out


def calculate_signals(df: pd.DataFrame) -> pd.DataFrame:
    """
    Add signal columns to df. Returns df with new columns:
        sig_pe_drop, sig_pe_new_low, sig_combined_drop
    """
    result = df.copy()

    has_pe = result["PE"].notna().sum() > 10
    has_ps = result["PS"].notna().sum() > 10
    has_pb = result["PB"].notna().sum() > 10

    # -- Signal 1: P/E dropped quarter-over-quarter --------------------------
    if has_pe:
        pe_prev = result["PE"].shift(QUARTER_DAYS)
        # Signal fires when current P/E < previous quarter's P/E (any drop)
        raw_sig1 = (result["PE"] < pe_prev) & result["PE"].notna() & pe_prev.notna()
        result["sig_pe_drop"] = _dedup(raw_sig1.astype(int), MIN_SIGNAL_GAP)
    else:
        result["sig_pe_drop"] = 0

    # -- Signal 2: P/E breaks its N-quarter historical low -------------------
    if has_pe:
        lookback = QUARTER_DAYS * PE_LOW_LOOKBACK_QUARTERS
        # Rolling min over past N quarters, excluding today (shift(1) already done upstream)
        pe_rolling_min = result["PE"].shift(1).rolling(lookback, min_periods=QUARTER_DAYS).min()
        raw_sig2 = (result["PE"] < pe_rolling_min) & result["PE"].notna() & pe_rolling_min.notna()
        result["sig_pe_new_low"] = _dedup(raw_sig2.astype(int), MIN_SIGNAL_GAP)
    else:
        result["sig_pe_new_low"] = 0

    # -- Signal 3: P/E + P/S + P/B all fell quarter-over-quarter ------------
    if has_pe and has_ps and has_pb:
        pe_prev = result["PE"].shift(QUARTER_DAYS)
        ps_prev = result["PS"].shift(QUARTER_DAYS)
        pb_prev = result["PB"].shift(QUARTER_DAYS)

        pe_dropped = (result["PE"] < pe_prev) & result["PE"].notna() & pe_prev.notna()
        ps_dropped = (result["PS"] < ps_prev) & result["PS"].notna() & ps_prev.notna()
        pb_dropped = (result["PB"] < pb_prev) & result["PB"].notna() & pb_prev.notna()

        raw_sig3 = pe_dropped & ps_dropped & pb_dropped
        result["sig_combined_drop"] = _dedup(raw_sig3.astype(int), MIN_SIGNAL_GAP)
    else:
        result["sig_combined_drop"] = 0

    return result


SIGNAL_LABELS = {
    "sig_pe_drop":      "P/E Drop (QoQ)",
    "sig_pe_new_low":   "P/E Breaks Previous Low",
    "sig_combined_drop":"Combined P/E+P/S+P/B Drop",
}
