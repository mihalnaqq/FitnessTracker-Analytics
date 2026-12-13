import unittest
from datetime import UTC, datetime

from generator.model import SLOT, active_probability, boundary, catalog, reading


class ModelTest(unittest.TestCase):
    start = datetime(2026, 1, 1, tzinfo=UTC)

    def test_alignment(self):
        self.assertEqual(self.start, boundary(self.start.replace(minute=4, second=59)))
        with self.assertRaises(ValueError):
            reading(*next(catalog(1, 1)), self.start.replace(minute=2))

    def test_reproducibility(self):
        a, b = catalog(2, 42)
        row = reading(*a, self.start)
        self.assertEqual(row, reading(*a, self.start))
        self.assertNotEqual(row["record_id"], reading(*a, self.start + SLOT)["record_id"])
        self.assertNotEqual(row["record_id"], reading(*b, self.start)["record_id"])

    def test_modes(self):
        seen = set()
        for pair in catalog(10, 123):
            for i in range(288):
                row = reading(*pair, self.start + SLOT * i, anomaly_rate=0)
                mode = row["activity_id"]
                seen.add(mode)
                self.assertEqual(mode in (2, 3), row["steps"] > 0)
                self.assertEqual(mode == 1, row["distance_km"] == 0)
                self.assertEqual(mode == 1, row["duration_minutes"] == 0)
                self.assertLessEqual(row["duration_minutes"], 5)
                self.assertGreater(row["calories"], 0)
                self.assertEqual(row["is_anomaly"], 0)
        self.assertEqual(seen, {1, 2, 3, 4})

    def test_anomaly(self):
        row = reading(*next(catalog(1, 1)), self.start, anomaly_rate=1)
        self.assertEqual(row["is_anomaly"], 1)
        self.assertTrue(row["heart_rate"] > 200 or row["steps"] > 1200)

    def test_profile(self):
        for h in (8, 13, 18):
            self.assertGreater(active_probability(h), active_probability(3))
