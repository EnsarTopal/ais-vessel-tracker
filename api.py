from pathlib import Path

from fastapi import FastAPI, HTTPException, Query
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from db import get_vessel_route, init_db, list_vessels, search_by_name

app = FastAPI(title="AIS Vessel Tracker", docs_url="/docs")

STATIC_DIR = Path(__file__).parent / "static"


@app.on_event("startup")
def on_startup() -> None:
    init_db()


# ── REST endpoints ────────────────────────────────────────────────────────────


@app.get("/api/vessels")
def api_list_vessels(search: str | None = Query(default=None)):
    rows = search_by_name(search) if search else list_vessels()
    return [
        {
            "mmsi": row["mmsi"],
            "name": row["name"] or "Unknown",
            "latitude": row["latitude"],
            "longitude": row["longitude"],
            "speed": row["speed"],
            "heading": row["heading"],
            "timestamp": row["timestamp"],
        }
        for row in rows
    ]


@app.get("/api/vessels/{mmsi}/route")
def api_vessel_route(mmsi: str, limit: int = Query(default=200, ge=1, le=1000)):
    rows = get_vessel_route(mmsi, limit)
    if not rows:
        raise HTTPException(status_code=404, detail="No route data found")
    return [
        {
            "latitude": row["latitude"],
            "longitude": row["longitude"],
            "speed": row["speed"],
            "heading": row["heading"],
            "timestamp": row["timestamp"],
        }
        for row in rows
    ]


# ── Static frontend ───────────────────────────────────────────────────────────

app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")


@app.get("/")
def index() -> FileResponse:
    return FileResponse(STATIC_DIR / "index.html")
