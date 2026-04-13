import asyncio
import json
from datetime import datetime, timezone

import websockets

from db import init_db, insert_position

AISSTREAM_URL = "wss://stream.aisstream.io/v0/stream"


def parse_position_report(message: dict) -> dict | None:
    """Parse AIS message types 1, 2, 3 (position reports)."""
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
        "heading": report.get("TrueHeading"),
        "timestamp": meta.get("time_utc", datetime.now(timezone.utc).isoformat()),
        "message_type": message.get("MessageType", 0),
    }


def parse_static_report(message: dict) -> dict | None:
    """Parse AIS message type 5 (static and voyage data)."""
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
        "timestamp": meta.get("time_utc", datetime.now(timezone.utc).isoformat()),
        "message_type": 5,
    }


PARSERS = {
    "PositionReport": parse_position_report,
    "ShipStaticData": parse_static_report,
}


async def track(api_key: str) -> None:
    init_db()

    subscribe_msg = json.dumps(
        {
            "APIKey": api_key,
            "BoundingBoxes": [[[-90, -180], [90, 180]]],
        }
    )

    print("Connecting to aisstream.io...")

    while True:
        try:
            async with websockets.connect(AISSTREAM_URL) as ws:
                await ws.send(subscribe_msg)
                print("Connected. Receiving AIS data (Ctrl+C to stop)...\n")

                async for raw in ws:
                    message = json.loads(raw)
                    msg_type = message.get("MessageType", "")
                    parser = PARSERS.get(msg_type)
                    if parser is None:
                        continue

                    data = parser(message)
                    if data is None:
                        continue

                    insert_position(**data)

                    label = data["name"] or "Unknown"
                    print(
                        f"[{msg_type}] {label} (MMSI: {data['mmsi']}) "
                        f"@ {data['latitude']:.4f}, {data['longitude']:.4f} "
                        f"| SOG: {data['speed']} | HDG: {data['heading']}"
                    )

        except (websockets.ConnectionClosed, ConnectionError) as exc:
            print(f"\nConnection lost: {exc}. Reconnecting in 5s...")
            await asyncio.sleep(5)
