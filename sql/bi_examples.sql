-- psql -v analytics_schema=m4_verified -v service_month=2023-03-01 -v run_id=...
-- 1–2. Read the canonical executive mart and reproduce the monthly employer KPI.
SELECT employer_id,service_month,observed_employer_groups,eligible_employees
FROM :"analytics_schema".mart_executive_intelligence WHERE service_month=:'service_month' LIMIT 10;

SELECT sum(observed_employer_groups) AS groups,count(DISTINCT employer_id) AS distinct_groups
FROM :"analytics_schema".mart_executive_intelligence WHERE service_month=:'service_month';

-- 3. Employer-month participation uses a weighted distinct denominator.
SELECT sum(covered_eligible_employees)::numeric/nullif(sum(eligible_employees),0) AS participation
FROM :"analytics_schema".mart_enrollment_intelligence WHERE service_month=:'service_month';

-- 4. Independent source comparison respects the run knowledge cutoff.
SELECT sum(l.amount_cents) AS warehouse_invoiced_cents
FROM warehouse.carrier_lines l JOIN bi.publications p ON p.run_id=:'run_id'
WHERE l.service_month=:'service_month' AND l._received_at<=(p.context->>'known_at')::timestamptz;

-- 5. Net and gross differ when positive and negative discrepancies offset.
SELECT sum(signed_cents) AS net,sum(absolute_cents) AS gross
FROM reconciliation.published_results
WHERE run_id=:'run_id' AND rule='CARRIER_PREMIUM' AND outcome='supported_discrepancy';

-- 6. Compare employer amounts after the mart has enforced one row per group.
SELECT employer_id,expected_premium_cents,invoiced_premium_cents,premium_comparison_status
FROM :"analytics_schema".mart_billing_intelligence
WHERE service_month=:'service_month' ORDER BY invoiced_premium_cents DESC NULLS LAST LIMIT 10;

-- 7. Link a metric source to dbt dependency metadata imported from the manifest.
SELECT node->>'model' AS model,node->>'depends_on' AS parents
FROM bi.sections s CROSS JOIN LATERAL jsonb_array_elements(s.rows) AS node
WHERE s.run_id=:'run_id' AND s.section='models' AND node->>'model'='mart_executive_intelligence';

-- 8. Inspect retained exception evidence for the selected publication.
SELECT node->>'exception_id' AS exception,node->>'status' AS status,node->>'reason' AS reason
FROM bi.sections s CROSS JOIN LATERAL jsonb_array_elements(s.rows) AS node
WHERE s.run_id=:'run_id' AND s.section='exceptions' LIMIT 15;

-- 9. A monetary sum remains null without an eligible comparison.
SELECT sum(signed_cents) FILTER (WHERE outcome='supported_discrepancy') AS supported_cents,
       sum(comparisons) FILTER (WHERE outcome='preliminary') AS preliminary
FROM reconciliation.published_results WHERE run_id=:'run_id' AND rule='PAYROLL_EMPLOYEE';

-- 10. Against the existing representative enterprise warehouse, select its bounded payroll run.
-- SELECT rule,outcome,sum(comparisons),sum(signed_cents) FROM reconciliation.published_results
-- WHERE run_id=(SELECT run_id FROM reconciliation.evaluations WHERE status='succeeded'
-- ORDER BY started_at DESC LIMIT 1) AND rule LIKE 'PAYROLL_%' GROUP BY 1,2;

-- 11–14. Execute the proposed dataset in PostgreSQL and design the cloud pieces from the guide.
-- Use bi/quicksight/observed_monthly.sql in a separate SQL invocation or client query editor.

-- 15. Inspect bounded BI query behavior.
EXPLAIN (ANALYZE,BUFFERS)
SELECT section,rows FROM bi.sections WHERE run_id=:'run_id';
