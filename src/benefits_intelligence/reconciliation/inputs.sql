-- Dynamic receipt evidence for this service month, independent of the dbt reporting cutoff.
CREATE TEMP TABLE input_scope ON COMMIT DROP AS
WITH requirements(dataset,scope) AS (
    VALUES ('employers','history'),('employees','history'),('organization','history'),('plans','history'),
           ('carriers','history'),('rates','history'),('elections','history'),
           ('coverage','history'),('employment_events','history'),('carrier_lines','month'),
           ('carrier_invoices','month'),('carrier_adjustments','posting'),('billing_invoices','month'),
           ('billing_lines','month'),('pay_periods','month'),('payroll_items','month'),
           ('payroll_adjustments','posting')
)
SELECT r.dataset,count(o.file_id) FILTER (WHERE o.scheduled)>0
       AND coalesce(bool_and(coalesce(
         o.received_at<=least(x.known_at,o.observed_through)
         AND o.file_status IN ('succeeded','partially_accepted')
         AND o.quarantined=0 AND o.accepted IS NOT NULL AND o.deferred IS NOT NULL
         AND (coalesce(o.accepted,0)+coalesce(o.deferred,0)=0 OR EXISTS (
             SELECT 1 FROM audit.source_files s WHERE s.file_id=o.file_id
         ))
       ,false)) FILTER (WHERE o.file_id IS NOT NULL),false)
       AND (r.scope<>'posting' OR count(DISTINCT o.reporting_period) FILTER (WHERE o.scheduled)=2)
       AS available
FROM requirements r CROSS JOIN context x
LEFT JOIN delivery_snapshot o ON r.dataset=o.dataset
 AND (o.scheduled OR o.file_status IS DISTINCT FROM 'duplicate')
 AND CASE r.scope WHEN 'history' THEN o.reporting_period<=x.service_month
                 WHEN 'month' THEN o.reporting_period=x.service_month
                 ELSE o.reporting_period BETWEEN x.service_month AND (x.service_month+interval '1 month')::date END
 AND (o.scheduled OR o.received_at<=x.known_at)
GROUP BY r.dataset,r.scope;
ANALYZE input_scope;

CREATE TEMP TABLE blockers ON COMMIT DROP AS
SELECT d.dataset,(d.payload->>'employer_id')::bigint AS employer_id,
       (d.payload->>'coverage_id')::bigint AS coverage_id,count(*) AS records
FROM audit.dependencies d JOIN audit.source_files f ON (d.checkpoint,d.file_id)=(f.checkpoint,f.file_id)
CROSS JOIN context x
WHERE d.state IN ('unresolved','conflict') AND d.received_at<=x.known_at
  AND CASE WHEN d.dataset IN ('coverage','elections','employment_events','rates','employees','organization','plans','employers','carriers')
           THEN f.reporting_period<=x.service_month
           WHEN d.dataset IN ('payroll_adjustments','carrier_adjustments')
           THEN (d.payload->>'service_month')::date=x.service_month
           ELSE f.reporting_period=x.service_month END
GROUP BY 1,2,3;
CREATE INDEX ON blockers(coverage_id) WHERE coverage_id IS NOT NULL;
CREATE INDEX ON blockers(employer_id,dataset);
ANALYZE blockers;

CREATE TEMP TABLE obligations ON COMMIT DROP AS
SELECT cutoff.label,c.coverage_id,c.employee_id,c.employer_id,c.plan_id,p.carrier_id,c.tier,p.funding,
       r.total_cents::numeric(38,0) AS total_cents,
       floor(r.total_cents::numeric*r.employer_percent/100) AS employer_cents,
       r.total_cents-floor(r.total_cents::numeric*r.employer_percent/100) AS employee_cents,
       r._record_id AS rate_record_id
FROM context x
CROSS JOIN LATERAL (VALUES ('original',x.original_known_at),('revised',x.known_at)) cutoff(label,known)
CROSS JOIN LATERAL history.coverage_as_of(x.service_month,cutoff.known) c
JOIN warehouse.plans p ON p.plan_id=c.plan_id AND p._received_at<=cutoff.known
 AND p.effective_on<=x.service_month AND (p.expires_on IS NULL OR p.expires_on>x.service_month)
LEFT JOIN LATERAL (
    SELECT v.* FROM (
        SELECT DISTINCT ON (effective_on) effective_on,expires_on,total_cents,employer_percent,_record_id
        FROM warehouse.rates q WHERE q.plan_id=c.plan_id AND q.tier=c.tier AND q.effective_on<=x.service_month
          AND q._received_at<=cutoff.known AND q.recorded_at<=cutoff.known
        ORDER BY effective_on DESC,record_version DESC,_received_at DESC
    ) v WHERE v.expires_on IS NULL OR v.expires_on>x.service_month
    ORDER BY v.effective_on DESC LIMIT 1
) r ON true;
CREATE INDEX ON obligations(label,coverage_id);
ANALYZE obligations;
