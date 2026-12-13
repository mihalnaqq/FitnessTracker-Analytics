from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from math import exp
from random import Random
from uuid import NAMESPACE_URL, uuid5

SLOT = timedelta(minutes=5)
ACTIVITIES = [
    (1, "Покой", "Отдых"),
    (2, "Ходьба", "Пешая активность"),
    (3, "Бег", "Пешая активность"),
    (4, "Велосипед", "Транспорт"),
]


@dataclass(frozen=True)
class User:
    user_id: int
    name: str
    age: int
    gender: str
    weight_kg: int
    city: str


@dataclass(frozen=True)
class Device:
    device_id: int
    device_name: str
    manufacturer: str
    device_type: str
    model: str


def catalog(count, seed):
    names = ("Анна", "Павел", "Мария", "Марк", "Вера", "Егор", "Лилия", "Тимур")
    cities = ("Владивосток", "Артём", "Находка", "Уссурийск")
    models = (("Orbit", "Часы", "S2"), ("Vega", "Браслет", "Lite"), ("Nord", "Часы", "Go"))
    for i in range(1, count + 1):
        rng = Random(f"profile:{seed}:{i}")
        name = f"{names[(i - 1) % len(names)]} · {i:02d}"
        user = User(i, name, rng.randint(18, 60), "Ж" if i % 2 else "М",
                    rng.randint(52, 98), rng.choice(cities))
        yield user, Device(10000 + i, f"Tracker {i:02d}", *rng.choice(models))


def boundary(now):
    """Начало ещё не завершённой пятиминутки."""
    utc = now.astimezone(UTC)
    return utc.replace(minute=utc.minute // 5 * 5, second=0, microsecond=0)


def active_probability(hour):
    def peak(center):
        return exp(-((hour - center) / 1.8) ** 2)
    return 0.015 + 0.32 * peak(8) + 0.23 * peak(13) + 0.40 * peak(18)


def reading(user, device, start, seed=42, anomaly_rate=0.006):
    if start.tzinfo is None or start != boundary(start):
        raise ValueError("Ожидается начало пятиминутки с часовым поясом")
    start = start.astimezone(UTC)
    ts = start.strftime("%Y-%m-%d %H:%M:%S")
    key = f"fitness/{user.user_id}/{device.device_id}/{ts}"
    rng = Random(f"{seed}/{key}")
    hour = start.hour + start.minute / 60
    active = rng.random() < active_probability(hour)
    mode = rng.choices([2, 3, 4], weights=[70, 16, 14])[0] if active else 1
    minutes = rng.randint(2, 5) if active else 0
    steps, km = 0, 0.0
    if mode == 2:
        steps = rng.randint(75, 120) * minutes
        km = steps * rng.uniform(0.60, 0.83) / 1000
    elif mode == 3:
        steps = rng.randint(140, 185) * minutes
        km = steps * rng.uniform(0.88, 1.25) / 1000
    elif mode == 4:
        km = rng.uniform(12, 27) * minutes / 60

    pulse = rng.randint(*{1: (56, 83), 2: (85, 114), 3: (130, 176), 4: (115, 150)}[mode])
    intensity = {1: 1, 2: 3.5, 3: 9, 4: 6.5}[mode]
    kcal = user.weight_kg * (5 + (intensity - 1) * minutes) / 60
    anomaly = rng.random() < anomaly_rate
    if anomaly:
        if steps and rng.random() < 0.5:
            steps += 2000
        else:
            pulse = rng.randint(215, 245)

    return dict(record_id=str(uuid5(NAMESPACE_URL, key)), timestamp=ts,
                user_id=user.user_id, device_id=device.device_id, activity_id=mode,
                steps=steps, heart_rate=pulse, calories=round(kcal, 2),
                distance_km=round(km, 3), duration_minutes=minutes, is_anomaly=int(anomaly))
