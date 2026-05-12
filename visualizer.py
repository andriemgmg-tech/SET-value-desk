"""
visualizer.py - Create the price-vs-ratio charts P'Dollar requested.

Main chart: dual-axis line — Stock Price (left) vs. Valuation Ratio (right)
            with signal markers at each trigger date.
"""

import os
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.dates as mdates

CHARTS_DIR = os.path.join(os.path.dirname(__file__), "output", "charts")
os.makedirs(CHARTS_DIR, exist_ok=True)

RATIO_COLORS = {
    "PE": "#E67E22",  # orange
    "PS": "#8E44AD",  # purple
    "PB": "#27AE60",  # green
}
SIGNAL_MARKER_COLOR = "#E74C3C"  # red triangles


def plot_price_vs_ratio(df, ticker: str, ratio: str, signal_col: str) -> str:
    """
    Plot stock Close price vs. one valuation ratio on a dual-axis chart.
    Signal dates are marked with red triangles on the price line.
    Saves to output/charts/<ticker>_<ratio>.png.
    Returns the file path.
    """
    if ratio not in df.columns or df[ratio].notna().sum() < 5:
        return ""

    fig, ax1 = plt.subplots(figsize=(13, 5))

    # Left axis: price
    color_price = "#1A5276"
    ax1.plot(df.index, df["Close"], color=color_price, linewidth=1.4, label="Close Price")
    ax1.set_ylabel("Price (THB)", color=color_price, fontsize=11)
    ax1.tick_params(axis="y", labelcolor=color_price)

    # Mark signal dates on price line
    signal_dates = df.index[df[signal_col] == 1]
    if len(signal_dates) > 0:
        sig_prices = df["Close"].reindex(signal_dates, method="nearest")
        ax1.scatter(
            sig_prices.index, sig_prices.values,
            marker="^", color=SIGNAL_MARKER_COLOR, zorder=5,
            s=90, label=f"Signal ({len(signal_dates)} events)"
        )

    # Right axis: ratio
    ax2 = ax1.twinx()
    ratio_color = RATIO_COLORS.get(ratio, "#7F8C8D")
    ax2.plot(df.index, df[ratio], color=ratio_color, linewidth=1.1,
             alpha=0.8, linestyle="--", label=f"P/{ratio[1:]}")
    ax2.set_ylabel(f"P/{ratio[1:]} Ratio", color=ratio_color, fontsize=11)
    ax2.tick_params(axis="y", labelcolor=ratio_color)

    # Format x-axis
    ax1.xaxis.set_major_formatter(mdates.DateFormatter("%Y"))
    ax1.xaxis.set_major_locator(mdates.YearLocator())
    fig.autofmt_xdate()

    # Legend (combine both axes)
    lines1, labels1 = ax1.get_legend_handles_labels()
    lines2, labels2 = ax2.get_legend_handles_labels()
    ax1.legend(lines1 + lines2, labels1 + labels2, loc="upper left", fontsize=9, framealpha=0.9)

    from signal_generator import SIGNAL_LABELS
    sig_label = SIGNAL_LABELS.get(signal_col, signal_col)
    ax1.set_title(
        f"{ticker} — Price vs. P/{ratio[1:]}  |  Signal: {sig_label}  (2020–2026)",
        fontsize=12, pad=10
    )
    ax1.grid(axis="x", alpha=0.25)

    fig.tight_layout()
    out_path = os.path.join(CHARTS_DIR, f"{ticker.replace('.', '_')}_{ratio}.png")
    fig.savefig(out_path, dpi=150)
    plt.close(fig)
    return out_path


def plot_all_ratios(df, ticker: str) -> list:
    """Generate one chart per ratio for this ticker. Returns list of saved paths."""
    from signal_generator import SIGNAL_LABELS

    # Map ratio to its most relevant signal column
    ratio_to_signal = {
        "PE": "sig_pe_drop",
        "PS": "sig_combined_drop",
        "PB": "sig_combined_drop",
    }

    paths = []
    for ratio, sig_col in ratio_to_signal.items():
        if sig_col not in df.columns:
            continue
        path = plot_price_vs_ratio(df, ticker, ratio, sig_col)
        if path:
            paths.append(path)
            print(f"    Saved: {os.path.basename(path)}")
    return paths
