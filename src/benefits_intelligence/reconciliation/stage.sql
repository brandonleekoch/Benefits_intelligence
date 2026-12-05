INSERT INTO reconciliation.results
SELECT x.run_id,e.rule,e.service_month,e.employer_id,e.carrier_id,e.outcome,e.reason,count(*),
       sum(e.expected_cents),sum(e.observed_cents),sum(e.signed_cents),sum(abs(e.signed_cents)),
       sum(e.signed_cents) FILTER (WHERE e.signed_cents>0),
       -sum(e.signed_cents) FILTER (WHERE e.signed_cents<0),
       sum(e.original_expected_cents),sum(e.original_observed_cents),sum(e.adjustment_cents),
       sum(e.expected_cents-e.original_expected_cents),
       count(*) FILTER (WHERE e.expected_cents<>e.original_expected_cents)
FROM evaluated e CROSS JOIN context x GROUP BY 1,2,3,4,5,6,7;

INSERT INTO reconciliation.pending_registry
SELECT e.exception_id,e.rule,e.service_month,e.employer_id,e.carrier_id,e.business_key,e.outcome,e.reason,
       e.expected_cents,e.observed_cents,e.signed_cents,e.original_expected_cents,
       e.original_observed_cents,e.adjustment_cents,
       e.evidence || jsonb_build_object('missing_datasets',e.missing,'sufficient',e.sufficient,'unresolved',e.unresolved),
       x.run_id,x.known_at,old.status AS old_status,
       old.exception_id IS NULL OR x.known_at>=old.last_known_at AS current_evaluation,
       CASE WHEN old.status='superseded' THEN old.status
            WHEN e.outcome='reconciled' THEN 'resolved'
            WHEN e.outcome IN ('supported_discrepancy','conflicting_evidence') THEN
                 CASE WHEN old.status='resolved' THEN 'reopened'
                      WHEN old.status IN ('investigating','reopened') THEN old.status ELSE 'open' END
            WHEN old.status='resolved' THEN old.status
            ELSE 'awaiting_source_data' END AS new_status,
       CASE WHEN e.outcome='conflicting_evidence' THEN 'high'
            WHEN e.outcome='supported_discrepancy' AND abs(e.signed_cents)>=10000 THEN 'high'
            WHEN e.outcome='supported_discrepancy' THEN 'medium' ELSE 'low' END AS severity
FROM evaluated e CROSS JOIN context x
LEFT JOIN reconciliation.exceptions old USING(exception_id)
WHERE old.exception_id IS NOT NULL OR e.outcome IN ('supported_discrepancy','conflicting_evidence');
