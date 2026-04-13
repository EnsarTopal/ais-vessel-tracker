import json
import time
from datetime import datetime, timezone

import websocket

from db import init_db, insert_position

AISSTREAM_URL = "wss://stream.aisstream.io/v0/stream"


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _heading(report: dict) -> float | None:
    """Use TrueHeading if valid (not 511), otherwise fall back to Cog."""
    hdg = report.get("TrueHeading")
    if hdg is not None and hdg != 511:
        return hdg
    return report.get("Cog")


def parse_position_report(message: dict) -> dict | None:
    meta = message.get("MetaData", {})
    report = message.get("Message", {}).get("PositionReport")
    if report is None:
        return None
    return {
        "mmsi": str(meta.get("MMSI", "")),
        "name": meta.get("ShipName", "").strip() or None,
        "latitude": report.get("Latitude"),
        "longitude": report.get("Longitude"),
        "speed": report.get("Sog"),
        "heading": _heading(report),
        "timestamp": meta.get("time_utc") or _now(),
        "message_type": 1,
    }


def parse_class_b_report(message: dict) -> dict | None:
    meta = message.get("MetaData", {})
    report = message.get("Message", {}).get("StandardClassBPositionReport")
    if report is None:
        return None
    return {
        "mmsi": str(meta.get("MMSI", "")),
        "name": meta.get("ShipName", "").strip() or None,
        "latitude": report.get("Latitude"),
        "longitude": report.get("Longitude"),
        "speed": report.get("Sog"),
        "heading": _heading(report),
        "timestamp": meta.get("time_utc") or _now(),
        "message_type": 18,
    }


def parse_static_report(message: dict) -> dict | None:
    meta = message.get("MetaData", {})
    report = message.get("Message", {}).get("ShipStaticData")
    if report is None:
        return None
    return {
        "mmsi": str(meta.get("MMSI", "")),
        "name": report.get("Name", "").strip() or meta.get("ShipName", "").strip() or None,
        "latitude": meta.get("latitude", 0.0),
        "longitude": meta.get("longitude", 0.0),
        "speed": None,
        "heading": None,
        "timestamp": meta.get("time_utc") or _now(),
        "message_type": 5,
    }


PARSERS = {
    "PositionReport": parse_position_report,
    "StandardClassBPositionReport": parse_class_b_report,
    "ShipStaticData": parse_static_report,
}


THROTTLE_SECONDS = 30   # ignore same vessel within this window
BATCH_SIZE = 50         # flush to DB every N messages
PRINT_EVERY = 20        # print to console every N saved messages


def track(api_key: str) -> None:
    init_db()

    subscribe_msg = json.dumps(
        {
            "APIKey": api_key,
            "BoundingBoxes": [[[-90, -180], [90, 180]]],
        }
    )

    last_seen: dict[str, float] = {}   # mmsi → unix timestamp of last DB write
    batch: list[dict] = []
    saved_count = 0

    def flush(b: list[dict]) -> None:
        if not b:
            return
        conn = __import__("db").get_connection()
        conn.executemany(
            "INSERT INTO vessels (mmsi, name, latitude, longitude, speed, heading, timestamp, message_type) "
            "VALUES (:mmsi, :name, :latitude, :longitude, :speed, :heading, :timestamp, :message_type)",
            b,
        )
        conn.commit()
        conn.close()

    def on_open(ws: websocket.WebSocketApp) -> None:
        ws.send(subscribe_msg)
        print("Connected. Receiving AIS data (Ctrl+C to stop)...\n")

    def on_message(ws: websocket.WebSocketApp, raw: str | bytes) -> None:
        nonlocal saved_count

        try:
            message = json.loads(raw)
        except json.JSONDecodeError:
            return

        msg_type = message.get("MessageType", "")
        parser = PARSERS.get(msg_type)
        if parser is None:
            return

        data = parser(message)
        if data is None or not data["mmsi"]:
            return

        # Throttle: skip if same vessel updated recently
        now_ts = time.monotonic()
        if now_ts - last_seen.get(data["mmsi"], 0) < THROTTLE_SECONDS:
            return
        last_seen[data["mmsi"]] = now_ts

        batch.append(data)

        if len(batch) >= BATCH_SIZE:
            flush(batch)
            batch.clear()

        saved_count += 1
        if saved_count % PRINT_EVERY == 0:
            label = data["name"] or "Unknown"
            print(
                f"[{saved_count:>6} saved] {label} (MMSI: {data['mmsi']}) "
                f"@ {data['latitude']:.4f}, {data['longitude']:.4f} "
                f"| SOG: {data['speed']}"
            )

    def on_error(ws: websocket.WebSocketApp, error: Exception) -> None:
        print(f"WebSocket error: {error}")

    def on_close(ws: websocket.WebSocketApp, code: int, reason: str) -> None:
        flush(batch)
        batch.clear()
        print(f"Connection closed (code={code}). Reconnecting in 5s...")

    while True:
        print("Connecting to aisstream.io...")
        ws = websocket.WebSocketApp(
            AISSTREAM_URL,
            on_open=on_open,
            on_message=on_message,
            on_error=on_error,
            on_close=on_close,
        )
        try:
            ws.run_forever()
        except KeyboardInterrupt:
            flush(batch)
            print("\nStopped.")
            break
        time.sleep(5)
