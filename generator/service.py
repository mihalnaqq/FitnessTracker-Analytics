import os
from datetime import UTC, datetime, timedelta

from .model import SLOT, boundary, catalog, reading


def setting(name, default, low, high):
    value = type(default)(os.getenv("GENERATOR_" + name, default))
    if not low <= value <= high:
        raise ValueError(f"GENERATOR_{name}: допустимо от {low} до {high}")
    return value


def fill(db, pairs, start, end, size, seed, rate):
    """Дозаполняем пропущенные измерения, включая оборванный пакет."""
    batch = []
    total = 0
    while start < end:
        limit = min(start + timedelta(hours=6), end)
        existing = db.existing(start, limit)
        while start < limit:
            for user, device in pairs:
                if (int(start.timestamp()), user.user_id, device.device_id) in existing:
                    continue
                batch.append(reading(user, device, start, seed, rate))
                if len(batch) == size:
                    db.insert("fact_fitness", batch)
                    total += len(batch)
                    batch = []
            start += SLOT
    if batch:
        db.insert("fact_fitness", batch)
        total += len(batch)
    return total


def run(db, stop, once=False):
    users = setting("USERS", 24, 1, 1000)
    seed = setting("SEED", 42, 0, 2**32)
    days = setting("BACKFILL_DAYS", 2, 1, 30)
    size = setting("BATCH_SIZE", 500, 1, 100000)
    rate = setting("ANOMALY_RATE", 0.006, 0, 1)
    interval = setting("INTERVAL_SECONDS", 5, 1, 300)
    pairs = list(catalog(users, seed))
    db.seed(pairs)
    start = boundary(datetime.now(UTC)) - timedelta(days=days)
    last = int(db.execute("SELECT toUnixTimestamp(max(timestamp)) FROM fact_fitness"))
    if last:
        start = min(start, datetime.fromtimestamp(last, UTC))
    while not stop.is_set():
        end = boundary(datetime.now(UTC))
        if start < end:
            count = fill(db, pairs, start, end, size, seed, rate)
            print(f"До {end.isoformat()} добавлено {count} строк")
            start = end
        if once or stop.wait(interval):
            break
