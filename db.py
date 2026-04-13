import sqlite3
from pathlib import Path

DB_PATH = Path(__file__).parent / "vessels.db"


def get_connection() -> sqlite3.Connection:
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL")
    return conn


def init_db() -> None:
    conn = get_connection()
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS vessels (
            mmsi TEXT NOT NULL,
            name TEXT,
            latitude REAL NOT NULL,
            longitude REAL NOT NULL,
            speed REAL,
            heading REAL,
            timestamp TEXT NOT NULL,
            message_type INTEGER NOT NULL
        )
        """
    )
    conn.execute(
        "CREATE INDEX IF NOT EXISTS idx_vessels_mmsi ON vessels (mmsi)"
    )
    conn.execute(
        "CREATE INDEX IF NOT EXISTS idx_vessels_name ON vessels (name)"
    )
    conn.commit()
    conn.close()


def insert_position(
    mmsi: str,
    name: str | None,
    latitude: float,
    longitude: float,
    speed: float | None,
    heading: float | None,
    timestamp: str,
    message_type: int,
) -> None:
    conn = get_connection()
    conn.execute(
        """
        INSERT INTO vessels (mmsi, name, latitude, longitude, speed, heading, timestamp, message_type)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (mmsi, name, latitude, longitude, speed, heading, timestamp, message_type),
    )
    conn.commit()
    conn.close()


def list_vessels() -> list[sqlite3.Row]:
    conn = get_connection()
    rows = conn.execute(
        """
        SELECT mmsi, name, latitude, longitude, speed, heading, timestamp
        FROM vessels
        GROUP BY mmsi
        HAVING timestamp = MAX(timestamp)
        ORDER BY timestamp DESC
        """
    ).fetchall()
    conn.close()
    return rows


def search_by_name(name: str) -> list[sqlite3.Row]:
    conn = get_connection()
    rows = conn.execute(
        """
        SELECT mmsi, name, latitude, longitude, speed, heading, timestamp
        FROM vessels
        WHERE name LIKE ?
        GROUP BY mmsi
        HAVING timestamp = MAX(timestamp)
        ORDER BY timestamp DESC
        """,
        (f"%{name}%",),
    ).fetchall()
    conn.close()
    return rows


def get_vessel_route(mmsi: str, limit: int = 200) -> list[sqlite3.Row]:
    """Return chronological position history for a vessel."""
    conn = get_connection()
    rows = conn.execute(
        """
        SELECT latitude, longitude, speed, heading, timestamp
        FROM vessels
        WHERE mmsi = ? AND message_type IN (1, 2, 3)
        ORDER BY timestamp DESC
        LIMIT ?
        """,
        (mmsi, limit),
    ).fetchall()
    conn.close()
    return list(reversed(rows))
