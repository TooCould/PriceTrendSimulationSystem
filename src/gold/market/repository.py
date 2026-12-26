import json


def latest(db, asset, day, source):
    row = db.execute(
        """SELECT payload FROM market_observations
           WHERE asset_id=? AND date=? AND source=? ORDER BY id DESC LIMIT 1""",
        (asset, day, source)
    ).fetchone()
    return json.loads(row[0]) if row else None


def stage(db, asset, day, source, payload):
    if latest(db, asset, day, source) != payload:
        db.execute(
            "INSERT INTO market_observations(asset_id,date,source,payload) VALUES (?,?,?,?)",
            (asset, day, source, json.dumps(payload, allow_nan=False))
        )


def anomaly(db, asset, day, source, kind, reason, raw, reference=None):
    def encode(value):
        return json.dumps(value, ensure_ascii=False, default=str, sort_keys=True, allow_nan=False)

    data = encode(raw)
    other = encode(reference) if reference is not None else None
    if db.execute(
        """SELECT 1 FROM market_anomalies WHERE asset_id=? AND date IS ? AND source=?
           AND type=? AND reason=? AND raw_data=? AND reference_data IS ? AND status='OPEN'""",
        (asset, day, source, kind, reason, data, other)
    ).fetchone():
        return
    db.execute(
        """INSERT INTO market_anomalies
           (asset_id,date,source,type,severity,reason,raw_data,reference_data)
           VALUES (?,?,?,?,?,?,?,?)""",
        (asset, day, source, kind, "WARNING" if kind == "WARNING" else "ERROR",
         reason, data, other)
    )


def publish(db, asset, day, source, payload, status):
    old = db.execute("SELECT * FROM market_data WHERE asset_id=? AND date=?",
                     (asset, day)).fetchone()
    values = {k: payload[k] for k in ("open", "high", "low", "close", "volume", "basis")}
    if old:
        if old["source"] != source:
            anomaly(db, asset, day, source, "SOURCE", "禁止覆盖其他来源", payload, dict(old))
            return "CONFLICT"
        changed = any(old[k] != v for k, v in values.items())
        if not changed and old["validation_status"] == status:
            return "UNCHANGED"
        if changed:
            anomaly(db, asset, day, source, "WARNING", "主源历史修正", payload, dict(old))
    db.execute(
        """INSERT INTO market_data
           (asset_id,date,source,open,high,low,close,volume,basis,validation_status)
           VALUES (:asset,:day,:source,:open,:high,:low,:close,:volume,:basis,:status)
           ON CONFLICT(asset_id,date) DO UPDATE SET
           open=excluded.open, high=excluded.high, low=excluded.low, close=excluded.close,
           volume=excluded.volume, basis=excluded.basis, validation_status=excluded.validation_status,
           updated_at=excluded.updated_at""",
        dict(values, asset=asset, day=day, source=source, status=status)
    )
    return "UPDATED" if old else "INSERTED"
