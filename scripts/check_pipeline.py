"""Запуск на хосте без сторонних библиотек. Проверка только на чтение."""
import json
import os
from pathlib import Path
from urllib.request import Request, urlopen

env = dict(line.split("=", 1) for line in
           (Path(__file__).resolve().parents[1] / ".env").read_text(encoding="utf-8").splitlines()
           if "=" in line and not line.startswith("#"))


def query(sql):
    port = int(os.getenv("CHECK_CH_PORT", 18123))
    req = Request(f"http://127.0.0.1:{port}/?database=fitness&readonly=1",
                  data=(sql + " FORMAT JSON").encode(),
                  headers={"X-ClickHouse-User": "tracker", "X-ClickHouse-Key": env["CH_PASSWORD"]})
    with urlopen(req, timeout=30) as response:
        return json.load(response)["data"][0]


def check():
    stats = query("""
        SELECT count() AS n, uniqExact(record_id) AS ids,
               uniqExact(timestamp, user_id, device_id) AS slots,
               uniqExact(timestamp) AS periods, uniqExact(user_id) AS users,
               min(timestamp) AS first, max(timestamp) AS last,
               intDiv(dateDiff('minute', min(timestamp), max(timestamp)), 5)+1 AS expected,
               sum(is_anomaly) AS anomalies
        FROM fact_fitness
    """)
    print(stats)
    n = int(stats["n"])
    if not n or n != int(stats["ids"]) or n != int(stats["slots"]):
        raise SystemExit("Нет измерений или обнаружены дубликаты")
    if n != int(stats["expected"]) * int(env["GENERATOR_USERS"]):
        raise SystemExit("Неполная история. Проверьте число пользователей и логи загрузки")
    if int(query("SELECT count() AS n FROM v_fitness_enriched")["n"]) != n:
        raise SystemExit("Ошибка связи со справочниками")

    for table, keys in [("hourly_activity_agg", "toStartOfHour(timestamp), user_id, activity_id"),
                        ("daily_user_agg", "toDate(timestamp), user_id")]:
        group = "hour, user_id, activity_id" if table.startswith("hour") else "day, user_id"
        result = query(f"""
            SELECT count() AS errors FROM (
                SELECT k FROM (
                    SELECT tuple({keys}) AS k, toInt64(steps) AS s, calories AS c,
                           distance_km AS d, toInt64(duration_minutes) AS m,
                           toInt64(heart_rate) AS p, toInt64(is_anomaly) AS a, 1 AS r
                    FROM fact_fitness
                    UNION ALL
                    SELECT tuple({group}), -toInt64(step_sum), -calories_sum,
                           -distance_sum, -toInt64(duration_sum), -toInt64(pulse_sum),
                           -toInt64(anomaly_count), -toInt64(reading_count)
                    FROM {table}
                ) GROUP BY k
                HAVING sum(s) != 0 OR abs(sum(c)) > 0.00001 OR abs(sum(d)) > 0.00001
                    OR sum(m) != 0 OR sum(p) != 0 OR sum(a) != 0 OR sum(r) != 0
            )
        """)
        if int(result["errors"]):
            raise SystemExit(f"{table}: расхождения в {result['errors']} группах")
        print(f"{table}: все группы совпадают")


if __name__ == "__main__":
    check()
