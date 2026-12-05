CREATE SCHEMA IF NOT EXISTS warehouse;
CREATE SCHEMA IF NOT EXISTS history;
CREATE SCHEMA IF NOT EXISTS audit;

CREATE TABLE IF NOT EXISTS audit.schema_revision (
    singleton boolean PRIMARY KEY DEFAULT true CHECK (singleton),
    version integer NOT NULL
);
INSERT INTO audit.schema_revision(version) VALUES (1) ON CONFLICT DO NOTHING;

CREATE TABLE IF NOT EXISTS audit.source_binding (
    singleton boolean PRIMARY KEY DEFAULT true CHECK (singleton),
    landing_root text NOT NULL,
    staging_root text NOT NULL
);
CREATE TABLE IF NOT EXISTS audit.checkpoints (
    checkpoint uuid PRIMARY KEY,
    ingestion_run uuid NOT NULL,
    dataset text NOT NULL,
    bundle_path text NOT NULL UNIQUE,
    published_at timestamptz NOT NULL,
    loaded_at timestamptz NOT NULL DEFAULT clock_timestamp()
);
CREATE TABLE IF NOT EXISTS audit.source_files (
    checkpoint uuid REFERENCES audit.checkpoints,
    file_id text,
    path text NOT NULL,
    checksum text NOT NULL CHECK (checksum ~ '^[a-f0-9]{64}$'),
    received_at timestamptz NOT NULL,
    schema_version int NOT NULL,
    supersedes_id text,
    accepted bigint NOT NULL CHECK (accepted >= 0),
    deferred bigint NOT NULL CHECK (deferred >= 0),
    source_system text NOT NULL,
    reporting_period date NOT NULL,
    PRIMARY KEY (checkpoint, file_id)
);
CREATE TABLE IF NOT EXISTS audit.attempts (
    attempt_id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    checkpoint uuid,
    ingestion_run uuid,
    dataset text NOT NULL,
    bundle_path text,
    operation text NOT NULL CHECK (operation IN ('load','resolve')),
    status text NOT NULL CHECK (status IN ('running','loaded','replayed','resolved','failed')),
    started_at timestamptz NOT NULL DEFAULT clock_timestamp(),
    finished_at timestamptz,
    input_rows bigint NOT NULL DEFAULT 0 CHECK (input_rows >= 0),
    inserted bigint NOT NULL DEFAULT 0 CHECK (inserted >= 0),
    existing bigint NOT NULL DEFAULT 0 CHECK (existing >= 0),
    deferred bigint NOT NULL DEFAULT 0 CHECK (deferred >= 0),
    rejected bigint NOT NULL DEFAULT 0 CHECK (rejected >= 0),
    error text,
    CHECK (input_rows = inserted + existing + deferred + rejected)
);
CREATE TABLE IF NOT EXISTS audit.dependencies (
    dependency_id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    dataset text NOT NULL,
    checkpoint uuid NOT NULL,
    file_id text NOT NULL,
    record_id text NOT NULL,
    received_at timestamptz NOT NULL,
    original_rules jsonb NOT NULL,
    current_rules jsonb NOT NULL,
    payload jsonb,
    state text NOT NULL DEFAULT 'unresolved' CHECK (state IN ('unresolved','resolved','conflict')),
    resolved_at timestamptz,
    FOREIGN KEY (checkpoint, file_id) REFERENCES audit.source_files,
    UNIQUE (checkpoint, file_id, record_id),
    CHECK ((state = 'resolved') = (payload IS NULL))
);
CREATE INDEX IF NOT EXISTS unresolved_by_dataset
    ON audit.dependencies(dataset, dependency_id) WHERE state = 'unresolved';
CREATE TABLE IF NOT EXISTS audit.conflicts (
    conflict_id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    attempt_id bigint NOT NULL REFERENCES audit.attempts,
    checkpoint uuid NOT NULL,
    file_id text NOT NULL,
    dataset text NOT NULL,
    record_id text NOT NULL,
    payload jsonb NOT NULL,
    FOREIGN KEY (checkpoint, file_id) REFERENCES audit.source_files
);
CREATE INDEX IF NOT EXISTS attempts_by_checkpoint ON audit.attempts(checkpoint);
CREATE OR REPLACE VIEW audit.dependency_backlog AS
SELECT dataset, state, count(*) AS records, min(received_at) AS earliest_receipt
FROM audit.dependencies GROUP BY dataset, state;
