# Thermo Service

FastAPI app that reads a 1-wire temperature sensor on a Raspberry Pi, logs to SQLite,
and serves a simple graph + current temperature.

## Run locally

```bash
python3 -m venv venv
source venv/bin/activate
pip install fastapi uvicorn jinja2
uvicorn app:app --host 0.0.0.0 --port 8080
