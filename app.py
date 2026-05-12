"""
app.py - SET Value Desk | Valuation Signal Dashboard
Run with: streamlit run app.py
"""

import json
import os
import glob
from datetime import datetime
import pytz
import pandas as pd
import streamlit as st
from streamlit_autorefresh import st_autorefresh

from datetime import date as _date
from config import TICKERS_SET100, START_DATE

# ── Market clock ──────────────────────────────────────────────────────────────
BKK = pytz.timezone("Asia/Bangkok")

def market_status():
    """Return (is_open, session_label, now_bkk) for SET trading hours."""
    now = datetime.now(BKK)
    if now.weekday() >= 5:                          # weekend
        return False, "Weekend", now
    t = now.time()
    if datetime.strptime("10:00", "%H:%M").time() <= t <= datetime.strptime("12:30", "%H:%M").time():
        return True, "Morning session  10:00–12:30", now
    if datetime.strptime("14:00", "%H:%M").time() <= t <= datetime.strptime("16:30", "%H:%M").time():
        return True, "Afternoon session  14:00–16:30", now
    if t < datetime.strptime("10:00", "%H:%M").time():
        return False, "Pre-market", now
    if datetime.strptime("12:30", "%H:%M").time() < t < datetime.strptime("14:00", "%H:%M").time():
        return False, "Lunch break  12:30–14:00", now
    return False, "After hours", now
from data_collector import get_data
from signal_generator import calculate_signals, SIGNAL_LABELS
from stats_analyzer import generate_stats
from plotly_charts import price_vs_ratio_chart, win_rate_bar_chart, set100_heatmap
from database import init_db, query_stats

# ── Page config ───────────────────────────────────────────────────────────────

st.set_page_config(
    page_title="SET Value Desk",
    page_icon="📈",
    layout="wide",
    initial_sidebar_state="expanded",
)

# ── Auto-refresh during SET market hours ────────────────────────────────────
is_open, session_label, now_bkk = market_status()
REFRESH_MS = 5 * 60 * 1000   # 5 minutes in milliseconds

if is_open:
    st_autorefresh(interval=REFRESH_MS, key="live_refresh")

# ── Global CSS ────────────────────────────────────────────────────────────────

st.markdown("""
<style>
/* ── Fonts & base ── */
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@300;400;500;600;700&display=swap');
html, body, [class*="css"] { font-family: 'Inter', sans-serif; }

/* ── Background ── */
.stApp { background-color: #F5F6FA; }

/* ── Sidebar ── */
section[data-testid="stSidebar"] {
    background: #FFFFFF;
    border-right: 1px solid #EBEBF0;
}
section[data-testid="stSidebar"] .stRadio label,
section[data-testid="stSidebar"] .stCheckbox label,
section[data-testid="stSidebar"] .stSelectbox label {
    font-size: 13px;
    color: #6B7280;
}

/* ── Metric cards ── */
.card {
    background: #FFFFFF;
    border-radius: 16px;
    padding: 20px 24px;
    box-shadow: 0 2px 12px rgba(108,99,255,0.07);
    margin-bottom: 4px;
}
.card-label {
    font-size: 12px;
    font-weight: 500;
    color: #9CA3AF;
    text-transform: uppercase;
    letter-spacing: 0.05em;
    margin-bottom: 4px;
}
.card-value {
    font-size: 28px;
    font-weight: 700;
    color: #1F2937;
    line-height: 1.2;
}
.card-value-small {
    font-size: 20px;
    font-weight: 700;
    color: #1F2937;
}
.card-badge-up {
    display:inline-block;
    background:#ECFDF5;
    color:#059669;
    font-size:12px;
    font-weight:600;
    padding:2px 8px;
    border-radius:20px;
    margin-top:4px;
}
.card-badge-down {
    display:inline-block;
    background:#FEF2F2;
    color:#DC2626;
    font-size:12px;
    font-weight:600;
    padding:2px 8px;
    border-radius:20px;
    margin-top:4px;
}
.card-badge-neutral {
    display:inline-block;
    background:#F3F4F6;
    color:#6B7280;
    font-size:12px;
    font-weight:600;
    padding:2px 8px;
    border-radius:20px;
    margin-top:4px;
}

/* ── Section headers ── */
.section-header {
    display: flex;
    justify-content: space-between;
    align-items: center;
    margin-bottom: 12px;
}
.section-title {
    font-size: 16px;
    font-weight: 600;
    color: #1F2937;
}
.section-link {
    font-size: 12px;
    color: #6C63FF;
    font-weight: 500;
    cursor: pointer;
}

/* ── Chart container ── */
.chart-card {
    background: #FFFFFF;
    border-radius: 16px;
    padding: 20px;
    box-shadow: 0 2px 12px rgba(108,99,255,0.07);
}

/* ── Signal pill ── */
.sig-pill {
    display:inline-block;
    background:#EEF2FF;
    color:#6C63FF;
    font-size:11px;
    font-weight:600;
    padding:3px 10px;
    border-radius:20px;
    margin:2px 2px;
}
.sig-pill-orange {
    background:#FFF7ED;
    color:#EA580C;
}
.sig-pill-green {
    background:#F0FDF4;
    color:#16A34A;
}

/* ── Stats table ── */
div[data-testid="stDataFrame"] {
    border-radius: 12px;
    overflow: hidden;
    border: 1px solid #EBEBF0;
}

/* ── Tab styling ── */
button[data-baseweb="tab"] {
    font-size: 13px;
    font-weight: 500;
}
button[data-baseweb="tab"][aria-selected="true"] {
    color: #6C63FF !important;
    border-bottom-color: #6C63FF !important;
}

/* ── Divider ── */
hr { border-color: #EBEBF0; margin: 12px 0; }

/* ── Logo text ── */
.logo-text {
    font-size: 20px;
    font-weight: 700;
    color: #1F2937;
    letter-spacing: -0.3px;
}
.logo-accent { color: #6C63FF; }
</style>
""", unsafe_allow_html=True)


# ── Helpers ───────────────────────────────────────────────────────────────────

def _read_last_updated() -> dict | None:
    path = os.path.join(os.path.dirname(__file__), "last_updated.json")
    try:
        with open(path) as f:
            return json.load(f)
    except Exception:
        return None


@st.cache_data(show_spinner=False, ttl=3600)
def load_ticker_data(ticker: str, today: str) -> pd.DataFrame:
    # `today` key invalidates cache each new calendar day; ttl=3600 prevents
    # the cache from persisting across server restarts or code changes.
    df = get_data(ticker, start=START_DATE, end=today)
    if df.empty:
        return df
    return calculate_signals(df)


@st.cache_data(show_spinner=False, ttl=3600)
def load_all_stats(today: str) -> pd.DataFrame:  # `today` added for daily invalidation
    try:
        init_db()
        df = query_stats()
        if df.empty:
            return df
        rename_map = {
            "ticker": "Ticker", "signal": "Signal",
        }
        return df.rename(columns={k: v for k, v in rename_map.items() if k in df.columns})
    except Exception:
        return pd.DataFrame()


def badge(value: float) -> str:
    if value > 0:
        return f'<span class="card-badge-up">▲ {value:+.2f}%</span>'
    elif value < 0:
        return f'<span class="card-badge-down">▼ {value:.2f}%</span>'
    return f'<span class="card-badge-neutral">— 0.00%</span>'


def ratio_name(r): return {"PE": "P/E", "PS": "P/S", "PB": "P/B"}.get(r, r)


# ── Sidebar ───────────────────────────────────────────────────────────────────

with st.sidebar:
    st.markdown(
        '<div class="logo-text"><span class="logo-accent">SET</span> Value Desk</div>',
        unsafe_allow_html=True,
    )
    st.caption("Valuation Signal Dashboard · SET100")
    st.divider()

    st.markdown("**🔍 Stock**")
    selected_ticker = st.selectbox(
        "Ticker", options=TICKERS_SET100,
        index=TICKERS_SET100.index("ASW.BK") if "ASW.BK" in TICKERS_SET100 else 0,
        label_visibility="collapsed",
    )

    st.divider()
    st.markdown("**📊 Valuation Ratio**")
    selected_ratio = st.radio(
        "Ratio", options=["PE", "PS", "PB"],
        format_func=ratio_name, horizontal=True,
        label_visibility="collapsed",
    )

    st.divider()
    st.markdown("**🚦 Signal Overlays**")
    active_signals = []
    for sig_col, label in SIGNAL_LABELS.items():
        if st.checkbox(label, value=(sig_col == "sig_pe_drop"), key=sig_col):
            active_signals.append(sig_col)

    st.divider()
    st.markdown("**⏱ Win-Rate Horizon**")
    horizon = st.select_slider(
        "Days", options=[5, 10, 20], value=20,
        label_visibility="collapsed",
    )

    st.divider()
    # Market status indicator
    if is_open:
        st.markdown(
            f"""<div style="background:#ECFDF5;border-radius:10px;padding:10px 14px;">
              <span style="color:#059669;font-size:12px;font-weight:700;">● MARKET OPEN</span><br>
              <span style="color:#065F46;font-size:11px;">{session_label}</span><br>
              <span style="color:#6EE7B7;font-size:10px;">Auto-refresh every 5 min</span>
            </div>""",
            unsafe_allow_html=True,
        )
    else:
        st.markdown(
            f"""<div style="background:#F3F4F6;border-radius:10px;padding:10px 14px;">
              <span style="color:#6B7280;font-size:12px;font-weight:700;">● MARKET CLOSED</span><br>
              <span style="color:#9CA3AF;font-size:11px;">{session_label}</span><br>
              <span style="color:#D1D5DB;font-size:10px;">Showing last close data</span>
            </div>""",
            unsafe_allow_html=True,
        )
    st.caption(f"Bangkok time: {now_bkk.strftime('%H:%M:%S')}")

    st.divider()
    st.markdown("**🔄 Data**")
    if st.button("Reload this ticker", use_container_width=True):
        load_ticker_data.clear()
        st.rerun()

    if st.button("⬆️ Refresh ALL tickers", use_container_width=True, type="primary"):
        for f in glob.glob(os.path.join(os.path.dirname(__file__), "data", "*.csv")):
            os.remove(f)
        load_ticker_data.clear()
        load_all_stats.clear()
        st.success("Cache cleared — data will refresh as you browse.")
        st.rerun()

    lu = _read_last_updated()
    if lu:
        st.markdown(
            f"""<div style="background:#F0FDF4;border-radius:8px;padding:8px 12px;margin-top:8px;">
              <span style="color:#065F46;font-size:11px;font-weight:700;">✓ Last full update</span><br>
              <span style="color:#047857;font-size:11px;">{lu['timestamp']}</span><br>
              <span style="color:#6EE7B7;font-size:10px;">✓ {lu['ok']} &nbsp;⚠ {lu['skipped']} &nbsp;✗ {lu['failed']}</span>
            </div>""",
            unsafe_allow_html=True,
        )
    else:
        st.caption("⚠ Run `python update_data.py` to populate data.")

    st.divider()
    st.caption(f"Period: {START_DATE} → {_date.today().strftime('%Y-%m-%d')}")


# ── Load data ────────────────────────────────────────────────────────────────

_today = _date.today().strftime("%Y-%m-%d")
with st.spinner(f"Loading {selected_ticker}..."):
    df = load_ticker_data(selected_ticker, _today)

all_stats = load_all_stats(_today)

if df.empty or len(df) < 2 or df["Close"].dropna().empty:
    st.error(f"No data available for **{selected_ticker}**.")
    st.stop()

latest       = df.iloc[-1]
prev         = df.iloc[-2]
price_chg    = (latest["Close"] - prev["Close"]) / prev["Close"] * 100 if prev["Close"] else 0
pe_val       = latest.get("PE",  float("nan"))
ps_val       = latest.get("PS",  float("nan"))
pb_val       = latest.get("PB",  float("nan"))


# ── Header row ───────────────────────────────────────────────────────────────

st.markdown(f"""
<div style="display:flex; align-items:baseline; gap:12px; margin-bottom:4px;">
  <span style="font-size:26px;font-weight:700;color:#1F2937;">{selected_ticker}</span>
  <span style="font-size:13px;color:#9CA3AF;">{df.index[0].date()} — {df.index[-1].date()}
  &nbsp;·&nbsp; {len(df)} trading days</span>
</div>
""", unsafe_allow_html=True)

# ── Metric cards row ─────────────────────────────────────────────────────────

c1, c2, c3, c4 = st.columns(4)

with c1:
    st.markdown(f"""
    <div class="card">
      <div class="card-label">Last Price (THB)</div>
      <div class="card-value">{latest['Close']:.2f}</div>
      {badge(price_chg)}
    </div>""", unsafe_allow_html=True)

with c2:
    val = f"{float(pe_val):.2f}" if pd.notna(pe_val) else "N/A"
    st.markdown(f"""
    <div class="card">
      <div class="card-label">P/E Ratio</div>
      <div class="card-value-small">{val}</div>
      <span class="sig-pill">Price / Earnings</span>
    </div>""", unsafe_allow_html=True)

with c3:
    val = f"{float(ps_val):.2f}" if pd.notna(ps_val) else "N/A"
    st.markdown(f"""
    <div class="card">
      <div class="card-label">P/S Ratio</div>
      <div class="card-value-small">{val}</div>
      <span class="sig-pill sig-pill-orange">Price / Sales</span>
    </div>""", unsafe_allow_html=True)

with c4:
    val = f"{float(pb_val):.2f}" if pd.notna(pb_val) else "N/A"
    st.markdown(f"""
    <div class="card">
      <div class="card-label">P/B Ratio</div>
      <div class="card-value-small">{val}</div>
      <span class="sig-pill sig-pill-green">Price / Book</span>
    </div>""", unsafe_allow_html=True)

st.markdown("<div style='height:8px'></div>", unsafe_allow_html=True)

# ── Tabs ──────────────────────────────────────────────────────────────────────

tab_chart, tab_stats, tab_signals, tab_heatmap = st.tabs([
    "📈  Price vs Ratio",
    "📋  Stats Table",
    "🚦  Signal Events",
    "🗺️  SET100 Heatmap",
])

# ── Tab 1: Chart ──────────────────────────────────────────────────────────────

with tab_chart:
    st.markdown('<div class="chart-card">', unsafe_allow_html=True)

    st.markdown(
        f'<div class="section-title">Price vs {ratio_name(selected_ratio)}</div>',
        unsafe_allow_html=True,
    )

    if not active_signals:
        st.info("Select at least one signal overlay in the sidebar.")

    ratio_has_data = selected_ratio in df.columns and df[selected_ratio].notna().sum() > 5
    if not ratio_has_data:
        st.warning(
            f"{ratio_name(selected_ratio)} data unavailable for {selected_ticker}. "
            "Try switching the ratio in the sidebar."
        )

    fig = price_vs_ratio_chart(df, selected_ticker, selected_ratio, active_signals)
    fig.update_layout(
        plot_bgcolor="#FFFFFF",
        paper_bgcolor="#FFFFFF",
        font=dict(family="Inter", size=12),
        margin=dict(l=50, r=50, t=60, b=40),
    )
    st.plotly_chart(fig, use_container_width=True)
    st.markdown('</div>', unsafe_allow_html=True)


# ── Tab 2: Stats Table ────────────────────────────────────────────────────────

with tab_stats:
    left, right = st.columns([3, 2])

    with left:
        st.markdown(
            f'<div class="section-title">Win-Rate Statistics — {selected_ticker}</div>',
            unsafe_allow_html=True,
        )
        live_stats = generate_stats(df, selected_ticker)

        if live_stats.empty:
            st.warning("No signal events found for this ticker.")
        else:
            def highlight_wr(val):
                try:
                    v = float(str(val).replace("%", ""))
                    if v >= 60:   return "background-color:#ECFDF5;color:#065F46;font-weight:600"
                    elif v >= 50: return "background-color:#FFFBEB;color:#92400E;font-weight:600"
                    elif v > 0:   return "background-color:#FEF2F2;color:#991B1B;font-weight:600"
                except Exception:
                    pass
                return ""

            win_cols = [c for c in live_stats.columns if "Win Rate" in c]
            st.dataframe(
                live_stats.style.map(highlight_wr, subset=win_cols),
                use_container_width=True, hide_index=True,
            )
            st.caption("🟢 ≥60%  🟡 50–60%  🔴 <50%  (min 3 events recommended for reliability)")

    with right:
        st.markdown('<div class="section-title">Win Rate Chart</div>', unsafe_allow_html=True)
        db_stats = all_stats[all_stats["Ticker"] == selected_ticker] if not all_stats.empty else pd.DataFrame()
        if not db_stats.empty:
            bar_fig = win_rate_bar_chart(db_stats, selected_ticker)
            bar_fig.update_layout(
                paper_bgcolor="#F5F6FA",
                plot_bgcolor="#F5F6FA",
                font=dict(family="Inter"),
                margin=dict(l=10, r=40, t=40, b=20),
            )
            st.plotly_chart(bar_fig, use_container_width=True)
        else:
            st.info("Run `python run_phase2.py` to populate the win-rate chart.")


# ── Tab 3: Signal Events ──────────────────────────────────────────────────────

with tab_signals:
    st.markdown(
        f'<div class="section-title">All Signal Events — {selected_ticker}</div>',
        unsafe_allow_html=True,
    )

    sig_rows = []
    for sig_col, label in SIGNAL_LABELS.items():
        if sig_col not in df.columns:
            continue
        for date_idx in df.index[df[sig_col] == 1]:
            row = df.loc[date_idx]
            sig_rows.append({
                "Date":        date_idx.date(),
                "Signal":      label,
                "Price (THB)": round(float(row["Close"]), 2),
                "P/E":  round(float(row["PE"]), 2) if pd.notna(row.get("PE")) else None,
                "P/S":  round(float(row["PS"]), 2) if pd.notna(row.get("PS")) else None,
                "P/B":  round(float(row["PB"]), 2) if pd.notna(row.get("PB")) else None,
            })

    if sig_rows:
        events_df = pd.DataFrame(sig_rows).sort_values("Date", ascending=False)
        st.dataframe(events_df, use_container_width=True, hide_index=True)
        st.caption(f"{len(events_df)} total signal events")

        csv = events_df.to_csv(index=False).encode("utf-8")
        st.download_button(
            "⬇️ Download CSV",
            data=csv,
            file_name=f"signals_{selected_ticker.replace('.', '_')}.csv",
            mime="text/csv",
        )
    else:
        st.warning("No signal events found for this ticker.")


# ── Tab 4: SET100 Heatmap ─────────────────────────────────────────────────────

with tab_heatmap:
    st.markdown('<div class="section-title">SET100 — Win Rate Heatmap</div>', unsafe_allow_html=True)

    if all_stats.empty:
        st.info("Run `python run_phase2.py` first to build the heatmap data.")
    else:
        hw_col1, hw_col2 = st.columns([1, 4])
        with hw_col1:
            heatmap_window = st.radio(
                "Horizon", options=[5, 10, 20], index=2,
                format_func=lambda x: f"{x} days",
            )

        heat_fig = set100_heatmap(all_stats, window=heatmap_window)
        heat_fig.update_layout(font=dict(family="Inter"), paper_bgcolor="#F5F6FA")
        st.plotly_chart(heat_fig, use_container_width=True)

        st.markdown('<div class="section-title">Top Signals by Win Rate</div>', unsafe_allow_html=True)
        col_win = f"win_rate_{heatmap_window}d"
        if col_win in all_stats.columns:
            top = (
                all_stats[pd.to_numeric(all_stats["occurrences"], errors="coerce") >= 3]
                .assign(**{col_win: pd.to_numeric(all_stats[col_win], errors="coerce")})
                .sort_values(col_win, ascending=False)
                .head(20)[["Ticker", "Signal", "occurrences", col_win, f"avg_ret_{heatmap_window}d"]]
                .rename(columns={
                    "occurrences": "N",
                    col_win: f"Win Rate {heatmap_window}d %",
                    f"avg_ret_{heatmap_window}d": f"Avg Return {heatmap_window}d %",
                })
            )
            st.dataframe(top, use_container_width=True, hide_index=True)


# ── Footer ────────────────────────────────────────────────────────────────────

st.markdown("""
<div style="margin-top:32px; text-align:center; color:#9CA3AF; font-size:11px;">
  SET Value Desk &nbsp;·&nbsp; Data: Yahoo Finance &nbsp;·&nbsp;
  No lookahead bias &nbsp;·&nbsp; Signals use .shift(1) &nbsp;·&nbsp;
  For internal use only
</div>
""", unsafe_allow_html=True)
