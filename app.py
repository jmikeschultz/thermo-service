# app.py
from datetime import datetime
from typing import Any

from fastapi import FastAPI, Query, Request, HTTPException
from fastapi.responses import JSONResponse
from fastapi.templating import Jinja2Templates
from fastapi.staticfiles import StaticFiles  # <-- ADD THIS

import temperature_store as store

app = FastAPI()
templates = Jinja2Templates(directory="templates")

# serve /static/*
app.mount("/static", StaticFiles(directory="static"), name="static")  # <-- ADD THIS

# ------------ UNIT CONFIG ------------
# Change this to "C" if you want everything displayed in Celsius.
TEMP_UNITS = "F"  # "F" or "C"

# Base Fahrenheit range; MIN/MAX for display will be derived from this
MIN_TEMP_F = 0.0
MAX_TEMP_F = 120.0

# 7 days in minutes
WEEK_MINUTES = 7 * 24 * 60


# ---------- FastAPI lifecycle ----------

@app.on_event("startup")
def on_startup() -> None:
    print("[app] Startup: starting temperature logging")
    store.start_logging()


@app.on_event("shutdown")
def on_shutdown() -> None:
    print("[app] Shutdown: stopping temperature logging")
    store.stop_logging()


# ---------- API endpoints ----------

@app.get("/api/temps")
def api_get_temps(
    # fixed upper bound: 7 days
    window_minutes: int = Query(WEEK_MINUTES, ge=1, le=WEEK_MINUTES)
) -> JSONResponse:
    """
    JSON API: return readings for the last `window_minutes` minutes.
    Data is always in Celsius; frontend converts based on TEMP_UNITS.
    """
    data = store.get_readings(window_minutes)
    return JSONResponse(data)


@app.get("/api/current_temp")
def api_current_temp() -> JSONResponse:
    """
    Live current temperature (not persisted to DB).
    Returns Celsius; frontend converts based on TEMP_UNITS.
    """
    try:
        temp_c = store.read_temperature_c()
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

    ts = datetime.utcnow().isoformat(timespec="milliseconds")
    return JSONResponse({"temp_c": temp_c, "timestamp": ts})


@app.get("/")
def index(request: Request) -> Any:
    """
    HTML page with current temperature + 7-day graph.
    """
    return templates.TemplateResponse(
        "index.html",
        {
            "request": request,
            "window_minutes": WEEK_MINUTES,
            "temp_units": TEMP_UNITS,
            "min_temp_f": MIN_TEMP_F,
            "max_temp_f": MAX_TEMP_F,
        },
    )
