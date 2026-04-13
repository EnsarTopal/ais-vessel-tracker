# AIS Vessel Tracker

Track vessels in real-time using the [aisstream.io](https://aisstream.io) WebSocket API.

## Setup

```bash
python -m venv .venv
source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -r requirements.txt
```

Create a `.env` file with your API key (get one at https://aisstream.io):

```
AISSTREAM_API_KEY=your_api_key_here
```

## Usage

**Start tracking** (streams AIS data into `vessels.db`):

```bash
python main.py track
```

**List all tracked vessels** (latest position per vessel):

```bash
python main.py list
```

**Search by name** (partial match):

```bash
python main.py search --name "EVER"
```

## AIS Message Types

| Type | Description |
|------|-------------|
| 1, 2, 3 | Position reports (lat, lon, speed, heading) |
| 5 | Static data (vessel name, dimensions, destination) |

## Project Structure

```
main.py         CLI entry point
tracker.py      WebSocket connection and AIS message parsing
db.py           SQLite database operations
vessels.db      Auto-created SQLite database
.env            API key (not committed)
```
