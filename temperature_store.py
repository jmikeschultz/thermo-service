# temperature_store.py
import glob
import threading
import time
import sqlite3
from datetime import datetime, timedelta
from typing import List, Dict, Any, Optional

DB_PATH = "temperature.db"
SENSOR_BASE_DIR = "/sys/bus/w1/devices/"
SENSOR_GLOB = "28-*"
SENSOR_FILE_NAME = "w1_slave"

# Log to DB every 15 minutes
POLL_INTERVAL_SECONDS = 15 * 60  # 900 seconds

_stop_event = threading.Event()
_logger_thread: Optional[threading.Thread] = None
_SENSOR_FILE_PATH: Optional[str] = None


# ---------- Sensor reading ----------

def _find_sensor_file() -> str:
    matches = glob.glob(SENSOR_BASE_DIR + SENSOR_GLOB)
    if not matches:
        raise RuntimeError("No 1-wire temperature sensor found under /sys/bus/w1/devices/")
    device_folder = matches[0]
    return f"{device_folder}/{SENSOR_FILE_NAME}"


def read_temperature_c() -> float:
    """
    Read temperature in Celsius from the 1-wire sensor via sysfs.
    Assumes w1-gpio and w1-therm are already loaded.
    """
    global _SENSOR_FILE_PATH

    if _SENSOR_FILE_PATH is None:
        _SENSOR_FILE_PATH = _find_sensor_file()

    with open(_SENSOR_FILE_PATH, "r") as f:
        lines = f.readlines()

    if len(lines) < 2:
        raise RuntimeError("Unexpected sensor file format")

    if not lines[0].strip().endswith("YES"):
        raise RuntimeError("Sensor CRC check failed")

    parts = lines[1].split("t=")
    if len(parts) != 2:
        raise RuntimeError("Temperature data not found in sensor output")

    temp_raw = parts[1].strip()
    temp_c = float(temp_raw) / 1000.0
    return temp_c


# ---------- SQLite helpers ----------

def init_db() -> None:
    conn = sqlite3.connect(DB_PATH)
    try:
        cur = conn.cursor()
        cur.execute(
            """
            CREATE TABLE IF NOT EXISTS readings (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                ts TEXT NOT NULL,       -- ISO8601 UTC timestamp
                temp_c REAL NOT NULL
            )
            """
        )
        cur.execute("CREATE INDEX IF NOT EXISTS idx_readings_ts ON readings(ts)")
        conn.commit()
    finally:
        conn.close()


def _insert_reading(ts: str, temp_c: float) -> None:
    conn = sqlite3.connect(DB_PATH)
    try:
        cur = conn.cursor()
        cur.execute(
            "INSERT INTO readings (ts, temp_c) VALUES (?, ?)",
            (ts, temp_c),
        )
        conn.commit()
    finally:
        conn.close()


def get_readings(window_minutes: int) -> List[Dict[str, Any]]:
    """
    Return readings from the last `window_minutes` minutes.
    """
    conn = sqlite3.connect(DB_PATH)
    try:
        conn.row_factory = sqlite3.Row
        cur = conn.cursor()
        cutoff = datetime.utcnow() - timedelta(minutes=window_minutes)
        # use millis so cutoff compares cleanly to newer rows
        cutoff_iso = cutoff.isoformat(timespec="milliseconds")

        cur.execute(
            """
            SELECT ts, temp_c
            FROM readings
            WHERE ts >= ?
            ORDER BY ts ASC
            """,
            (cutoff_iso,),
        )
        rows = cur.fetchall()
        return [
            {
                "timestamp": row["ts"],
                "temp_c": row["temp_c"],
            }
            for row in rows
        ]
    finally:
        conn.close()


# ---------- Background logging thread ----------

def _logging_loop() -> None:
    """
    Background thread:
    periodically reads the sensor and writes to SQLite.
    """
    while not _stop_event.is_set():
        try:
            temp_c = read_temperature_c()
            # Use milliseconds precision for JS-friendly Date parsing
            ts = datetime.utcnow().isoformat(timespec="milliseconds")
            _insert_reading(ts, temp_c)
        except Exception as e:
            print(f"[temperature_store] Error in logging loop: {e}")
        time.sleep(POLL_INTERVAL_SECONDS)


def start_logging() -> None:
    """
    Initialize DB and start the background logging thread.
    Safe to call once at app startup.
    """
    global _logger_thread

    init_db()
    _stop_event.clear()
    _logger_thread = threading.Thread(target=_logging_loop, daemon=True)
    _logger_thread.start()
    print("[temperature_store] Logging thread started")


def stop_logging(timeout: float = 5.0) -> None:
    """
    Signal the logging thread to stop and wait for it.
    """
    global _logger_thread

    _stop_event.set()
    if _logger_thread is not None:
        _logger_thread.join(timeout=timeout)
        print("[temperature_store] Logging thread stopped")
        _logger_thread = None
