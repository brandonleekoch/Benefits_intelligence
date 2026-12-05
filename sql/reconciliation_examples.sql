-- PostgreSQL. Each query uses evidence in the selected local warehouse.
-- For portfolio or BI use, pin a run_id instead of choosing the latest successful run.

-- 1. Published comparison amounts. Results aggregate identities at this analytical grain.
WITH latest AS (
    SELECT run_id FROM reconciliation.evaluations WHERE status='succeeded'
    ORDER BY finished_at DESC LIMIT 1
)
SELECT service_month,outcome,sum(expected_cents) AS expected_cents,sum(observed_cents) AS observed_cents
FROM reconciliation.published_results JOIN latest USING(run_id)
WHERE rule='CARRIER_PREMIUM' GROUP BY 1,2 ORDER BY 1,2;

-- 2. Candidate missing charges. The anti-join itself establishes no sufficiency.
SELECT h.coverage_id,h.total_cents
FROM history.premiums_as_of('2023-03-01','2023-04-01T00:00Z') h
WHERE NOT EXISTS (SELECT 1 FROM warehouse.carrier_lines l WHERE l.coverage_id=h.coverage_id
    AND l.service_month='2023-03-01' AND l._received_at<='2023-04-01T00:00Z')
LIMIT 20;

-- 3. Candidate unexpected charges.
SELECT l.coverage_id,l.amount_cents FROM warehouse.carrier_lines l
WHERE l.service_month='2023-03-01' AND l._received_at<='2023-04-01T00:00Z'
AND NOT EXISTS (SELECT 1 FROM history.premiums_as_of('2023-03-01','2023-04-01T00:00Z') h
    WHERE h.coverage_id=l.coverage_id) LIMIT 20;

-- 4. Signed and absolute variance. Aggregate absolute values before netting.
SELECT rule,expected_cents,observed_cents,signed_cents,abs(signed_cents) AS absolute_cents
FROM reconciliation.exception_inventory ORDER BY absolute_cents DESC NULLS LAST LIMIT 20;

-- 5. Payroll installments at monthly grain.
SELECT coverage_id,service_month,sum(deduction_cents) AS employee_cents,
       sum(contribution_cents) AS employer_cents,count(DISTINCT installment) AS installments
FROM warehouse.payroll_items WHERE service_month='2023-03-01' AND funding='insured'
GROUP BY 1,2 ORDER BY 1 LIMIT 20;

-- 6. Original versus revised expectation and recorded adjustment.
SELECT rule,service_month,employer_id,original_expected_cents,revised_expected_cents,
       posted_adjustment_cents,correction_cents FROM reconciliation.retroactive_adjustments
WHERE changed_obligations>0 ORDER BY abs(correction_cents) DESC LIMIT 20;

-- 7. Deduplicated exposure. The carrier header rule acts as a diagnostic.
SELECT rule,sum(supported_gross_cents) FROM reconciliation.financial_exposure
WHERE run_id=(SELECT run_id FROM reconciliation.evaluations WHERE status='succeeded'
              ORDER BY finished_at DESC LIMIT 1)
GROUP BY rule;

-- 8. Open inventory and age.
SELECT status,count(*) AS cases,max(age_days) AS oldest_days FROM reconciliation.exception_inventory
WHERE status IN ('open','awaiting_source_data','investigating','reopened') GROUP BY 1;

-- 9. Carrier drill-through. CLI trace covers additional source tables and evidence.
SELECT e.exception_id,f.path,f.checksum,f.checkpoint,c.ingestion_run
FROM reconciliation.exception_inventory e
JOIN warehouse.carrier_lines l ON (l.coverage_id,l.service_month)=(e.business_key,e.service_month)
    AND l._received_at<=e.last_known_at
JOIN audit.source_files f ON (f.checkpoint,f.file_id)=(l._checkpoint,l._file_id)
JOIN audit.checkpoints c USING(checkpoint)
WHERE e.rule='CARRIER_PREMIUM' ORDER BY e.exception_id LIMIT 20;

-- 10. Missing scheduled evidence.
SELECT source_system,dataset,reporting_period,count(*) AS missing
FROM audit.dbt_delivery_observations
WHERE scheduled AND scheduled_at<=observed_through
AND (received_at IS NULL OR received_at>observed_through) GROUP BY 1,2,3 ORDER BY 3,1,2 LIMIT 30;

-- 11. Read supported and preliminary amounts separately.
SELECT outcome,sum(comparisons) AS comparisons,sum(signed_cents) AS residual_cents
FROM reconciliation.published_results
WHERE run_id=(SELECT run_id FROM reconciliation.evaluations WHERE status='succeeded'
              ORDER BY finished_at DESC LIMIT 1)
AND rule='CARRIER_PREMIUM' GROUP BY outcome ORDER BY outcome;

-- 12. Failed and blocked stages.
SELECT pipeline_id,stage,stage_status,exit_code,details FROM reconciliation.pipeline_health
WHERE stage_status IN ('failed','blocked','interrupted') ORDER BY started_at DESC,ordinal LIMIT 20;

-- 13. Replay history per stable ID and outcome.
SELECT e.exception_id,a.outcome,count(*) AS evaluations FROM reconciliation.exceptions e
JOIN reconciliation.exception_evaluations a USING(exception_id)
GROUP BY 1,2 HAVING count(*)>1 ORDER BY evaluations DESC LIMIT 20;

-- 14. Missing amounts remain null in unavailable comparisons.
SELECT service_month,sum(unavailable_comparisons) AS unavailable,sum(supported_net_cents) AS supported_net_cents
FROM reconciliation.financial_exposure WHERE rule='PAYROLL_EMPLOYEE'
AND run_id=(SELECT run_id FROM reconciliation.evaluations WHERE status='succeeded'
            ORDER BY finished_at DESC LIMIT 1)
GROUP BY 1 ORDER BY 1;
