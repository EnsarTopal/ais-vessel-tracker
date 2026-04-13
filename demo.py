"""
Demo mode — generates realistic vessel movement data for UI testing.
Vessels follow actual major shipping lanes and update every 3 seconds.
"""

import asyncio
import math
import random
from datetime import datetime, timezone

from db import init_db, insert_position

# Major shipping lanes: (name, start_lat, start_lon, end_lat, end_lon, base_speed)
ROUTES = [
    ("English Channel",      51.0,   1.5,  50.0,  -2.0, 14.0),
    ("North Sea",            57.0,   3.0,  53.5,   8.5, 12.0),
    ("Mediterranean West",   36.0,  -5.5,  38.0,  13.0, 13.5),
    ("Suez Approach",        28.0,  33.0,  24.0,  37.5, 11.0),
    ("Strait of Malacca",     1.5, 104.0,   5.5, 100.0, 15.0),
    ("English Channel East", 51.5,   2.0,  52.0,   4.5, 13.0),
    ("Bay of Biscay",        46.0,  -8.0,  44.0,  -2.0, 10.0),
    ("Dover Strait",         51.0,   1.2,  51.2,   2.2, 16.0),
    ("Turkish Straits",      41.0,  28.5,  40.5,  29.5,  9.0),
    ("Singapore Strait",      1.2, 103.5,   1.3, 104.5, 14.0),
    ("Taiwan Strait",        24.0, 120.0,  26.0, 121.5, 13.5),
    ("Hormuz Approach",      24.5,  57.0,  25.5,  58.5, 11.5),
    ("Caribbean Sea",        12.0, -70.0,  15.0, -75.0, 14.0),
    ("US East Coast",        37.0, -75.0,  41.0, -71.5, 13.0),
    ("Gulf of Mexico",       25.0, -90.0,  27.0, -95.0, 11.0),
]

VESSEL_NAMES = [
    "EVER GIVEN", "MSC OSCAR", "MAERSK MCKINNEY", "CMA CGM MARCO POLO",
    "COSCO SHIPPING UNIVERSE", "OOCL HONG KONG", "MSC ZINA", "ATLANTIC STAR",
    "NORDIC BREEZE", "PACIFIC VOYAGER", "EVER EXCEL", "CSCL GLOBE",
    "MOL TRIUMPH", "NYK APHRODITE", "HYUNDAI UNITY", "HAMBURG BRIDGE",
    "ATLANTIC CONVEYOR", "BLUE MARLIN", "GREAT WALL", "HAPPY DOVER",
    "NORDIC HAMBURG", "ELBE HIGHWAY", "TRANS FUTURE", "ORIENT PHOENIX",
    "MEDITERRANEAN SEA", "ADRIATIC PEARL", "BLACK SEA STAR", "BERING TRADER",
]

VESSEL_TYPES = ["🚢", "⛴", "🛳"]


def bearing(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Calculate initial bearing between two points."""
    d_lon = math.radians(lon2 - lon1)
    lat1_r = math.radians(lat1)
    lat2_r = math.radians(lat2)
    x = math.sin(d_lon) * math.cos(lat2_r)
    y = math.cos(lat1_r) * math.sin(lat2_r) - math.sin(lat1_r) * math.cos(lat2_r) * math.cos(d_lon)
    return (math.degrees(math.atan2(x, y)) + 360) % 360


class Vessel:
    def __init__(self, idx: int, route: tuple) -> None:
        name, s_lat, s_lon, e_lat, e_lon, spd = route
        self.mmsi = str(200000000 + idx)
        self.name = random.choice(VESSEL_NAMES) + f" {idx + 1}"
        self.lat = s_lat + random.uniform(-0.5, 0.5)
        self.lon = s_lon + random.uniform(-0.5, 0.5)
        self.dest_lat = e_lat
        self.dest_lon = e_lon
        self.speed = spd + random.uniform(-2.0, 2.0)
        self.heading = bearing(self.lat, self.lon, self.dest_lat, self.dest_lon)
        # Pre-build a route history of 40 points
        self._history: list[tuple[float, float]] = self._build_history()

    def _build_history(self) -> list[tuple[float, float]]:
        points = []
        lat, lon = self.lat, self.lon
        for _ in range(40):
            lat -= random.uniform(0.01, 0.05)
            lon -= random.uniform(0.01, 0.05)
            points.append((lat, lon))
        return list(reversed(points))

    def step(self, dt: float = 3.0) -> None:
        """Move vessel toward destination."""
        dist_deg = self.speed * dt / 3600.0
        d_lat = self.dest_lat - self.lat
        d_lon = self.dest_lon - self.lon
        total = math.sqrt(d_lat ** 2 + d_lon ** 2) or 1e-9
        self.lat += (d_lat / total) * dist_deg + random.uniform(-0.002, 0.002)
        self.lon += (d_lon / total) * dist_deg + random.uniform(-0.002, 0.002)
        self.heading = bearing(self.lat, self.lon, self.dest_lat, self.dest_lon)

        # Bounce back when reaching destination
        if abs(self.lat - self.dest_lat) < 0.3 and abs(self.lon - self.dest_lon) < 0.3:
            self.dest_lat, self.dest_lon = (
                self.lat + random.uniform(-2, 2),
                self.lon + random.uniform(-2, 2),
            )


def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


async def run_demo() -> None:
    init_db()

    vessels = [Vessel(i, ROUTES[i % len(ROUTES)]) for i in range(len(VESSEL_NAMES))]

    # Seed history so route drawing works immediately
    print(f"Seeding route history for {len(vessels)} vessels...")
    for v in vessels:
        for lat, lon in v._history:
            insert_position(
                mmsi=v.mmsi, name=v.name,
                latitude=lat, longitude=lon,
                speed=v.speed, heading=v.heading,
                timestamp=now_iso(), message_type=1,
            )

    print(f"Demo running — {len(vessels)} vessels moving in real time. Ctrl+C to stop.\n")

    tick = 0
    while True:
        for v in vessels:
            v.step()
            insert_position(
                mmsi=v.mmsi, name=v.name,
                latitude=v.lat, longitude=v.lon,
                speed=round(v.speed + random.uniform(-0.5, 0.5), 1),
                heading=round(v.heading, 1),
                timestamp=now_iso(),
                message_type=1,
            )

        if tick % 10 == 0:
            print(f"[tick {tick:>4}] {len(vessels)} vessels updated — "
                  f"e.g. {vessels[0].name} @ {vessels[0].lat:.3f}, {vessels[0].lon:.3f}")
        tick += 1
        await asyncio.sleep(3)
