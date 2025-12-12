#!/usr/bin/env python3
import sqlite3
from datetime import datetime

DB_PATH = "temperature.db"
TABLE_NAME = "readings"


def human_dt(ts: str) -> str:
    """Pretty-print an ISO timestamp as local time."""
    try:
        dt = datetime.fromisoformat(ts)
        return dt.strftime("%Y-%m-%d %H:%M:%S")
    except Exception:
        return ts


def main():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    cur = conn.cursor()

    # Check table exists
    cur.execute(
        "SELECT name FROM sqlite_master WHERE type='table' AND name=?",
        (TABLE_NAME,),
    )
    row = cur.fetchone()
    if not row:
        print(f"No table named '{TABLE_NAME}' found in {DB_PATH}")
        return

    # Count rows
    cur.execute(f"SELECT COUNT(*) AS cnt FROM {TABLE_NAME}")
    cnt = cur.fetchone()["cnt"]
    print(f"Total rows in {TABLE_NAME}: {cnt}")

    if cnt == 0:
        return

    # Show min/max timestamp
    cur.execute(
        f"SELECT MIN(ts) AS min_ts, MAX(ts) AS max_ts FROM {TABLE_NAME}"
    )
    r = cur.fetchone()
    min_ts = r["min_ts"]
    max_ts = r["max_ts"]
    print(f"Oldest ts: {min_ts}  ({human_dt(min_ts)})")
    print(f"Newest ts: {max_ts}  ({human_dt(max_ts)})")
    print()

    # Show last 20 rows
    print("Last 20 rows:")
    cur.execute(
        f"""
        SELECT id, ts, temp_c
        FROM {TABLE_NAME}
        ORDER BY ts DESC
        LIMIT 20
        """
    )
    rows = cur.fetchall()
    for r in rows:
        print(
            f"id={r['id']:4d}  ts={r['ts']}  local={human_dt(r['ts'])}  "
            f"temp_c={r['temp_c']:.2f}"
        )

    conn.close()


if __name__ == "__main__":
    main()
