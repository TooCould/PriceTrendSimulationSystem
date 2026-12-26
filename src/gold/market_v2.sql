ALTER TABLE market_data ADD COLUMN basis TEXT NOT NULL DEFAULT '';
ALTER TABLE market_data ADD COLUMN validation_status TEXT NOT NULL DEFAULT 'UNVERIFIED'
    CHECK (validation_status IN ('UNVERIFIED','PASSED'));

-- 同一来源的修订按 id 追加，保留旧值。
CREATE TABLE market_observations (
    id INTEGER PRIMARY KEY,
    asset_id TEXT NOT NULL REFERENCES assets(id),
    date TEXT NOT NULL,
    source TEXT NOT NULL,
    payload TEXT NOT NULL,
    created_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ','now'))
);
CREATE INDEX observations_lookup ON market_observations(asset_id,date,source,id);

CREATE TABLE market_anomalies (
    id INTEGER PRIMARY KEY,
    asset_id TEXT NOT NULL REFERENCES assets(id),
    date TEXT,
    source TEXT NOT NULL,
    type TEXT NOT NULL,
    severity TEXT NOT NULL,
    raw_data TEXT NOT NULL,
    reference_data TEXT,
    reason TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'OPEN',
    created_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ','now'))
);
CREATE INDEX anomalies_lookup ON market_anomalies(asset_id,date,status);
PRAGMA user_version = 2;
