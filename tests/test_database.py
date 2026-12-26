import sqlite3
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from gold.database import connect, initialize


class DatabaseTests(unittest.TestCase):
    def setUp(self):
        folder = self.enterContext(TemporaryDirectory())
        self.path = Path(folder) / "data" / "gold.db"
        initialize(self.path)

    def test_initialize_twice_preserves_data(self):
        with connect(self.path) as db:
            db.execute("INSERT INTO events(id,name,status) VALUES ('E','议息','预测')")
            db.execute("UPDATE assets SET name='测试' WHERE symbol='XAUUSD'")
        initialize(self.path)
        with connect(self.path) as db:
            self.assertEqual(db.execute("PRAGMA user_version").fetchone()[0], 2)
            tables = db.execute("SELECT name FROM sqlite_master WHERE type='table'")
            self.assertEqual({r[0] for r in tables}, {
                "assets", "events", "event_impacts", "market_data",
                "market_observations", "market_anomalies"
            })
            self.assertEqual([r[0] for r in db.execute("SELECT name FROM assets")], ["测试"])
            self.assertEqual(db.execute("SELECT name FROM events").fetchone()[0], "议息")

    def test_rollback_on_duplicate_symbol(self):
        with self.assertRaises(sqlite3.IntegrityError):
            with connect(self.path) as db:
                db.execute("INSERT INTO events(id,name,status) VALUES ('E','议息','预测')")
                db.execute("INSERT INTO assets VALUES ('B','xauusd','测试','测试','测试')")
        with connect(self.path) as db:
            self.assertIsNone(db.execute("SELECT id FROM events").fetchone())

    def test_impacts(self):
        with connect(self.path) as db:
            db.execute("INSERT INTO assets VALUES ('B','TEST','测试','测试','测试')")
            db.execute("INSERT INTO events(id,name,status) VALUES ('E','议息','预测')")
            db.execute("INSERT INTO events(id,name,status) VALUES ('F','就业','预测')")
            insert = "INSERT INTO event_impacts(event_id,asset_id,impact,confidence) VALUES (?,?,?,?)"
            db.executemany(insert, [
                ("E", "AST-001", -1, 1), ("E", "B", 0, None), ("F", "AST-001", 1, 0)
            ])
            db.execute("UPDATE event_impacts SET impact=0.5 WHERE asset_id='AST-001'")
            rows = db.execute("SELECT event_id,impact FROM event_impacts WHERE asset_id='B'")
            self.assertEqual([tuple(r) for r in rows], [("E", 0)])
            for values in [
                ("E", "B", 1, 1), ("X", "B", 0, 1), ("E", "X", 0, 1),
                ("F", "B", -1.1, 0), ("F", "B", 0, 1.1)
            ]:
                with self.subTest(values=values), self.assertRaises(sqlite3.IntegrityError):
                    db.execute(insert, values)

    def test_event_ranges(self):
        with connect(self.path) as db:
            for values in [(-0.1, 1), (1, 1.1)]:
                with self.subTest(values=values), self.assertRaises(sqlite3.IntegrityError):
                    db.execute(
                        "INSERT INTO events(id,name,status,probability,confidence) "
                        "VALUES ('E','议息','预测',?,?)", values
                    )

    def test_daily_prices(self):
        insert = ("INSERT INTO market_data(asset_id,date,open,high,low,close,volume,source) "
                  "VALUES (?,?,100,110,90,?,?,'test')")
        with connect(self.path) as db:
            db.execute(insert, ("AST-001", "2024-02-29", 105, None))
            for values in [
                ("AST-001", "2024-02-29", 101, 0), ("X", "2024-03-01", 100, 0),
                ("AST-001", "2024-02-30", 100, 0), ("AST-001", "2024-03-01", 111, 0),
                ("AST-001", "2024-03-01", 100, -1)
            ]:
                with self.subTest(values=values), self.assertRaises(sqlite3.IntegrityError):
                    db.execute(insert, values)
        with connect(self.path) as db:
            self.assertEqual(db.execute("SELECT close FROM market_data").fetchone()[0], 105)
