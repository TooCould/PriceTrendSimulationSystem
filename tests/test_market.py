import unittest
from contextlib import chdir, redirect_stdout
from dataclasses import replace
from datetime import date
from importlib.resources import files
from io import StringIO
from pathlib import Path
from tempfile import TemporaryDirectory

from gold.cli import main
from gold.database import connect, initialize
from gold.market import DailyBar, MarketService

SYMBOL = "XAUUSD"
BAR = DailyBar(SYMBOL, date(2024, 1, 2), "EODHD", 100, 110, 90, 105, True, "demo")
REF = replace(BAR, source="AKShare")


class FakeSource:
    def __init__(self, bar):
        self.name = bar.source
        self.bar = bar

    def fetch_daily(self, symbol, start_date, end_date):
        self.request = symbol, start_date, end_date
        return [self.bar]


class MarketTests(unittest.TestCase):
    def setUp(self):
        folder = self.enterContext(TemporaryDirectory())
        self.enterContext(chdir(folder))
        initialize()
        self.market = MarketService()

    def ingest(self, *bars):
        return self.market.import_history(SYMBOL, bars)

    def test_upgrade(self):
        path = Path("old.db")
        with connect(path, create=True) as db:
            db.executescript(files("gold").joinpath("schema.sql").read_text(encoding="utf8"))
            db.execute("""INSERT INTO market_data(asset_id,date,open,high,low,close,source)
                          VALUES ('AST-001','2024-01-02',100,110,90,105,'legacy')""")
        initialize(path)
        initialize(path)
        service = MarketService(path)
        self.assertEqual(service.get_latest(SYMBOL)["validation_status"], "UNVERIFIED")
        self.assertEqual(service.import_history(SYMBOL, [BAR]), {"CONFLICT": 1})
        self.assertEqual(service.get_latest(SYMBOL)["source"], "legacy")

    def test_staged_sources_then_xor(self):
        self.assertEqual(self.ingest(REF), {"REFERENCE_ONLY": 1})
        self.assertIsNone(self.market.get_latest(SYMBOL))
        result = self.ingest(replace(BAR, volume=10))
        self.assertEqual(result, {"INSERTED": 1, "PASSED": 1})
        self.assertEqual(self.ingest(REF)["UNCHANGED"], 1)
        with connect() as db:
            self.assertEqual(db.execute("SELECT count(*) FROM market_observations").fetchone()[0], 2)

    def test_conflict_preserves_both_and_blocks_publication(self):
        # 两个相同差异不能互相抵消。
        self.assertEqual(self.ingest(BAR, replace(REF, open=101, close=106)), {"CONFLICT": 1})
        self.assertIsNone(self.market.get_latest(SYMBOL))
        anomaly = self.market.get_anomalies(SYMBOL)[0]
        self.assertIn("open,close", anomaly["reason"])
        with connect() as db:
            self.assertEqual(db.execute("SELECT count(*) FROM market_observations").fetchone()[0], 2)
        self.assertEqual(self.ingest(REF)["PASSED"], 1)
        self.assertEqual(self.market.get_anomalies(SYMBOL)[0]["status"], "RESOLVED")

    def test_revision(self):
        self.ingest(BAR)
        self.assertEqual(self.market.get_latest(SYMBOL)["validation_status"], "UNVERIFIED")
        self.ingest(REF)
        before = self.market.get_latest(SYMBOL)
        self.assertEqual(before["validation_status"], "PASSED")
        self.ingest(replace(BAR, close=106))
        self.assertEqual(self.market.get_latest(SYMBOL), before)
        self.ingest(replace(REF, close=106))
        self.assertEqual(self.market.get_latest(SYMBOL)["close"], 106)
        self.assertEqual(self.market.get_anomalies(SYMBOL)[0]["type"], "WARNING")

    def test_noncomparable(self):
        result = self.ingest(BAR, replace(REF, basis="other", close=104))
        self.assertEqual(result["UNVERIFIED"], 1)

    def test_invalid_and_duplicate(self):
        for change in (dict(closed=False), dict(close=float("nan")), dict(volume=-1),
                       dict(high=99), dict(low=0), dict(open=float("inf")), dict(date=date.max)):
            with self.subTest(change=change):
                self.assertEqual(self.ingest(replace(BAR, **change)), {"INVALID": 1})
        self.assertEqual(self.ingest(BAR, replace(BAR, close=101)), {"INVALID": 1})
        self.assertIsNone(self.market.get_latest(SYMBOL))
        self.assertEqual(len(self.market.get_anomalies(SYMBOL)), 8)

    def test_incremental_and_query(self):
        primary = FakeSource(BAR)
        self.market.update_market(SYMBOL, primary, FakeSource(REF))
        self.market.update_market(SYMBOL, primary)
        self.assertEqual(primary.request[1], date(2023, 12, 26))
        self.ingest(replace(BAR, date=date(2024, 1, 1)))
        self.assertEqual(self.market.get_status(SYMBOL)["count"], 2)
        self.assertEqual(self.market.get_history(SYMBOL, limit=1)[0]["date"], "2024-01-02")
        self.assertEqual(len(self.market.get_history(SYMBOL, end_date=BAR.date)), 2)

    def test_movement_warning(self):
        service = MarketService(movement_limit=0.01)
        service.import_history(SYMBOL, [BAR, replace(BAR, date=date(2024, 1, 3), close=109)])
        self.assertEqual(service.get_latest(SYMBOL)["close"], 109)
        self.assertEqual(service.get_anomalies(SYMBOL)[0]["type"], "WARNING")

    def test_rollback(self):
        import sqlite3
        with connect() as db:
            db.execute("""CREATE TRIGGER fail_write BEFORE INSERT ON market_data
                          BEGIN SELECT RAISE(ABORT, 'test'); END""")
        with self.assertRaises(sqlite3.IntegrityError):
            self.ingest(BAR, REF)
        with connect() as db:
            self.assertEqual(db.execute("SELECT count(*) FROM market_observations").fetchone()[0], 0)

    def test_csv_cli(self):
        path = Path("example.csv")
        path.write_text("symbol,date,source,open,high,low,close,volume,closed,basis\n"
                        "XAUUSD,2024-01-02,EODHD,100,110,90,105,,true,demo\n", encoding="utf8")
        with redirect_stdout(StringIO()):
            for args in (["import", str(path)], ["list", "--json"], ["status"], ["anomalies"],
                         ["export", "out.csv"], ["import", "out.csv"]):
                self.assertEqual(main(["market", *args]), 0)
        self.assertEqual(self.market.get_status(SYMBOL)["count"], 1)
