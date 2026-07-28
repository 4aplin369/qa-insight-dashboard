import sqlite3
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from app import storage
from app.config import settings


class DebtStorageTests(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.db_path = str(Path(self.temp_dir.name) / "qa.db")
        self.settings_patch = patch.object(settings, "db_path", self.db_path, create=True)
        self.settings_patch.start()

    def tearDown(self):
        self.settings_patch.stop()
        self.temp_dir.cleanup()

    def test_debt_effort_is_saved_and_updated(self):
        storage.init_db()

        created = storage.add_debt("Проверить ретраи", "high", "L")
        updated = storage.update_debt(created["id"], effort="S")

        self.assertEqual(created["effort"], "L")
        self.assertEqual(updated["effort"], "S")

    def test_legacy_debt_database_gets_default_effort(self):
        with sqlite3.connect(self.db_path) as con:
            con.execute(
                """
                CREATE TABLE debt (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    title TEXT NOT NULL,
                    prio TEXT NOT NULL DEFAULT 'med',
                    done INTEGER NOT NULL DEFAULT 0,
                    created TEXT NOT NULL DEFAULT (datetime('now'))
                )
                """
            )
            con.execute("INSERT INTO debt (title) VALUES ('Старая задача')")

        storage.init_db()

        self.assertEqual(storage.list_debt()[0]["effort"], "M")


if __name__ == "__main__":
    unittest.main()
