"""
update_data.py - Daily data refresh for all SET100 tickers.

Run this every morning before opening the dashboard to get the latest prices,
recompute signals, and update the SQLite database with fresh stats.

Manual:   python update_data.py
Schedule: Windows Task Scheduler -> run daily at 09:00
          (SET closes ~16:30 BKK time, so 09:00 next morning is safe)
"""

import json
import os
import time
from datetime import datetime, date as _date

from config import TICKERS_SET100, START_DATE
from data_collector import get_data
from signal_generator import calculate_signals
from stats_analyzer import generate_stats
from database import init_db, save_stats, save_signal_events, log_ticker

RUN_TS = datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def _write_last_updated(ok: int, skipped: int, failed: int) -> None:
    path = os.path.join(os.path.dirname(__file__), "last_updated.json")
    with open(path, "w") as f:
        json.dump({"timestamp": RUN_TS, "ok": ok, "skipped": skipped, "failed": failed}, f)


def main():
    end_date = _date.today().strftime("%Y-%m-%d")   # always fresh, never frozen

    print("=" * 60)
    print(f"Daily data refresh — {RUN_TS}")
    print(f"Tickers: {len(TICKERS_SET100)}  |  End date: {end_date}")
    print("=" * 60)

    init_db()

    ok, skipped, failed = 0, 0, 0

    for i, ticker in enumerate(TICKERS_SET100, 1):
        print(f"[{i}/{len(TICKERS_SET100)}] {ticker}", end="  ", flush=True)
        t0 = time.time()
        try:
            # cache=False forces re-download regardless of cached CSV age
            df = get_data(ticker, start=START_DATE, end=end_date, cache=False)

            if df.empty or len(df) < 60:
                print(f"SKIP ({len(df)} rows)")
                log_ticker(ticker, "skipped", len(df), "insufficient data", RUN_TS)
                skipped += 1
                continue

            df = calculate_signals(df)
            stats = generate_stats(df, ticker)
            save_stats(stats, RUN_TS)
            save_signal_events(df, ticker, RUN_TS)
            log_ticker(ticker, "ok", len(df), "", RUN_TS)

            total_sig = sum(df[c].sum() for c in df.columns if c.startswith("sig_"))
            print(f"OK  {len(df)} rows  {total_sig} signals  ({time.time()-t0:.1f}s)")
            ok += 1

        except Exception as e:
            print(f"FAIL  {e}")
            log_ticker(ticker, "failed", 0, str(e), RUN_TS)
            failed += 1

    _write_last_updated(ok, skipped, failed)

    print("=" * 60)
    print(f"Done: {ok} updated  |  {skipped} skipped  |  {failed} failed")
    print(f"Wrote last_updated.json — dashboard will show fresh data on next load.")
    print("=" * 60)


if __name__ == "__main__":
    main()
