-- 1. Inspect source tables, physical types and nullability.
SELECT table_schema,table_name,column_name,data_type,is_nullable
FROM information_schema.columns
WHERE table_schema='warehouse' AND table_name IN ('coverage','rates','carrier_lines')
ORDER BY table_name,ordinal_position;

-- 2. Verify one committed batch and the recorded outcome identity.
SELECT dataset,status,input_rows,inserted,existing,deferred,rejected,
       input_rows=inserted+existing+deferred+rejected AS balanced
FROM audit.attempts WHERE operation='load' AND status='loaded'
ORDER BY attempt_id LIMIT 5;

-- 3. Find employees and coverage in the unresolved dependency queue.
SELECT dataset,payload->>'employee_id' AS employee_id,current_rules
FROM audit.dependencies
WHERE state='unresolved' AND dataset IN ('employees','coverage')
ORDER BY dataset,dependency_id LIMIT 12;

-- 4. Join employer, employee, plan and election without changing election grain.
SELECT h.employer_name,w.employee_id,p.category,e.record_version,e.effective_on,e.decision
FROM warehouse.elections e
JOIN warehouse.employees w USING(employee_id)
JOIN warehouse.plans p USING(plan_id)
JOIN warehouse.employers h ON h.employer_id=e.employer_id
ORDER BY h.employer_name,w.employee_id,e.election_id,e.record_version LIMIT 12;

-- 5. Write latest-known selection and compare each receipt to its predecessor.
WITH versioned AS (
    SELECT election_id,record_version,decision,_received_at,
           row_number() OVER (PARTITION BY election_id ORDER BY record_version DESC,_received_at DESC) AS recent,
           lag(_received_at) OVER (PARTITION BY election_id ORDER BY record_version,_received_at) AS prior_receipt
    FROM warehouse.elections WHERE _received_at<='2023-08-31T00:00:00Z'
)
SELECT * FROM versioned WHERE recent=1
ORDER BY prior_receipt DESC NULLS LAST,election_id LIMIT 12;

-- 6. Count active coverage on the business date by employer.
SELECT h.employer_name,count(*) AS enrolled_coverages
FROM history.coverage_as_of('2023-03-01','2023-04-15T00:00:00Z') a
JOIN warehouse.employers h USING(employer_id)
GROUP BY h.employer_name ORDER BY enrolled_coverages DESC LIMIT 12;

-- 7. Contrast business time with an independent earlier knowledge cutoff.
SELECT 'early' AS knowledge,count(*) AS coverages
FROM history.coverage_as_of('2023-03-01','2023-04-08T00:00:00Z')
UNION ALL
SELECT 'later',count(*) FROM history.coverage_as_of('2023-03-01','2023-05-01T00:00:00Z');

-- 8. Compare originally available rates with later corrections and exact contribution splits.
WITH premiums AS (
    SELECT 'early' AS snapshot,p.* FROM history.premiums_as_of('2023-07-01','2023-08-08T00:00:00Z') p
    UNION ALL
    SELECT 'later',p.* FROM history.premiums_as_of('2023-07-01','2023-09-01T00:00:00Z') p
)
SELECT snapshot,count(*) AS insured_coverages,count(*) FILTER (WHERE rate_version>1) AS revised_rates,
       sum(total_cents) AS insured_cents,sum(employer_cents) AS employer_cents,
       sum(employee_cents) AS employee_cents
FROM premiums GROUP BY snapshot ORDER BY snapshot;

-- 9. Reconcile header and line totals after grouping at the correct grain.
SELECT service_month, sum(header_cents) AS headers, sum(billed_cents) AS lines,
       count(*) FILTER (WHERE residual_cents<>0) AS residual_grains
FROM warehouse.carrier_header_residuals GROUP BY service_month ORDER BY service_month;

-- 10. Compare the base carrier sum to the intentional fan-out with payroll.
WITH correct AS (
    SELECT sum(amount_cents) AS cents FROM warehouse.carrier_lines WHERE service_month='2023-03-01'
), multiplied AS (
    SELECT sum(l.amount_cents) AS cents
    FROM warehouse.carrier_lines l JOIN warehouse.payroll_items p USING(coverage_id,service_month)
    WHERE l.service_month='2023-03-01'
)
SELECT correct.cents AS original_cents,multiplied.cents AS incorrect_join_cents FROM correct,multiplied;

-- 11. Inspect the real PostgreSQL access plan.
EXPLAIN (ANALYZE, BUFFERS)
SELECT sum(amount_cents) FROM warehouse.carrier_lines
WHERE service_month='2023-03-01' AND carrier_id=1 AND employer_id=1;

-- 12. Local INSERT/ON CONFLICT equivalent of the version-preserving Snowflake MERGE.
BEGIN;
CREATE TEMP TABLE lab_versions (
    election_id bigint, record_version integer, decision text,
    PRIMARY KEY (election_id,record_version)
) ON COMMIT DROP;
INSERT INTO lab_versions VALUES (11,1,'elected'),(11,2,'waived'),(11,1,'elected')
ON CONFLICT(election_id,record_version) DO NOTHING;
SELECT * FROM lab_versions ORDER BY election_id,record_version;
ROLLBACK;

-- Additional examples. Lead shows the next observed interval and an anti-join finds a source gap.
SELECT employee_id,effective_on,lead(effective_on) OVER (
    PARTITION BY employee_id ORDER BY effective_on,employment_event_id
) AS next_employment_event
FROM warehouse.employment_events ORDER BY employee_id,effective_on LIMIT 12;

SELECT l.employer_id,l.carrier_id,l.service_month,l.billed_cents
FROM warehouse.carrier_monthly l
WHERE NOT EXISTS (
    SELECT 1 FROM warehouse.carrier_invoices h
    WHERE (h.employer_id,h.carrier_id,h.service_month)=(l.employer_id,l.carrier_id,l.service_month)
) ORDER BY l.service_month,l.employer_id,l.carrier_id LIMIT 12;

-- Late enrollment and conflicting warehouse records, traceable to the raw file.
SELECT e.election_id,e.record_version,e.effective_on,e.recorded_at,e._received_at,
       f.path,f.checksum,c.ingestion_run
FROM warehouse.elections e
JOIN audit.source_files f ON (e._checkpoint,e._file_id)=(f.checkpoint,f.file_id)
JOIN audit.checkpoints c ON c.checkpoint=f.checkpoint
WHERE e.record_version>1 ORDER BY e._received_at,e.election_id LIMIT 12;

SELECT a.dataset,a.status,a.error,c.record_id,c.file_id
FROM audit.attempts a LEFT JOIN audit.conflicts c USING(attempt_id)
WHERE c.conflict_id IS NOT NULL OR a.status='failed' ORDER BY a.attempt_id LIMIT 12;
