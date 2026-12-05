CREATE SCHEMA IF NOT EXISTS reconciliation;

CREATE TABLE IF NOT EXISTS reconciliation.pipeline_runs (
    pipeline_id uuid PRIMARY KEY,
    mode text NOT NULL CHECK (mode IN ('full','committed')),
    status text NOT NULL CHECK (status IN ('running','succeeded','failed','interrupted')),
    started_at timestamptz NOT NULL DEFAULT clock_timestamp(),
    finished_at timestamptz
);
CREATE TABLE IF NOT EXISTS reconciliation.pipeline_stages (
    pipeline_id uuid NOT NULL REFERENCES reconciliation.pipeline_runs,
    stage text NOT NULL,
    ordinal integer NOT NULL CHECK (ordinal > 0),
    status text NOT NULL CHECK (status IN ('running','succeeded','failed','blocked','interrupted')),
    started_at timestamptz NOT NULL DEFAULT clock_timestamp(),
    finished_at timestamptz,
    exit_code integer,
    details jsonb NOT NULL DEFAULT '{}'::jsonb,
    PRIMARY KEY (pipeline_id,stage), UNIQUE (pipeline_id,ordinal)
);
CREATE TABLE IF NOT EXISTS reconciliation.evaluations (
    run_id uuid PRIMARY KEY,
    pipeline_id uuid REFERENCES reconciliation.pipeline_runs,
    start_month date NOT NULL,
    end_month date NOT NULL CHECK (end_month>start_month),
    original_known_at timestamptz NOT NULL,
    known_at timestamptz NOT NULL CHECK (known_at>=original_known_at),
    tolerance_cents bigint NOT NULL CHECK (tolerance_cents>=0),
    rules text[] NOT NULL,
    status text NOT NULL CHECK (status IN ('running','succeeded','failed','interrupted')),
    started_at timestamptz NOT NULL DEFAULT clock_timestamp(),
    finished_at timestamptz,
    error text
);
CREATE TABLE IF NOT EXISTS reconciliation.results (
    run_id uuid NOT NULL REFERENCES reconciliation.evaluations,
    rule text NOT NULL, service_month date NOT NULL,
    employer_id bigint, carrier_id bigint, outcome text NOT NULL, reason text NOT NULL,
    comparisons bigint NOT NULL CHECK (comparisons > 0),
    expected_cents numeric(38,0), observed_cents numeric(38,0),
    signed_cents numeric(38,0), absolute_cents numeric(38,0),
    over_cents numeric(38,0), under_cents numeric(38,0),
    original_expected_cents numeric(38,0), original_observed_cents numeric(38,0), adjustment_cents numeric(38,0),
    correction_cents numeric(38,0), changed_obligations bigint NOT NULL,
    UNIQUE NULLS NOT DISTINCT (run_id,rule,service_month,employer_id,carrier_id,outcome,reason)
);
CREATE TABLE IF NOT EXISTS reconciliation.exceptions (
    exception_id text PRIMARY KEY,
    rule text NOT NULL,service_month date NOT NULL,
    employer_id bigint,carrier_id bigint,business_key bigint NOT NULL,
    status text NOT NULL CHECK (status IN ('open','investigating','awaiting_source_data','resolved','superseded','reopened')),
    first_detected_at timestamptz NOT NULL DEFAULT clock_timestamp(),
    last_evaluated_at timestamptz NOT NULL DEFAULT clock_timestamp(),
    last_known_at timestamptz NOT NULL,
    resolved_at timestamptz,
    last_run_id uuid NOT NULL REFERENCES reconciliation.evaluations,
    UNIQUE (rule,service_month,business_key)
);
CREATE TABLE IF NOT EXISTS reconciliation.exception_evaluations (
    exception_id text NOT NULL REFERENCES reconciliation.exceptions,
    run_id uuid NOT NULL REFERENCES reconciliation.evaluations,
    outcome text NOT NULL, reason text NOT NULL, severity text NOT NULL,
    expected_cents numeric(38,0), observed_cents numeric(38,0), signed_cents numeric(38,0),
    absolute_cents numeric(38,0), original_expected_cents numeric(38,0),
    original_observed_cents numeric(38,0),adjustment_cents numeric(38,0),evidence jsonb NOT NULL,
    evaluated_at timestamptz NOT NULL DEFAULT clock_timestamp(),
    PRIMARY KEY (exception_id,run_id)
);
CREATE TABLE IF NOT EXISTS reconciliation.status_history (
    event_id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    exception_id text NOT NULL REFERENCES reconciliation.exceptions,
    run_id uuid REFERENCES reconciliation.evaluations,
    from_status text,to_status text NOT NULL,reason text NOT NULL,
    changed_at timestamptz NOT NULL DEFAULT clock_timestamp()
);
CREATE INDEX IF NOT EXISTS reconciliation_status ON reconciliation.exceptions(status,service_month);
CREATE INDEX IF NOT EXISTS reconciliation_result_run ON reconciliation.results(run_id);
CREATE TABLE IF NOT EXISTS reconciliation.dbt_invocations (
    invocation_id text PRIMARY KEY, started_at timestamptz NOT NULL,
    elapsed_seconds double precision NOT NULL, models integer NOT NULL,
    tests integer NOT NULL, failed integer NOT NULL, artifact_sha256 text NOT NULL
);
CREATE TABLE IF NOT EXISTS reconciliation.dbt_nodes (
    invocation_id text REFERENCES reconciliation.dbt_invocations,
    node_id text NOT NULL,status text NOT NULL,elapsed_seconds double precision NOT NULL,
    PRIMARY KEY (invocation_id,node_id)
);
CREATE TABLE IF NOT EXISTS reconciliation.ingestion_attempts (
    attempt_id bigint PRIMARY KEY,file_id text NOT NULL,source_system text NOT NULL,
    dataset text NOT NULL,attempt_status text NOT NULL,started_at timestamptz NOT NULL,
    finished_at timestamptz
);

CREATE TABLE IF NOT EXISTS reconciliation.pending_registry (
    exception_id text NOT NULL,rule text NOT NULL,service_month date NOT NULL,
    employer_id bigint,carrier_id bigint,business_key bigint NOT NULL,outcome text NOT NULL,reason text NOT NULL,
    expected_cents numeric,observed_cents numeric,signed_cents numeric,original_expected_cents numeric,
    original_observed_cents numeric,adjustment_cents numeric,evidence jsonb NOT NULL,
    run_id uuid NOT NULL REFERENCES reconciliation.evaluations,known_at timestamptz NOT NULL,
    old_status text,current_evaluation boolean NOT NULL,new_status text NOT NULL,severity text NOT NULL,
    PRIMARY KEY (run_id,exception_id)
);

CREATE OR REPLACE VIEW reconciliation.published_results AS
SELECT r.* FROM reconciliation.results r JOIN reconciliation.evaluations v USING(run_id)
WHERE v.status='succeeded';

CREATE OR REPLACE VIEW reconciliation.exception_inventory AS
SELECT e.*, greatest(0,current_date-e.first_detected_at::date) AS age_days,
       a.outcome,a.reason,a.severity,a.expected_cents,a.observed_cents,a.signed_cents,a.absolute_cents,
       a.original_expected_cents,a.original_observed_cents,a.adjustment_cents,a.evidence
FROM reconciliation.exceptions e
JOIN reconciliation.exception_evaluations a ON (e.exception_id,e.last_run_id)=(a.exception_id,a.run_id);

-- Group by rule as well as period. Diagnostic header controls never contribute exposure.
CREATE OR REPLACE VIEW reconciliation.financial_exposure AS
SELECT run_id,rule,service_month,employer_id,carrier_id,
       sum(comparisons) FILTER (WHERE outcome='supported_discrepancy') AS supported_discrepancies,
       sum(over_cents) FILTER (WHERE outcome='supported_discrepancy' AND rule<>'CARRIER_HEADER') AS supported_over_cents,
       sum(under_cents) FILTER (WHERE outcome='supported_discrepancy' AND rule<>'CARRIER_HEADER') AS supported_under_cents,
       sum(signed_cents) FILTER (WHERE outcome='supported_discrepancy' AND rule<>'CARRIER_HEADER') AS supported_net_cents,
       sum(absolute_cents) FILTER (WHERE outcome='supported_discrepancy' AND rule<>'CARRIER_HEADER') AS supported_gross_cents,
       sum(signed_cents) FILTER (WHERE outcome='preliminary' AND rule<>'CARRIER_HEADER') AS preliminary_net_cents,
       sum(absolute_cents) FILTER (WHERE outcome='preliminary' AND rule<>'CARRIER_HEADER') AS preliminary_gross_cents,
       sum(comparisons) FILTER (WHERE outcome='unavailable') AS unavailable_comparisons
FROM reconciliation.published_results GROUP BY run_id,rule,service_month,employer_id,carrier_id;

CREATE OR REPLACE VIEW reconciliation.pipeline_health AS
SELECT r.pipeline_id,r.mode,r.status,r.started_at,r.finished_at,s.stage,s.ordinal,s.status AS stage_status,
       s.exit_code,extract(epoch FROM s.finished_at-s.started_at) AS stage_seconds,s.details
FROM reconciliation.pipeline_runs r LEFT JOIN reconciliation.pipeline_stages s USING(pipeline_id);

CREATE OR REPLACE FUNCTION reconciliation.classify(
    applicable boolean, conflict boolean, unresolved boolean, sufficient boolean,
    expected numeric, observed numeric, nonmoney_defect boolean, tolerance bigint
) RETURNS text LANGUAGE sql IMMUTABLE AS $$
    SELECT CASE WHEN NOT applicable THEN 'not_applicable'
                WHEN conflict THEN 'conflicting_evidence'
                WHEN unresolved AND (expected IS NULL OR observed IS NULL) THEN 'unresolved_dependency'
                WHEN expected IS NULL OR observed IS NULL THEN 'unavailable'
                WHEN NOT coalesce(sufficient,false) OR unresolved THEN 'preliminary'
                WHEN nonmoney_defect OR abs(observed-expected)>tolerance THEN 'supported_discrepancy'
                ELSE 'reconciled' END
$$;

CREATE OR REPLACE VIEW reconciliation.retroactive_adjustments AS
SELECT run_id,rule,service_month,employer_id,carrier_id,outcome,
       sum(changed_obligations) AS changed_obligations,
       sum(original_expected_cents) AS original_expected_cents,
       sum(original_observed_cents) AS original_observed_cents,
       sum(expected_cents) AS revised_expected_cents,
       sum(adjustment_cents) AS posted_adjustment_cents,sum(correction_cents) AS correction_cents,
       sum(signed_cents) AS remaining_observed_residual_cents
FROM reconciliation.published_results WHERE rule IN ('CARRIER_PREMIUM','PAYROLL_EMPLOYEE','PAYROLL_EMPLOYER')
GROUP BY run_id,rule,service_month,employer_id,carrier_id,outcome;

CREATE OR REPLACE VIEW reconciliation.missing_evidence AS
SELECT run_id,rule,service_month,employer_id,carrier_id,outcome,reason,sum(comparisons) AS comparisons
FROM reconciliation.published_results WHERE outcome IN ('unavailable','unresolved_dependency','preliminary','conflicting_evidence')
GROUP BY run_id,rule,service_month,employer_id,carrier_id,outcome,reason;
