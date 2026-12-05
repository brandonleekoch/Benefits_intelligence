-- PostgreSQL custom SQL. Filter to one run and one rule before presenting money.
SELECT p.run_id::text AS run_id,p.profile,(p.context->>'known_at')::timestamptz AS knowledge_at,
       r.employer_id::text AS employer_key,r.carrier_id::text AS carrier_key,
       r.service_month,r.rule,r.outcome,r.comparisons,
       CASE WHEN r.outcome='supported_discrepancy' AND r.rule<>'CARRIER_HEADER' THEN r.over_cents END AS supported_over_cents,
       CASE WHEN r.outcome='supported_discrepancy' AND r.rule<>'CARRIER_HEADER' THEN r.under_cents END AS supported_under_cents,
       CASE WHEN r.outcome='supported_discrepancy' AND r.rule<>'CARRIER_HEADER' THEN r.signed_cents END AS supported_net_cents,
       CASE WHEN r.outcome='supported_discrepancy' AND r.rule<>'CARRIER_HEADER' THEN r.absolute_cents END AS supported_gross_cents,
       CASE WHEN r.outcome='preliminary' AND r.rule<>'CARRIER_HEADER' THEN r.signed_cents END AS preliminary_net_cents
FROM bi.publications p
JOIN bi.sections s ON s.run_id=p.run_id AND s.section='reconciliation'
CROSS JOIN LATERAL jsonb_to_recordset(s.rows) AS r(
    employer_id bigint,carrier_id bigint,service_month date,rule text,outcome text,comparisons bigint,
    signed_cents numeric(38,0),absolute_cents numeric(38,0),over_cents numeric(38,0),under_cents numeric(38,0)
)
