"""Минимальный клиент HTTP-интерфейса ClickHouse."""
import json
import os
from dataclasses import asdict
from http.client import HTTPException
from random import uniform
from urllib.error import HTTPError
from urllib.parse import urlencode
from urllib.request import Request, urlopen

from .model import ACTIVITIES


class ClickHouse:
    def __init__(self, stop, retries):
        self.stop = stop
        self.retries = retries
        self.headers = {"X-ClickHouse-User": "tracker", "X-ClickHouse-Key": os.environ["CH_PASSWORD"]}

    def execute(self, query, payload=b""):
        params = urlencode({"database": "fitness", "query": query, "wait_end_of_query": 1})
        request = Request("http://clickhouse:8123/?" + params, data=payload, headers=self.headers)
        for attempt in range(self.retries + 1):
            if self.stop.is_set():
                raise SystemExit(0)
            try:
                with urlopen(request, timeout=15) as result:
                    return result.read().decode().strip()
            except HTTPError as exc:
                if exc.code < 500 or attempt == self.retries:
                    raise RuntimeError(exc.read().decode()[:800]) from exc
            except (OSError, HTTPException):
                if attempt == self.retries:
                    raise
            delay = min(2 ** attempt, 30) + uniform(0, 0.5)
            print(f"ClickHouse недоступен. Повтор через {delay:.1f} с")
            self.stop.wait(delay)

    def insert(self, table, rows):
        data = "\n".join(json.dumps(row, ensure_ascii=False) for row in rows)
        self.execute(f"INSERT INTO {table} FORMAT JSONEachRow", data.encode())

    def seed(self, pairs):
        self.insert("dim_users", [asdict(user) for user, _ in pairs])
        self.insert("dim_devices", [asdict(device) for _, device in pairs])
        fields = ("activity_id", "activity_name", "activity_category")
        self.insert("dim_activities", [dict(zip(fields, row)) for row in ACTIVITIES])

    def existing(self, start, end):
        result = self.execute(
            "SELECT toUnixTimestamp(timestamp), user_id, device_id FROM fact_fitness "
            f"WHERE timestamp >= {int(start.timestamp())} AND timestamp < {int(end.timestamp())}"
        )
        return {tuple(map(int, row.split())) for row in result.splitlines()}
