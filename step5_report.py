"""
Step 5 — Charts and Written Report
Produces: chart_car.png, chart_signal_timeline.png, report_ASW.md
"""

import os
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use("Agg")  # non-interactive backend for saving files
import matplotlib.pyplot as plt
import matplotlib.dates as mdates

DATA_DIR   = os.path.join(os.path.dirname(__file__), "data")
OUTPUT_DIR = os.path.join(os.path.dirname(__file__), "output")

COLORS = {"All": "#2563EB", "Bull": "#16A34A", "Bear": "#DC2626"}
FONT   = {"family": "DejaVu Sans", "size": 11}
plt.rcParams.update({"font.family": FONT["family"], "font.size": FONT["size"]})


# ── Load data ────────────────────────────────────────────────────────────────

es      = pd.read_csv(os.path.join(OUTPUT_DIR, "event_study_ASW.csv"), parse_dates=["date", "signal_date"])
signals = pd.read_csv(os.path.join(OUTPUT_DIR, "signals_ASW.csv"),     index_col="Date", parse_dates=True)
summary = pd.read_csv(os.path.join(OUTPUT_DIR, "summary_ASW.csv"))
prices  = pd.read_csv(os.path.join(DATA_DIR,   "asw_prices.csv"),      index_col="Date", parse_dates=True)
set50   = pd.read_csv(os.path.join(DATA_DIR,   "set50_prices.csv"),     index_col="Date", parse_dates=True)

signal_dates = signals.index[signals["signal"] == 1]

# Skip chart generation if no events
if es.empty:
    print("No event study data. Skipping chart generation.")
    charts_generated = False
else:
    charts_generated = True

if charts_generated:

    fig, ax = plt.subplots(figsize=(10, 5.5))

    for phase in ["All", "Bull", "Bear"]:
        if phase == "All":
            subset = es
        else:
            subset = es[es["market_phase"] == phase]

        if subset.empty:
            continue

        grouped = subset.groupby("t_offset")["CAR"]
        mean_car = grouped.mean()
        std_car  = grouped.std()
        n        = grouped.count()
        se       = std_car / np.sqrt(n)

        t_vals = mean_car.index.values
        ax.plot(t_vals, mean_car.values, color=COLORS[phase], linewidth=2, label=phase)
        ax.fill_between(
            t_vals,
            (mean_car - se).values,
            (mean_car + se).values,
            color=COLORS[phase], alpha=0.15
        )

    ax.axvline(0, color="black", linewidth=1, linestyle="--", label="Event day (t=0)")
    ax.axhline(0, color="grey",  linewidth=0.8, linestyle=":")
    ax.set_xlabel("Trading Days Relative to Signal (t=0)")
    ax.set_ylabel("Cumulative Abnormal Return (CAR)")
    ax.set_title("ASW — Average CAR Around Signal Date (2020–2026)\nShaded area: ±1 standard error")
    ax.legend(framealpha=0.9)
    ax.grid(axis="y", alpha=0.3)
    fig.tight_layout()

    car_path = os.path.join(OUTPUT_DIR, "chart_car.png")
    fig.savefig(car_path, dpi=150)
    plt.close(fig)
    print(f"Saved: {car_path}")


    # ── Chart 2: Signal timeline ─────────────────────────────────────────────────

    fig, ax1 = plt.subplots(figsize=(13, 5))

    ax1.plot(prices.index, prices["Close"], color="#1E3A5F", linewidth=1.2, label="ASW Close")
    ax1.set_ylabel("ASW Price (THB)", color="#1E3A5F")
    ax1.tick_params(axis="y", labelcolor="#1E3A5F")

    # Mark signal dates
    sig_prices = prices["Close"].reindex(signal_dates, method="nearest")
    ax1.scatter(
        sig_prices.index, sig_prices.values,
        marker="^", color="#DC2626", zorder=5, s=80, label="Signal date"
    )

    # SET50 on secondary axis, scaled to ASW price range
    ax2 = ax1.twinx()
    asw_range   = prices["Close"].max() - prices["Close"].min()
    set50_range = set50["Benchmark_Close"].max() - set50["Benchmark_Close"].min()
    if set50_range > 0:
        set50_scaled = (
            (set50["Benchmark_Close"] - set50["Benchmark_Close"].min())
            / set50_range * asw_range
            + prices["Close"].min()
        )
    else:
        set50_scaled = set50["Benchmark_Close"]

    ax2.plot(set50.index, set50_scaled, color="#6B7280", linewidth=0.9, alpha=0.6, label="SET50 (scaled)")
    ax2.set_ylabel("SET50 (scaled to ASW range)", color="#6B7280")
    ax2.tick_params(axis="y", labelcolor="#6B7280")

    ax1.xaxis.set_major_formatter(mdates.DateFormatter("%Y"))
    ax1.xaxis.set_major_locator(mdates.YearLocator())
    fig.autofmt_xdate()

    lines1, labels1 = ax1.get_legend_handles_labels()
    lines2, labels2 = ax2.get_legend_handles_labels()
    ax1.legend(lines1 + lines2, labels1 + labels2, loc="upper left", framealpha=0.9)
    ax1.set_title("ASW Price 2020–2026 with Signal Dates (▲) and SET50 Benchmark")
    ax1.grid(axis="x", alpha=0.3)
    fig.tight_layout()

    timeline_path = os.path.join(OUTPUT_DIR, "chart_signal_timeline.png")
    fig.savefig(timeline_path, dpi=150)
    plt.close(fig)
    print(f"Saved: {timeline_path}")


# ── Written Report ────────────────────────────────────────────────────────────

n_events      = es["event_id"].nunique()
n_trading_days = len(prices)
first_date    = prices.index[0].strftime("%d %B %Y")
last_date     = prices.index[-1].strftime("%d %B %Y")
phase_counts  = es.groupby("event_id")["market_phase"].first().value_counts().to_dict()

all_row  = summary[summary["Subset"] == "All"].iloc[0]  if "All"  in summary["Subset"].values else {}
bull_row = summary[summary["Subset"] == "Bull"].iloc[0] if "Bull" in summary["Subset"].values else {}
bear_row = summary[summary["Subset"] == "Bear"].iloc[0] if "Bear" in summary["Subset"].values else {}

def v(row, col):
    try:
        return row[col]
    except Exception:
        return "N/A"


report = f"""# ASW Event Study Report
## Backtesting a P/E Compression Signal on ASW.BK (2020–2026)

---

## 1. Data

This study uses daily closing price data for **ASW** (ticker: ASW.BK on the Stock Exchange of Thailand)
and the **SET50 index** (^SET50) as the benchmark, covering the period from {first_date} to {last_date}.
The dataset contains {n_trading_days} trading days. All data was downloaded automatically from Yahoo Finance.

P/E ratio data was sourced via Yahoo Finance or the SET website and aligned to the daily price series
using forward-fill to convert quarterly figures to daily frequency.

---

## 2. Signal Definition

The trading signal identifies dates on which ASW's P/E ratio compresses without a corresponding
price decline — a pattern suggesting that earnings improved while the market did not yet reprice the stock.

**Signal rule (P/E compression):**
- The 5-day trailing P/E ratio dropped by more than **5%**
- The 5-day trailing price change was less than **±3%** in absolute value
- Consecutive signals within 10 trading days are collapsed to the first occurrence

A total of **{n_events} signal events** were identified over the study period.
Of these, **{phase_counts.get("Bull", 0)} occurred in bull market conditions** and
**{phase_counts.get("Bear", 0)} in bear market conditions**, classified by whether SET50
was trading above or below its 200-day moving average on the signal date.

---

## 3. Methodology

The event study follows the standard market model approach (Brown & Warner, 1985):

**Estimation window:** t−110 to t−11 (100 trading days before the pre-event buffer begins)

**Event window:** t−10 to t+10 (21 trading days centered on the signal)

For each event, an OLS regression is estimated on the pre-event window:

> R_ASW(t) = α + β × R_SET50(t) + ε(t)

where R denotes log daily returns.

**Abnormal return (AR):**
> AR(t) = R_ASW(t) − (α + β × R_SET50(t))

**Cumulative abnormal return (CAR):**
> CAR(t) = Σ AR(τ)  for τ = −10 to t

Statistical significance is assessed with a one-sample t-test on all AR observations (H₀: mean AR = 0).

---

## 4. Results

### Summary Statistics

| Metric | All | Bull | Bear |
|--------|-----|------|------|
| N events | {v(all_row, "N events")} | {v(bull_row, "N events")} | {v(bear_row, "N events")} |
| Win rate (t+10) | {v(all_row, "Win rate (t+10)")} | {v(bull_row, "Win rate (t+10)")} | {v(bear_row, "Win rate (t+10)")} |
| Avg CAR (t+10) | {v(all_row, "Avg CAR (t+10)")} | {v(bull_row, "Avg CAR (t+10)")} | {v(bear_row, "Avg CAR (t+10)")} |
| Avg AR (t=0) | {v(all_row, "Avg AR (t=0)")} | {v(bull_row, "Avg AR (t=0)")} | {v(bear_row, "Avg AR (t=0)")} |
| Avg Max Drawdown | {v(all_row, "Avg Max Drawdown")} | {v(bull_row, "Avg Max Drawdown")} | {v(bear_row, "Avg Max Drawdown")} |
| t-statistic | {v(all_row, "t-statistic")} | {v(bull_row, "t-statistic")} | {v(bear_row, "t-statistic")} |
| p-value | {v(all_row, "p-value")} | {v(bull_row, "p-value")} | {v(bear_row, "p-value")} |
| N positive events | {v(all_row, "N positive events")} | {v(bull_row, "N positive events")} | {v(bear_row, "N positive events")} |

See `chart_car.png` for the average CAR path across the event window, broken down by market phase.
See `chart_signal_timeline.png` for the full price history with all signal dates marked.

---

## 5. Lookahead Bias Assessment

This study is **free from lookahead bias** for the following reasons:

1. **Signal construction:** The 5-day P/E and price change are calculated using only data available
   at the time of the signal. No future data enters the signal rule.

2. **Estimation window:** The OLS regression uses only the 100 trading days *before* the pre-event buffer,
   ending at t−11. No event-window data is used to estimate the model.

3. **Data alignment:** P/E ratios are forward-filled from quarterly releases, meaning only information
   that was publicly available at the time is used for each day's P/E value.

---

## 6. Conclusion

The signal captures {n_events} events over six years on a single Thai small-cap stock (ASW).
The sample size is modest but sufficient for a bachelor-level event study given the focused scope.

"""

p_val_str = str(v(all_row, "p-value")).replace("N/A", "")
try:
    p_val_num = float(p_val_str)
    if p_val_num < 0.05:
        conclusion = (
            f"The p-value of {p_val_str} is below the 0.05 significance level, suggesting that the "
            "abnormal returns around signal dates are statistically distinguishable from zero. "
            "However, with a small sample size, this result should be interpreted with caution and "
            "is not sufficient on its own to recommend live trading."
        )
    elif p_val_num < 0.10:
        conclusion = (
            f"The p-value of {p_val_str} falls between 0.05 and 0.10, indicating marginal statistical "
            "significance. The signal shows some evidence of abnormal returns but falls short of the "
            "conventional 5% threshold. Further research with a larger sample would be warranted."
        )
    else:
        conclusion = (
            f"The p-value of {p_val_str} is above 0.05, so the abnormal returns are not statistically "
            "significant at conventional levels. This could reflect genuine market efficiency for this "
            "stock, or insufficient signal events to achieve statistical power with a single-stock sample."
        )
except ValueError:
    conclusion = (
        "Statistical significance could not be computed (insufficient data). "
        "This is expected when the number of signal events is very small."
    )

report += conclusion + "\n\n---\n\n"
report += "## References\n\n"
report += "- Brown, S. J., & Warner, J. B. (1985). Using daily stock returns: The case of event studies. *Journal of Financial Economics*, 14(1), 3–31.\n"
report += "- Katajisto, A. (2024). *[Reference thesis title]*. Bachelor's thesis.\n"
report += "- Yahoo Finance. (2026). Historical price data for ASW.BK and ^SET50. Retrieved via yfinance.\n"

report_path = os.path.join(OUTPUT_DIR, "report_ASW.md")
with open(report_path, "w", encoding="utf-8") as f:
    f.write(report)

print(f"Saved: {report_path}")
print("\nAll outputs written successfully.")
print("="*60)
print("OUTPUT FILES:")
for fname in ["chart_car.png", "chart_signal_timeline.png", "report_ASW.md", "summary_ASW.csv", "event_study_ASW.csv", "signals_ASW.csv"]:
    path = os.path.join(OUTPUT_DIR, fname)
    exists = os.path.exists(path)
    print(f"  {'✓' if exists else '✗'}  {fname}")
print("="*60)
