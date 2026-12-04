CREATE SCHEMA IF NOT EXISTS ingestion;
SET search_path TO ingestion, public;
CREATE TABLE IF NOT EXISTS workspace (
    singleton boolean PRIMARY KEY DEFAULT true CHECK (singleton),
    input_root text NOT NULL,
    output_root text NOT NULL
);
ALTER TABLE workspace ADD COLUMN IF NOT EXISTS observation_cutoff timestamptz;
CREATE TABLE IF NOT EXISTS schema_versions (
    dataset text NOT NULL,
    version integer NOT NULL CHECK (version > 0),
    contract jsonb NOT NULL,
    PRIMARY KEY (dataset, version)
);
CREATE TABLE IF NOT EXISTS expected_deliveries (
    file_id text PRIMARY KEY,
    source_system text NOT NULL,
    dataset text NOT NULL,
    schema_version integer NOT NULL,
    period date NOT NULL,
    scheduled_at timestamptz NOT NULL,
    metadata jsonb NOT NULL,
    FOREIGN KEY (dataset, schema_version) REFERENCES schema_versions
);
CREATE TABLE IF NOT EXISTS observed_files (
    file_id text PRIMARY KEY,
    expected_id text REFERENCES expected_deliveries,
    source_system text NOT NULL,
    dataset text NOT NULL,
    schema_version integer NOT NULL CHECK (schema_version > 0),
    period date NOT NULL,
    received_at timestamptz NOT NULL,
    path text NOT NULL UNIQUE,
    checksum text NOT NULL CHECK (checksum ~ '^[0-9a-f]{64}$'),
    size_bytes bigint NOT NULL CHECK (size_bytes >= 0),
    declared_records bigint NOT NULL CHECK (declared_records >= 0),
    supersedes_id text REFERENCES observed_files,
    duplicate_of text REFERENCES observed_files,
    late boolean NOT NULL,
    status text NOT NULL CHECK (status IN (
        'received','validating','processing','succeeded','partially_accepted',
        'quarantined','failed','duplicate')),
    metadata jsonb NOT NULL
);
CREATE INDEX IF NOT EXISTS files_queue ON observed_files(status, received_at, dataset);
CREATE INDEX IF NOT EXISTS file_content ON observed_files(dataset, period, schema_version, checksum);
CREATE TABLE IF NOT EXISTS checksum_history (
    observation_id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    file_id text REFERENCES observed_files,
    path text NOT NULL,
    declared_sha text,
    verified_sha text,
    result text NOT NULL,
    observed_at timestamptz NOT NULL DEFAULT clock_timestamp(),
    UNIQUE NULLS NOT DISTINCT (path, declared_sha, verified_sha, result)
);
CREATE TABLE IF NOT EXISTS processing_runs (
    run_id uuid PRIMARY KEY,
    started_at timestamptz NOT NULL DEFAULT clock_timestamp(),
    finished_at timestamptz,
    status text NOT NULL DEFAULT 'running' CHECK (status IN ('running','succeeded','failed'))
);
CREATE TABLE IF NOT EXISTS processing_attempts (
    attempt_id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    run_id uuid NOT NULL REFERENCES processing_runs,
    file_id text NOT NULL REFERENCES observed_files,
    started_at timestamptz NOT NULL DEFAULT clock_timestamp(),
    finished_at timestamptz,
    status text NOT NULL CHECK (status IN ('validating','processing','succeeded','partially_accepted','quarantined','failed')),
    error text,
    UNIQUE (run_id, file_id)
);
CREATE TABLE IF NOT EXISTS processing_checkpoints (
    checkpoint_id uuid PRIMARY KEY,
    run_id uuid NOT NULL REFERENCES processing_runs,
    dataset text NOT NULL,
    bundle_path text NOT NULL UNIQUE,
    published_at timestamptz NOT NULL DEFAULT clock_timestamp()
);
CREATE TABLE IF NOT EXISTS quality_metrics (
    attempt_id bigint PRIMARY KEY REFERENCES processing_attempts,
    checkpoint_id uuid REFERENCES processing_checkpoints,
    input_records bigint NOT NULL CHECK (input_records >= 0),
    accepted bigint NOT NULL CHECK (accepted >= 0),
    quarantined bigint NOT NULL CHECK (quarantined >= 0),
    suppressed bigint NOT NULL CHECK (suppressed >= 0),
    deferred bigint NOT NULL CHECK (deferred >= 0),
    CHECK (input_records = accepted + quarantined + suppressed + deferred)
);
CREATE TABLE IF NOT EXISTS validation_errors (
    error_id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    file_id text REFERENCES observed_files,
    attempt_id bigint REFERENCES processing_attempts,
    path text NOT NULL,
    rule text NOT NULL,
    description text NOT NULL,
    detected_at timestamptz NOT NULL DEFAULT clock_timestamp(),
    UNIQUE NULLS NOT DISTINCT (file_id, attempt_id, path, rule, description)
);
CREATE OR REPLACE VIEW delivery_status AS
SELECT e.*, CASE WHEN o.file_id IS NULL AND e.scheduled_at>cutoff.at THEN 'expected'
                 ELSE coalesce(o.status, 'missing') END AS status
FROM expected_deliveries e
CROSS JOIN (SELECT coalesce((SELECT observation_cutoff FROM workspace),now()) AS at) cutoff
LEFT JOIN observed_files o ON o.file_id=e.file_id AND o.received_at<=cutoff.at;
CREATE OR REPLACE VIEW file_lineage AS
SELECT a.file_id,o.path,o.checksum,o.supersedes_id,o.received_at,a.run_id,a.attempt_id,a.status,
       c.bundle_path,m.input_records,m.accepted,m.quarantined,m.suppressed,m.deferred
FROM processing_attempts a JOIN observed_files o USING (file_id)
LEFT JOIN quality_metrics m USING (attempt_id)
LEFT JOIN processing_checkpoints c USING (checkpoint_id);

CREATE OR REPLACE FUNCTION enforce_state() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
    IF OLD.status = NEW.status OR (OLD.status, NEW.status) IN (
      ('received','validating'), ('failed','validating'),
      ('validating','processing'), ('validating','quarantined'), ('validating','failed'),
      ('processing','succeeded'), ('processing','partially_accepted'),
      ('processing','quarantined'), ('processing','failed')
    ) THEN RETURN NEW;
    END IF;
    RAISE EXCEPTION 'invalid ingestion transition from % to %', OLD.status, NEW.status;
END;
$$;
DROP TRIGGER IF EXISTS observed_state ON observed_files;
CREATE TRIGGER observed_state BEFORE UPDATE OF status ON observed_files
FOR EACH ROW EXECUTE FUNCTION enforce_state();
DROP TRIGGER IF EXISTS attempt_state ON processing_attempts;
CREATE TRIGGER attempt_state BEFORE UPDATE OF status ON processing_attempts
FOR EACH ROW EXECUTE FUNCTION enforce_state();
