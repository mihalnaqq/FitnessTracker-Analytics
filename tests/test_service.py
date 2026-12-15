import unittest
from datetime import UTC, datetime
from unittest.mock import Mock, patch
from threading import Event

from generator.model import SLOT, catalog
from generator.service import fill, setting
from generator.storage import ClickHouse


class ServiceTest(unittest.TestCase):
    def test_partial_batch(self):
        db = Mock()
        start = datetime(2026, 1, 31, 23, 55, tzinfo=UTC)
        db.existing.return_value = {(int(start.timestamp()), 1, 10001)}
        pairs = list(catalog(3, 42))
        self.assertEqual(fill(db, pairs, start, start + SLOT * 2, 2, 42, 0), 5)
        batches = [call.args[1] for call in db.insert.call_args_list]
        self.assertEqual([len(batch) for batch in batches], [2, 2, 1])
        self.assertEqual(len({r["record_id"] for batch in batches for r in batch}), 5)

    @patch.dict("os.environ", {"CH_PASSWORD": "test"})
    @patch("generator.storage.urlopen")
    def test_retry(self, open_url):
        stop = Mock(spec=Event)
        stop.is_set.return_value = False
        open_url.side_effect = [OSError(), OSError()]
        with self.assertRaises(OSError):
            ClickHouse(stop, 1).execute("SELECT 1")
        self.assertEqual(open_url.call_count, 2)
        stop.wait.assert_called_once()

    @patch.dict("os.environ", {"GENERATOR_USERS": "0"})
    def test_invalid_config(self):
        with self.assertRaises(ValueError):
            setting("USERS", 24, 1, 1000)
