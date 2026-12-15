import argparse
import json
import signal
from datetime import UTC, datetime
from threading import Event

from .model import SLOT, boundary, catalog, reading
from .service import run, setting
from .storage import ClickHouse


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--memory", action="store_true", help="Пять примеров без базы")
    parser.add_argument("--once", action="store_true", help="Остановиться после дозагрузки")
    args = parser.parse_args()
    if args.memory:
        start = boundary(datetime.now(UTC)) - SLOT
        for user, device in catalog(5, 42):
            print(json.dumps(reading(user, device, start)))
        return

    stop = Event()
    for sig in (signal.SIGINT, signal.SIGTERM):
        signal.signal(sig, lambda *_: stop.set())
    db = ClickHouse(stop, setting("MAX_RETRIES", 6, 0, 12))
    run(db, stop, args.once)


if __name__ == "__main__":
    main()
