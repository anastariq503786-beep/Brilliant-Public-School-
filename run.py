import argparse
import os
import sys

# Ensure project root is on sys.path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from backend.config import DEFAULT_HOST, DEFAULT_PORT
from backend.database import init_db
from backend.server import run_server


def main() -> None:
    parser = argparse.ArgumentParser(description="Brilliant Public School Management Software")
    parser.add_argument("--host", default=DEFAULT_HOST, help="Bind host (default: 127.0.0.1)")
    parser.add_argument("--port", type=int, default=DEFAULT_PORT, help="Bind port (default: 8080)")
    parser.add_argument("--init-only", action="store_true", help="Initialize database and exit")
    args = parser.parse_args()

    if args.init_only:
        init_db()
        print("Database initialized successfully.")
        return

    run_server(host=args.host, port=args.port)


if __name__ == "__main__":
    main()
