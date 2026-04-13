import argparse
import asyncio  # used for demo mode
import os
import sys

from dotenv import load_dotenv

from db import init_db, list_vessels, search_by_name
from tracker import track
from demo import run_demo


def print_vessels(rows: list) -> None:
    if not rows:
        print("No vessels found.")
        return

    print(f"{'MMSI':<12} {'Name':<25} {'Lat':>10} {'Lon':>11} {'SOG':>6} {'HDG':>6} {'Last Seen'}")
    print("-" * 95)
    for row in rows:
        name = row["name"] or "Unknown"
        speed = f"{row['speed']:.1f}" if row["speed"] is not None else "-"
        heading = f"{row['heading']:.0f}" if row["heading"] is not None else "-"
        print(
            f"{row['mmsi']:<12} {name:<25} {row['latitude']:>10.4f} {row['longitude']:>11.4f} "
            f"{speed:>6} {heading:>6} {row['timestamp']}"
        )


def cmd_track() -> None:
    api_key = os.getenv("AISSTREAM_API_KEY", "")
    if not api_key:
        print("Error: AISSTREAM_API_KEY not set. Add it to .env or environment.", file=sys.stderr)
        sys.exit(1)
    track(api_key)


def cmd_list() -> None:
    init_db()
    rows = list_vessels()
    print_vessels(rows)


def cmd_search(name: str) -> None:
    init_db()
    rows = search_by_name(name)
    print_vessels(rows)


def cmd_serve(host: str, port: int) -> None:
    try:
        import uvicorn
    except ImportError:
        print("Error: uvicorn not installed. Run: pip install -r requirements.txt", file=sys.stderr)
        sys.exit(1)
    print(f"Starting web interface at http://{host}:{port}")
    uvicorn.run("api:app", host=host, port=port, reload=False)


def main() -> None:
    load_dotenv()

    parser = argparse.ArgumentParser(description="AIS Vessel Tracker")
    sub = parser.add_subparsers(dest="command")

    sub.add_parser("track", help="Start tracking vessels from aisstream.io")
    sub.add_parser("list", help="List all tracked vessels (latest position)")

    search_parser = sub.add_parser("search", help="Search vessels by name")
    search_parser.add_argument("--name", required=True, help="Vessel name (partial match)")

    serve_parser = sub.add_parser("serve", help="Start the web interface")
    serve_parser.add_argument("--host", default="127.0.0.1", help="Bind host (default: 127.0.0.1)")
    serve_parser.add_argument("--port", type=int, default=8000, help="Bind port (default: 8000)")

    sub.add_parser("demo", help="Run demo mode with simulated vessels (no API key needed)")

    args = parser.parse_args()

    if args.command == "track":
        cmd_track()
    elif args.command == "list":
        cmd_list()
    elif args.command == "search":
        cmd_search(args.name)
    elif args.command == "serve":
        cmd_serve(args.host, args.port)
    elif args.command == "demo":
        asyncio.run(run_demo())
    else:
        parser.print_help()


if __name__ == "__main__":
    main()
