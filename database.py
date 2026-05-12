"""
database.py - SQLite storage layer for Phase 2.

Tables:
  stats        - win-rate summary (one row per ticker + signal type)
  signal_events - every individual signal date across all tickers
  run_log      - which tickers were processed, skipped, or failed
"""

import os
import sqlite3
import pandas as pd
from datetime import datetime

DB_PATH = os.path.join(os.path.dirname(__file__), "output", "trinity.db")


def get_connection() -> sqlite3.Connection:
    os.makedirs(os.path.dirname(DB_PATH), exist_ok=True)
    return sqlite3.connect(DB_PATH)


def init_db():
    """Create tables if they don't exist."""
    with get_connection() as conn:
        conn.executescript("""
            CREATE TABLE IF NOT EXISTS stats (
                id            INTEGER PRIMARY KEY AUTOINCREMENT,
                run_timestamp TEXT,
                ticker        TEXT,
                signal        TEXT,
                occurrences   INTEGER,
                price_up_5d   INTEGER,
                win_rate_5d   REAL,
                avg_ret_5d    REAL,
                price_up_10d  INTEGER,
                win_rate_10d  REAL,
                avg_ret_10d   REAL,
                price_up_20d  INTEGER,
                win_rate_20d  REAL,
                avg_ret_20d   REAL,
                UNIQUE(run_timestamp, ticker, signal)
            );

            CREATE TABLE IF NOT EXISTS signal_events (
                id            INTEGER PRIMARY KEY AUTOINCREMENT,
                run_timestamp TEXT,
                ticker        TEXT,
                signal_type   TEXT,
                signal_date   TEXT,
                close_price   REAL,
                pe_ratio      REAL,
                ps_ratio      REAL,
                pb_ratio      REAL
            );

            CREATE TABLE IF NOT EXISTS run_log (
                id            INTEGER PRIMARY KEY AUTOINCREMENT,
                run_timestamp TEXT,
                ticker        TEXT,
                status        TEXT,   -- 'ok', 'skipped', 'failed'
                rows          INTEGER,
                notes         TEXT
            );
        """)


def _parse_pct(val) -> float:
    """Convert '12.3%' or 12.3 or 'N/A' to float or None."""
    if val in (None, "N/A", ""):
        return None
    try:
        return float(str(val).replace("%", ""))
    except ValueError:
        return None


def save_stats(stats_df: pd.DataFrame, run_ts: str):
    """Insert or replace rows in the stats table."""
    if stats_df.empty:
        return

    def col(df, name):
        return df[name] if name in df.columns else None

    with get_connection() as conn:
        for _, row in stats_df.iterrows():
            conn.execute("""
                INSERT OR REPLACE INTO stats
                  (run_timestamp, ticker, signal, occurrences,
                   price_up_5d,  win_rate_5d,  avg_ret_5d,
                   price_up_10d, win_rate_10d, avg_ret_10d,
                   price_up_20d, win_rate_20d, avg_ret_20d)
                VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)
            """, (
                run_ts,
                row.get("Ticker"),
                row.get("Signal"),
                row.get("Occurrences"),
                row.get("Price Up 5d"),  _parse_pct(row.get("Win Rate 5d %")),  _parse_pct(row.get("Avg Return 5d %")),
                row.get("Price Up 10d"), _parse_pct(row.get("Win Rate 10d %")), _parse_pct(row.get("Avg Return 10d %")),
                row.get("Price Up 20d"), _parse_pct(row.get("Win Rate 20d %")), _parse_pct(row.get("Avg Return 20d %")),
            ))


def save_signal_events(df: pd.DataFrame, ticker: str, run_ts: str):
    """Insert all individual signal events for a ticker."""
    sig_cols = [c for c in df.columns if c.startswith("sig_")]
    rows = []
    for sig_col in sig_cols:
        for date in df.index[df[sig_col] == 1]:
            row_data = df.loc[date]
            rows.append((
                run_ts, ticker, sig_col, str(date.date()),
                float(row_data.get("Close", 0) or 0),
                float(row_data.get("PE",    0) or 0) if pd.notna(row_data.get("PE"))    else None,
                float(row_data.get("PS",    0) or 0) if pd.notna(row_data.get("PS"))    else None,
                float(row_data.get("PB",    0) or 0) if pd.notna(row_data.get("PB"))    else None,
            ))

    if rows:
        with get_connection() as conn:
            conn.executemany("""
                INSERT INTO signal_events
                  (run_timestamp, ticker, signal_type, signal_date,
                   close_price, pe_ratio, ps_ratio, pb_ratio)
                VALUES (?,?,?,?,?,?,?,?)
            """, rows)


def log_ticker(ticker: str, status: str, rows: int, notes: str, run_ts: str):
    with get_connection() as conn:
        conn.execute("""
            INSERT INTO run_log (run_timestamp, ticker, status, rows, notes)
            VALUES (?,?,?,?,?)
        """, (run_ts, ticker, status, rows, notes))


def query_stats(ticker: str = None) -> pd.DataFrame:
    """Read stats table, optionally filtered by ticker."""
    sql = "SELECT * FROM stats"
    params = []
    if ticker:
        sql += " WHERE ticker = ?"
        params.append(ticker)
    sql += " ORDER BY ticker, signal"
    with get_connection() as conn:
        return pd.read_sql_query(sql, conn, params=params)


def query_signals(ticker: str = None, signal_type: str = None) -> pd.DataFrame:
    """Read signal_events table with optional filters."""
    conditions, params = [], []
    if ticker:
        conditions.append("ticker = ?")
        params.append(ticker)
    if signal_type:
        conditions.append("signal_type = ?")
        params.append(signal_type)
    sql = "SELECT * FROM signal_events"
    if conditions:
        sql += " WHERE " + " AND ".join(conditions)
    sql += " ORDER BY ticker, signal_date"
    with get_connection() as conn:
        return pd.read_sql_query(sql, conn, params=params)
