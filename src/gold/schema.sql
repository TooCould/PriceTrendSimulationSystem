CREATE TABLE assets (
    id TEXT PRIMARY KEY NOT NULL,
    symbol TEXT NOT NULL UNIQUE COLLATE NOCASE,
    name TEXT NOT NULL,
    category TEXT NOT NULL,
    unit TEXT NOT NULL
);

CREATE TABLE events (
    id TEXT PRIMARY KEY NOT NULL,
    name TEXT NOT NULL,
    category TEXT,
    description TEXT,
    status TEXT NOT NULL,
    start_time TEXT,
    end_time TEXT,
    probability REAL CHECK (probability BETWEEN 0 AND 1),
    confidence REAL CHECK (confidence BETWEEN 0 AND 1),
    source TEXT,
    updated_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ', 'now')),
    reason TEXT,
    previous REAL,
    expected REAL,
    actual REAL
);

CREATE TABLE event_impacts (
    event_id TEXT NOT NULL REFERENCES events(id),
    asset_id TEXT NOT NULL REFERENCES assets(id),
    impact REAL NOT NULL CHECK (impact BETWEEN -1 AND 1),
    confidence REAL CHECK (confidence BETWEEN 0 AND 1),
    reason TEXT,
    updated_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ', 'now')),
    PRIMARY KEY (event_id, asset_id)
);

CREATE TABLE market_data (
    asset_id TEXT NOT NULL REFERENCES assets(id),
    date TEXT NOT NULL CHECK (
        date GLOB '????-??-??' AND date(date, '+0 days') IS date
    ),
    open REAL NOT NULL CHECK (typeof(open) = 'real'),
    high REAL NOT NULL CHECK (typeof(high) = 'real'),
    low REAL NOT NULL CHECK (typeof(low) = 'real'),
    close REAL NOT NULL CHECK (typeof(close) = 'real'),
    volume REAL CHECK (volume IS NULL OR (typeof(volume) = 'real' AND volume >= 0)),
    source TEXT NOT NULL,
    updated_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ', 'now')),
    PRIMARY KEY (asset_id, date),
    CHECK (low <= open AND open <= high AND low <= close AND close <= high)
);

INSERT INTO assets (id, symbol, name, category, unit)
VALUES ('AST-001', 'XAUUSD', '黄金', '贵金属', '美元/金衡盎司');

PRAGMA user_version = 1;
