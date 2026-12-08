-- AURELIUS CAPITAL — migration 002 (Fase 4, §13)
-- Persistenza comitato: proposte e voti direzionali.
-- SQLite/PostgreSQL-compatibile; JSON come TEXT in SQLite.

CREATE TABLE IF NOT EXISTS committee_proposal (
    id VARCHAR(36) PRIMARY KEY,
    created_at TIMESTAMP WITH TIME ZONE NOT NULL,
    updated_at TIMESTAMP WITH TIME ZONE NOT NULL,
    proposal_id VARCHAR(36) NOT NULL UNIQUE,
    title VARCHAR(1024),
    symbol VARCHAR(64),
    direction VARCHAR(16),
    payload_json JSON,
    state VARCHAR(32) NOT NULL DEFAULT 'PROPOSED',
    votes_json JSON,
    vetoes_json JSON,
    risk_authorized INTEGER NOT NULL DEFAULT 0,
    risk_reason TEXT
);

CREATE TABLE IF NOT EXISTS committee_vote_record (
    id VARCHAR(36) PRIMARY KEY,
    created_at TIMESTAMP WITH TIME ZONE NOT NULL,
    updated_at TIMESTAMP WITH TIME ZONE NOT NULL,
    proposal_id VARCHAR(36) NOT NULL,
    member VARCHAR(255),
    role VARCHAR(255),
    vote VARCHAR(32),
    rationale TEXT,
    evidence_json JSON
);

CREATE INDEX IF NOT EXISTS idx_committee_vote_proposal
    ON committee_vote_record (proposal_id);
