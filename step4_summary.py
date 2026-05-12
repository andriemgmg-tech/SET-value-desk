"""
Step 4 — Summary Table
Produces statistical summary for All / Bull / Bear subsets.
Saves: output/summary_ASW.csv  (and prints as Markdown table)
"""

import os
import sys
import numpy as np
import pandas as pd
from scipy import stats

OUTPUT_DIR = os.path.join(os.path.dirname(__file__), "output")

# ── Load event study results ─────────────────────────────────────────────────

es = pd.read_csv(os.path.join(OUTPUT_DIR, "event_study_ASW.csv"), parse_dates=["date", "signal_date"])

if es.empty:
    print("event_study_ASW.csv is empty. Writing empty summary outputs.")
    summary = pd.DataFrame([
        {
            "Subset": "All",
            "N events": 0,
            "Win rate (t+10)": "N/A",
            "Avg CAR (t+10)": "N/A",
            "Avg AR (t=0)": "N/A",
            "Avg Max Drawdown": "N/A",
            "t-statistic": "N/A",
            "p-value": "N/A",
            "N positive events": "N/A",
        },
        {
            "Subset": "Bull",
            "N events": 0,
            "Win rate (t+10)": "N/A",
            "Avg CAR (t+10)": "N/A",
            "Avg AR (t=0)": "N/A",
            "Avg Max Drawdown": "N/A",
            "t-statistic": "N/A",
            "p-value": "N/A",
            "N positive events": "N/A",
        },
        {
            "Subset": "Bear",
            "N events": 0,
            "Win rate (t+10)": "N/A",
            "Avg CAR (t+10)": "N/A",
            "Avg AR (t=0)": "N/A",
            "Avg Max Drawdown": "N/A",
            "t-statistic": "N/A",
            "p-value": "N/A",
            "N positive events": "N/A",
        },
    ])
    summary.to_csv(os.path.join(OUTPUT_DIR, "summary_ASW.csv"), index=False)
    pd.DataFrame(columns=["t_offset", "market_phase", "mean", "std", "count"]).to_csv(
        os.path.join(OUTPUT_DIR, "car_path_ASW.csv"), index=False
    )
    print("Saved empty summary_ASW.csv and car_path_ASW.csv")
    sys.exit(0)


def compute_stats(df_subset, label):
    """Compute all summary metrics for a subset of the event study data."""
    events = df_subset.groupby("event_id")

    # CAR at end of window (t = max t_offset)
    car_final = events.apply(lambda g: g.loc[g["t_offset"] == g["t_offset"].max(), "CAR"].values[0]
                             if not g.empty else np.nan).dropna()

    # AR on event day (t = 0)
    ar_t0 = events.apply(lambda g: g.loc[g["t_offset"] == 0, "AR"].values[0]
                         if len(g[g["t_offset"] == 0]) > 0 else np.nan).dropna()

    # Max drawdown = minimum CAR across the event window per event
    max_drawdown_per_event = events["CAR"].min()
    avg_max_drawdown = max_drawdown_per_event.mean()

    # All ARs for t-test
    all_ars = df_subset["AR"].dropna()
    if len(all_ars) > 1:
        t_stat, p_val = stats.ttest_1samp(all_ars, 0)
    else:
        t_stat, p_val = np.nan, np.nan

    n_events = df_subset["event_id"].nunique()
    win_rate  = (car_final > 0).mean() if len(car_final) > 0 else np.nan
    n_pos     = (car_final > 0).sum()

    return {
        "Subset":            label,
        "N events":          int(n_events),
        "Win rate (t+10)":   f"{win_rate:.1%}" if not np.isnan(win_rate) else "N/A",
        "Avg CAR (t+10)":    f"{car_final.mean():.4f}" if len(car_final) > 0 else "N/A",
        "Avg AR (t=0)":      f"{ar_t0.mean():.4f}" if len(ar_t0) > 0 else "N/A",
        "Avg Max Drawdown":  f"{avg_max_drawdown:.4f}" if not np.isnan(avg_max_drawdown) else "N/A",
        "t-statistic":       f"{t_stat:.3f}" if not np.isnan(t_stat) else "N/A",
        "p-value":           f"{p_val:.4f}" if not np.isnan(p_val) else "N/A",
        "N positive events": int(n_pos) if not np.isnan(win_rate) else "N/A",
    }


# ── Compute for All / Bull / Bear ────────────────────────────────────────────

rows = [compute_stats(es, "All")]

for phase in ["Bull", "Bear"]:
    subset = es[es["market_phase"] == phase]
    if subset.empty:
        print(f"  No {phase} market events found.")
    else:
        rows.append(compute_stats(subset, phase))

summary = pd.DataFrame(rows)


# ── Print as Markdown table ───────────────────────────────────────────────────

print("\n" + "="*70)
print("SUMMARY TABLE — ASW Event Study (2020–2026)")
print("="*70)

col_widths = {col: max(len(col), summary[col].astype(str).str.len().max()) for col in summary.columns}
header = " | ".join(col.ljust(col_widths[col]) for col in summary.columns)
sep    = "-+-".join("-" * col_widths[col] for col in summary.columns)
print(header)
print(sep)
for _, row in summary.iterrows():
    print(" | ".join(str(row[col]).ljust(col_widths[col]) for col in summary.columns))

print("="*70)

# Additional: CAR by t_offset (average path)
avg_car_path = es.groupby(["market_phase", "t_offset"])["CAR"].mean().unstack(level=0)
print("\nAverage CAR path by market phase:")
print(avg_car_path.to_string())


# ── Save ─────────────────────────────────────────────────────────────────────

summary.to_csv(os.path.join(OUTPUT_DIR, "summary_ASW.csv"), index=False)

car_path_out = es.groupby(["t_offset", "market_phase"])["CAR"].agg(["mean", "std", "count"]).reset_index()
car_path_out.to_csv(os.path.join(OUTPUT_DIR, "car_path_ASW.csv"), index=False)

print(f"\nSaved: output/summary_ASW.csv")
print(f"Saved: output/car_path_ASW.csv")
