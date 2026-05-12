"""
plotly_charts.py - Interactive Plotly chart functions for the Streamlit dashboard.
Separate from visualizer.py (which produces static Matplotlib PNGs).
"""

import numpy as np
import pandas as pd
import plotly.graph_objects as go
from plotly.subplots import make_subplots
from signal_generator import SIGNAL_LABELS

PRICE_COLOR  = "#6C63FF"           # purple — matches dashboard theme
RATIO_COLORS = {
    "PE": "#FF6B35",               # orange
    "PS": "#06B6D4",               # cyan
    "PB": "#10B981",               # emerald
}
SIGNAL_COLORS = ["#EF4444", "#F59E0B", "#8B5CF6"]   # red, amber, violet


def _smooth_ratio(series: pd.Series) -> pd.Series:
    """
    Linearly interpolate a quarterly-stepped ratio series for smoother plotting.
    The forward-filled steps become ramps — visually much cleaner.
    Signal calculation still uses the original stepped series (no bias introduced).
    """
    s = series.copy().astype(float)
    # Replace flat forward-filled runs with interpolated ramps
    s = s.where(s != s.shift(1))          # keep only the first of each flat run
    s = s.interpolate(method="time")       # fill gaps linearly over time
    s = s.rolling(5, min_periods=1, center=True).mean()  # light Gaussian-style smoothing
    return s


def price_vs_ratio_chart(
    df: pd.DataFrame,
    ticker: str,
    ratio: str,
    active_signals: list,
) -> go.Figure:
    """
    Dual-axis interactive chart: Close price (left) + smoothed ratio (right).
    Price has a gradient area fill. Ratio is smoothed for visual clarity.
    Signal markers sit on the price line with glow rings.
    """
    fig = make_subplots(specs=[[{"secondary_y": True}]])

    # ── Price: gradient area fill + smooth spline line ────────────────────────
    # Filled area (translucent)
    fig.add_trace(
        go.Scatter(
            x=df.index, y=df["Close"],
            name="Close Price (THB)",
            fill="tozeroy",
            fillcolor="rgba(108,99,255,0.08)",
            line=dict(color=PRICE_COLOR, width=2.2, shape="spline", smoothing=0.6),
            hovertemplate="%{x|%d %b %Y}<br><b>Price: %{y:.2f} THB</b><extra></extra>",
        ),
        secondary_y=False,
    )

    # ── Ratio: smoothed spline, no dash ──────────────────────────────────────
    if ratio in df.columns and df[ratio].notna().sum() > 5:
        ratio_label  = f"P/{ratio[1:]}"
        ratio_color  = RATIO_COLORS.get(ratio, "#94A3B8")
        ratio_smooth = _smooth_ratio(df[ratio])

        # Soft area fill behind ratio
        fig.add_trace(
            go.Scatter(
                x=df.index, y=ratio_smooth,
                name=ratio_label,
                fill="tozeroy",
                fillcolor=f"rgba({int(ratio_color[1:3],16)},"
                          f"{int(ratio_color[3:5],16)},"
                          f"{int(ratio_color[5:7],16)},0.06)",
                line=dict(color=ratio_color, width=2, shape="spline", smoothing=0.8),
                hovertemplate=(
                    f"%{{x|%d %b %Y}}<br><b>{ratio_label}: %{{y:.1f}}</b><extra></extra>"
                ),
            ),
            secondary_y=True,
        )

    # ── Signal markers: outer glow ring + solid inner dot ────────────────────
    for i, sig_col in enumerate(active_signals):
        if sig_col not in df.columns:
            continue
        sig_dates  = df.index[df[sig_col] == 1]
        sig_prices = df["Close"].reindex(sig_dates, method="nearest")
        label      = SIGNAL_LABELS.get(sig_col, sig_col)
        color      = SIGNAL_COLORS[i % len(SIGNAL_COLORS)]

        if len(sig_dates) == 0:
            continue

        # Outer glow ring
        fig.add_trace(
            go.Scatter(
                x=sig_dates, y=sig_prices,
                mode="markers",
                marker=dict(
                    symbol="circle", size=20,
                    color=f"rgba({int(color[1:3],16)},"
                          f"{int(color[3:5],16)},"
                          f"{int(color[5:7],16)},0.15)",
                    line=dict(color="rgba(0,0,0,0)", width=0),
                ),
                showlegend=False, hoverinfo="skip",
            ),
            secondary_y=False,
        )
        # Inner solid triangle
        fig.add_trace(
            go.Scatter(
                x=sig_dates, y=sig_prices,
                name=f"▲ {label} ({len(sig_dates)})",
                mode="markers",
                marker=dict(
                    symbol="triangle-up", size=12,
                    color=color,
                    line=dict(color="white", width=1.5),
                ),
                hovertemplate=(
                    f"<b>{label}</b><br>"
                    "%{x|%d %b %Y}<br>Price: %{y:.2f} THB<extra></extra>"
                ),
            ),
            secondary_y=False,
        )

    # ── Layout ────────────────────────────────────────────────────────────────
    fig.update_layout(
        title=dict(
            text=f"<b>{ticker}</b> — Price vs. {ratio[0]}/{ratio[1:]}",
            font=dict(size=15, color="#1F2937", family="Inter"),
            x=0, xanchor="left", pad=dict(l=4),
        ),
        hovermode="x unified",
        legend=dict(
            orientation="h", yanchor="top", y=-0.12,
            xanchor="center", x=0.5,
            font=dict(size=11, family="Inter"),
            bgcolor="rgba(255,255,255,0)",
        ),
        plot_bgcolor="#FFFFFF",
        paper_bgcolor="#FFFFFF",
        height=500,
        margin=dict(l=60, r=70, t=60, b=80),
        xaxis=dict(
            showgrid=True, gridcolor="#F1F5F9", gridwidth=1,
            zeroline=False,
            rangeslider=dict(visible=False),   # removed — cleaner look
            tickfont=dict(size=11, color="#6B7280", family="Inter"),
        ),
    )
    fig.update_yaxes(
        title_text="Price (THB)", secondary_y=False,
        showgrid=True, gridcolor="#F1F5F9", gridwidth=1,
        zeroline=False,
        tickfont=dict(size=11, color=PRICE_COLOR, family="Inter"),
        title_font=dict(color=PRICE_COLOR, size=12),
    )
    ratio_color_used = RATIO_COLORS.get(ratio, "#94A3B8")
    fig.update_yaxes(
        title_text=f"P/{ratio[1:]} Ratio", secondary_y=True,
        showgrid=False, zeroline=False,
        tickfont=dict(size=11, color=ratio_color_used, family="Inter"),
        title_font=dict(color=ratio_color_used, size=12),
    )
    return fig


def win_rate_bar_chart(stats_df: pd.DataFrame, ticker: str) -> go.Figure:
    """
    Horizontal bar chart of win rates at 5d / 10d / 20d for each signal type.
    """
    if stats_df.empty:
        return go.Figure()

    ticker_stats = stats_df[stats_df["Ticker"] == ticker].copy()
    if ticker_stats.empty:
        return go.Figure()

    windows    = [5, 10, 20]
    bar_colors = ["#3498DB", "#2ECC71", "#E67E22"]
    fig        = go.Figure()

    for window, color in zip(windows, bar_colors):
        col = f"win_rate_{window}d"
        if col not in ticker_stats.columns:
            continue

        vals = pd.to_numeric(ticker_stats[col], errors="coerce")

        fig.add_trace(go.Bar(
            name=f"{window}-day win rate",
            x=vals,
            y=ticker_stats["Signal"],
            orientation="h",
            marker_color=color,
            opacity=0.85,
            text=[f"{v:.1f}%" if not np.isnan(v) else "N/A" for v in vals],
            textposition="outside",
            hovertemplate=f"%{{y}}<br>{window}d win rate: %{{x:.1f}}%<extra></extra>",
        ))

    fig.add_vline(x=50, line_dash="dash", line_color="grey", opacity=0.5,
                  annotation_text="50% (random)", annotation_position="top right")

    fig.update_layout(
        title=dict(text=f"<b>{ticker}</b> — Win Rate by Signal & Horizon", font=dict(size=14)),
        barmode="group",
        xaxis=dict(title="Win Rate (%)", range=[0, 110]),
        yaxis=dict(title=""),
        plot_bgcolor="#FAFAFA",
        paper_bgcolor="white",
        height=300,
        margin=dict(l=10, r=60, t=60, b=40),
        legend=dict(orientation="h", y=-0.25),
    )
    return fig


def set100_heatmap(stats_df: pd.DataFrame, window: int = 20) -> go.Figure:
    """
    Heatmap of win rates across all tickers for each signal type.
    Rows = signal types, Columns = tickers. Color = win rate %.
    """
    col = f"win_rate_{window}d"
    if stats_df.empty or col not in stats_df.columns:
        return go.Figure()

    pivot = stats_df.pivot_table(
        index="Signal", columns="Ticker", values=col, aggfunc="first"
    )
    # Sort tickers by average win rate descending
    pivot = pivot[pivot.mean(axis=0).sort_values(ascending=False).index]

    fig = go.Figure(go.Heatmap(
        z=pivot.values,
        x=pivot.columns.tolist(),
        y=pivot.index.tolist(),
        colorscale="RdYlGn",
        zmid=50,
        zmin=0, zmax=100,
        text=[[f"{v:.0f}%" if not np.isnan(v) else "" for v in row] for row in pivot.values],
        texttemplate="%{text}",
        hovertemplate="Ticker: %{x}<br>Signal: %{y}<br>Win Rate: %{z:.1f}%<extra></extra>",
        colorbar=dict(title="Win Rate %"),
    ))

    fig.update_layout(
        title=dict(
            text=f"SET100 Win Rate Heatmap — {window}-day horizon",
            font=dict(size=15),
        ),
        height=max(300, 100 * len(pivot)),
        xaxis=dict(tickangle=-45, tickfont=dict(size=10)),
        margin=dict(l=200, r=40, t=60, b=120),
        plot_bgcolor="white",
        paper_bgcolor="white",
    )
    return fig
