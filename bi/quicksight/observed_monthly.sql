-- PostgreSQL custom SQL. Filter to exactly one run before aggregating.
SELECT p.run_id::text AS run_id,p.profile,(p.context->>'known_at')::timestamptz AS knowledge_at,
       m.employer_id::text AS employer_key,m.service_month,
       m.eligible_employees,m.covered_employees,m.expected_premium_cents,m.invoiced_premium_cents,
       m.billed_fee_cents,m.premium_comparison_status
FROM bi.publications p
JOIN bi.sections s ON s.run_id=p.run_id AND s.section='executive'
CROSS JOIN LATERAL jsonb_to_recordset(s.rows) AS m(
    employer_id bigint,service_month date,eligible_employees bigint,covered_employees bigint,
    expected_premium_cents numeric(38,0),invoiced_premium_cents numeric(38,0),
    billed_fee_cents numeric(38,0),premium_comparison_status text
)
