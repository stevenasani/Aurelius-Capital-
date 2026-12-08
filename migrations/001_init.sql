-- AURELIUS CAPITAL — migration 001: initial schema
-- Compatible with SQLite and PostgreSQL. Timestamps are UTC.
-- Absent values are NULL (N/D); monetary values use NUMERIC(20,8).

CREATE TABLE IF NOT EXISTS source (
    id VARCHAR(36) PRIMARY KEY,
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    source_id VARCHAR(255),
    provenance VARCHAR(1024) NOT NULL DEFAULT '',
    data_nature VARCHAR(32) NOT NULL DEFAULT 'observed',
    verification_status VARCHAR(32) NOT NULL DEFAULT 'unconfirmed',
    freshness VARCHAR(32) NOT NULL DEFAULT 'delayed',
    event_time TIMESTAMPTZ,
    publication_time TIMESTAMPTZ,
    received_time TIMESTAMPTZ,
    name VARCHAR(255) NOT NULL UNIQUE,
    kind VARCHAR(128),
    url VARCHAR(1024),
    status VARCHAR(32) NOT NULL DEFAULT 'unavailable',
    cost VARCHAR(64),
    last_valid_at TIMESTAMPTZ,
    latency_ms INTEGER
);

CREATE TABLE IF NOT EXISTS instrument (
    id VARCHAR(36) PRIMARY KEY,
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    source_id VARCHAR(255),
    provenance VARCHAR(1024) NOT NULL DEFAULT '',
    data_nature VARCHAR(32) NOT NULL DEFAULT 'observed',
    verification_status VARCHAR(32) NOT NULL DEFAULT 'unconfirmed',
    freshness VARCHAR(32) NOT NULL DEFAULT 'delayed',
    event_time TIMESTAMPTZ,
    publication_time TIMESTAMPTZ,
    received_time TIMESTAMPTZ,
    symbol VARCHAR(64) NOT NULL UNIQUE,
    name VARCHAR(255),
    asset_class VARCHAR(64),
    exchange VARCHAR(128),
    currency VARCHAR(16),
    tick_size NUMERIC(20,8)
);

CREATE TABLE IF NOT EXISTS market_quote (
    id VARCHAR(36) PRIMARY KEY,
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    source_id VARCHAR(255),
    provenance VARCHAR(1024) NOT NULL DEFAULT '',
    data_nature VARCHAR(32) NOT NULL DEFAULT 'observed',
    verification_status VARCHAR(32) NOT NULL DEFAULT 'unconfirmed',
    freshness VARCHAR(32) NOT NULL DEFAULT 'delayed',
    event_time TIMESTAMPTZ,
    publication_time TIMESTAMPTZ,
    received_time TIMESTAMPTZ,
    instrument_id VARCHAR(36) REFERENCES instrument(id),
    symbol VARCHAR(64),
    price NUMERIC(20,8),
    bid NUMERIC(20,8),
    ask NUMERIC(20,8),
    volume NUMERIC(20,8)
);

CREATE TABLE IF NOT EXISTS signal (
    id VARCHAR(36) PRIMARY KEY,
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    source_id VARCHAR(255),
    provenance VARCHAR(1024) NOT NULL DEFAULT '',
    data_nature VARCHAR(32) NOT NULL DEFAULT 'observed',
    verification_status VARCHAR(32) NOT NULL DEFAULT 'unconfirmed',
    freshness VARCHAR(32) NOT NULL DEFAULT 'delayed',
    event_time TIMESTAMPTZ,
    publication_time TIMESTAMPTZ,
    received_time TIMESTAMPTZ,
    instrument_id VARCHAR(36) REFERENCES instrument(id),
    strategy_version_id VARCHAR(36),
    symbol VARCHAR(64),
    direction VARCHAR(16),
    entry_low NUMERIC(20,8),
    entry_high NUMERIC(20,8),
    stop_loss NUMERIC(20,8),
    take_profit NUMERIC(20,8),
    status VARCHAR(32) NOT NULL DEFAULT 'pending',
    probability NUMERIC(20,8)
);

CREATE TABLE IF NOT EXISTS signal_event (
    id VARCHAR(36) PRIMARY KEY,
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    source_id VARCHAR(255),
    provenance VARCHAR(1024) NOT NULL DEFAULT '',
    data_nature VARCHAR(32) NOT NULL DEFAULT 'observed',
    verification_status VARCHAR(32) NOT NULL DEFAULT 'unconfirmed',
    freshness VARCHAR(32) NOT NULL DEFAULT 'delayed',
    event_time TIMESTAMPTZ,
    publication_time TIMESTAMPTZ,
    received_time TIMESTAMPTZ,
    signal_id VARCHAR(36) REFERENCES signal(id),
    event_type VARCHAR(64),
    note TEXT
);

CREATE TABLE IF NOT EXISTS agent (
    id VARCHAR(36) PRIMARY KEY,
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    source_id VARCHAR(255),
    provenance VARCHAR(1024) NOT NULL DEFAULT '',
    data_nature VARCHAR(32) NOT NULL DEFAULT 'observed',
    verification_status VARCHAR(32) NOT NULL DEFAULT 'unconfirmed',
    freshness VARCHAR(32) NOT NULL DEFAULT 'delayed',
    event_time TIMESTAMPTZ,
    publication_time TIMESTAMPTZ,
    received_time TIMESTAMPTZ,
    name VARCHAR(255) NOT NULL UNIQUE,
    role VARCHAR(255),
    status VARCHAR(32) NOT NULL DEFAULT 'idle',
    version VARCHAR(64)
);

CREATE TABLE IF NOT EXISTS agent_task (
    id VARCHAR(36) PRIMARY KEY,
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    source_id VARCHAR(255),
    provenance VARCHAR(1024) NOT NULL DEFAULT '',
    data_nature VARCHAR(32) NOT NULL DEFAULT 'observed',
    verification_status VARCHAR(32) NOT NULL DEFAULT 'unconfirmed',
    freshness VARCHAR(32) NOT NULL DEFAULT 'delayed',
    event_time TIMESTAMPTZ,
    publication_time TIMESTAMPTZ,
    received_time TIMESTAMPTZ,
    task_id VARCHAR(64) NOT NULL UNIQUE,
    priority INTEGER NOT NULL DEFAULT 0,
    assignee VARCHAR(255),
    status VARCHAR(32) NOT NULL DEFAULT 'pending',
    deadline TIMESTAMPTZ,
    input_json TEXT,
    output_json TEXT,
    sources_json TEXT,
    version VARCHAR(64)
);

CREATE TABLE IF NOT EXISTS position (
    id VARCHAR(36) PRIMARY KEY,
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    source_id VARCHAR(255),
    provenance VARCHAR(1024) NOT NULL DEFAULT '',
    data_nature VARCHAR(32) NOT NULL DEFAULT 'observed',
    verification_status VARCHAR(32) NOT NULL DEFAULT 'unconfirmed',
    freshness VARCHAR(32) NOT NULL DEFAULT 'delayed',
    event_time TIMESTAMPTZ,
    publication_time TIMESTAMPTZ,
    received_time TIMESTAMPTZ,
    instrument_id VARCHAR(36) REFERENCES instrument(id),
    symbol VARCHAR(64),
    quantity NUMERIC(20,8),
    avg_price NUMERIC(20,8),
    side VARCHAR(16),
    status VARCHAR(32) NOT NULL DEFAULT 'open'
);

CREATE TABLE IF NOT EXISTS portfolio_snapshot (
    id VARCHAR(36) PRIMARY KEY,
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    source_id VARCHAR(255),
    provenance VARCHAR(1024) NOT NULL DEFAULT '',
    data_nature VARCHAR(32) NOT NULL DEFAULT 'observed',
    verification_status VARCHAR(32) NOT NULL DEFAULT 'unconfirmed',
    freshness VARCHAR(32) NOT NULL DEFAULT 'delayed',
    event_time TIMESTAMPTZ,
    publication_time TIMESTAMPTZ,
    received_time TIMESTAMPTZ,
    total_value NUMERIC(20,8),
    cash NUMERIC(20,8),
    pnl NUMERIC(20,8),
    positions_json TEXT
);

CREATE TABLE IF NOT EXISTS risk_decision (
    id VARCHAR(36) PRIMARY KEY,
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    source_id VARCHAR(255),
    provenance VARCHAR(1024) NOT NULL DEFAULT '',
    data_nature VARCHAR(32) NOT NULL DEFAULT 'observed',
    verification_status VARCHAR(32) NOT NULL DEFAULT 'unconfirmed',
    freshness VARCHAR(32) NOT NULL DEFAULT 'delayed',
    event_time TIMESTAMPTZ,
    publication_time TIMESTAMPTZ,
    received_time TIMESTAMPTZ,
    decision VARCHAR(64),
    reason TEXT,
    limit_name VARCHAR(255),
    value NUMERIC(20,8),
    decided_by VARCHAR(255)
);

CREATE TABLE IF NOT EXISTS report (
    id VARCHAR(36) PRIMARY KEY,
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    source_id VARCHAR(255),
    provenance VARCHAR(1024) NOT NULL DEFAULT '',
    data_nature VARCHAR(32) NOT NULL DEFAULT 'observed',
    verification_status VARCHAR(32) NOT NULL DEFAULT 'unconfirmed',
    freshness VARCHAR(32) NOT NULL DEFAULT 'delayed',
    event_time TIMESTAMPTZ,
    publication_time TIMESTAMPTZ,
    received_time TIMESTAMPTZ,
    title VARCHAR(1024),
    kind VARCHAR(64),
    content TEXT,
    period VARCHAR(64)
);

CREATE TABLE IF NOT EXISTS alert (
    id VARCHAR(36) PRIMARY KEY,
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    source_id VARCHAR(255),
    provenance VARCHAR(1024) NOT NULL DEFAULT '',
    data_nature VARCHAR(32) NOT NULL DEFAULT 'observed',
    verification_status VARCHAR(32) NOT NULL DEFAULT 'unconfirmed',
    freshness VARCHAR(32) NOT NULL DEFAULT 'delayed',
    event_time TIMESTAMPTZ,
    publication_time TIMESTAMPTZ,
    received_time TIMESTAMPTZ,
    severity VARCHAR(32),
    message TEXT,
    status VARCHAR(32) NOT NULL DEFAULT 'open',
    related_id VARCHAR(36)
);
