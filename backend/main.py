"""Read-only API for the eval results shown on the web page."""
import json
from pathlib import Path

from fastapi import FastAPI

app = FastAPI(title="Rootly eval results")
RESULTS = Path(__file__).with_name("results.json")

@app.get("/")
def health():
    return {"status": "ok"}

@app.get("/results")
def results():
    return json.loads(RESULTS.read_text(encoding="utf-8"))
