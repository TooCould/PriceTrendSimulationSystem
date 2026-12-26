from collections import Counter
from contextlib import contextmanager
from datetime import date, timedelta
from math import isfinite

from ..database import DEFAULT_DB, connect
from . import repository as repo
from .models import DailySource
from .validation import normalize, verify


class MarketService:
    def __init__(self, path=DEFAULT_DB, primary="EODHD", reference="AKShare",
                 *, movement_limit=None):
        if not primary or not reference or primary == reference:
            raise ValueError("请指定不同的主源和辅助源")
        self.path = path
        self.primary = primary
        self.reference = reference
        if movement_limit is not None and (not isfinite(movement_limit) or movement_limit <= 0):
            raise ValueError("波动提示阈值必须是有限正数")
        self.movement_limit = movement_limit

    @contextmanager
    def _session(self, symbol, write=False):
        with connect(self.path) as db:
            if db.execute("PRAGMA user_version").fetchone()[0] != 2:
                raise ValueError("请先执行 gold init 升级数据库")
            if write:
                db.execute("BEGIN IMMEDIATE")
            asset = db.execute("SELECT id FROM assets WHERE symbol=?", (symbol,)).fetchone()
            if asset is None:
                raise ValueError(f"未注册品种 {symbol}")
            yield db, asset[0]

    def import_history(self, symbol, records):
        symbol = symbol.upper()
        counts = Counter()
        candidates = {}
        blocked = set()
        with self._session(symbol, write=True) as (db, asset):
            for bar in records:
                day = str(bar.date)
                source = str(bar.source)
                key = (day, source)
                try:
                    if source not in (self.primary, self.reference):
                        raise ValueError("未配置的来源")
                    payload = normalize(bar, symbol)
                    if key in candidates and candidates[key] != payload:
                        raise ValueError("同一来源同日记录冲突")
                except (TypeError, ValueError, OverflowError) as exc:
                    blocked.add(key)
                    counts["INVALID"] += 1
                    repo.anomaly(db, asset, day, source, "INVALID", str(exc),
                                 repr(bar), candidates.get(key))
                    continue
                candidates[key] = payload

            # 批内先完成所有来源的标准化存储，再从数据库回读交叉验证。
            days = set()
            for (day, source), payload in candidates.items():
                if (day, source) not in blocked:
                    repo.stage(db, asset, day, source, payload)
                    days.add(day)

            for day in sorted(days):
                if (day, self.primary) in blocked:
                    continue
                main = repo.latest(db, asset, day, self.primary)
                if main is None:
                    counts["REFERENCE_ONLY"] += 1
                    continue
                ref = repo.latest(db, asset, day, self.reference)
                status, fields = verify(main, ref)
                if status == "CONFLICT":
                    repo.anomaly(db, asset, day, self.primary, status,
                                 "异或差异 " + ",".join(fields), main, ref)
                    counts[status] += 1
                    continue
                if status == "PASSED":
                    db.execute("""UPDATE market_anomalies SET status='RESOLVED'
                                  WHERE asset_id=? AND date=? AND source=?
                                  AND type='CONFLICT' AND status='OPEN'""",
                               (asset, day, self.primary))
                result = repo.publish(db, asset, day, self.primary, main, status)
                if self.movement_limit is not None and result in ("INSERTED", "UPDATED"):
                    previous = db.execute(
                        """SELECT date,close FROM market_data WHERE asset_id=? AND date<?
                           ORDER BY date DESC LIMIT 1""", (asset, day)
                    ).fetchone()
                    if previous and previous["close"] > 0:
                        change = abs(main["close"] / previous["close"] - 1)
                        if change >= self.movement_limit:
                            repo.anomaly(db, asset, day, self.primary, "WARNING",
                                         "收盘价波动达到提示阈值", main, dict(previous))
                counts[result] += 1
                if result != "CONFLICT":
                    counts[status] += 1
        return dict(counts)

    def update_market(self, symbol, primary: DailySource, reference: DailySource | None = None,
                      *, start_date=None, end_date=None):
        symbol = symbol.upper()
        if primary.name != self.primary or (reference is not None and reference.name != self.reference):
            raise ValueError("数据源配置不匹配")
        end = end_date or date.today()
        if start_date is None:
            last = self.get_latest(symbol)
            start_date = date.fromisoformat(last["date"]) - timedelta(days=7) if last else date(2000, 1, 1)
        if start_date > end:
            raise ValueError("起始日期晚于结束日期")
        records = []
        for provider in (primary, reference):
            if provider is None:
                continue
            for bar in provider.fetch_daily(symbol, start_date, end):
                if bar.source != provider.name or not start_date <= bar.date <= end:
                    raise ValueError("数据源返回的来源或日期超出请求范围")
                records.append(bar)
        return self.import_history(symbol, records)

    def get_history(self, symbol, start_date=None, end_date=None, limit=None):
        start, end = str(start_date or date.min), str(end_date or date.max)
        if date.fromisoformat(start) > date.fromisoformat(end) or (limit is not None and limit < 1):
            raise ValueError("日期范围或条数无效")
        with self._session(symbol) as (db, asset):
            rows = db.execute("""SELECT * FROM market_data WHERE asset_id=? AND date BETWEEN ? AND ?
                                 ORDER BY date DESC LIMIT ?""", (asset, start, end, limit or -1))
            return [dict(r) for r in rows][::-1]

    def get_latest(self, symbol):
        rows = self.get_history(symbol, limit=1)
        return rows[0] if rows else None

    def get_status(self, symbol):
        with self._session(symbol) as (db, asset):
            row = db.execute("""SELECT count(*) AS count,min(date) AS first,max(date) AS last,
                                max(updated_at) AS updated_at,group_concat(DISTINCT source) AS sources,
                                (SELECT close FROM market_data WHERE asset_id=? ORDER BY date DESC LIMIT 1)
                                AS latest_close FROM market_data WHERE asset_id=?""", (asset, asset))
            return dict(row.fetchone(), symbol=symbol.upper())

    def get_anomalies(self, symbol):
        with self._session(symbol) as (db, asset):
            rows = db.execute("SELECT * FROM market_anomalies WHERE asset_id=? ORDER BY id DESC", (asset,))
            return [dict(r) for r in rows]
