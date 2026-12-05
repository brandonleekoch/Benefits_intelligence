CREATE INDEX IF NOT EXISTS coverage_employee_window
    ON warehouse.coverage(employee_id, effective_on, expires_on);
CREATE INDEX IF NOT EXISTS employment_employee_time
    ON warehouse.employment_events(employee_id, effective_on, _received_at);
CREATE INDEX IF NOT EXISTS rate_lookup
    ON warehouse.rates(plan_id, tier, effective_on DESC, record_version DESC);
CREATE INDEX IF NOT EXISTS carrier_lines_by_month
    ON warehouse.carrier_lines(service_month, carrier_id, employer_id);

CREATE OR REPLACE VIEW history.employment_versions AS
SELECT e.*, lead(effective_on) OVER (
    PARTITION BY employee_id ORDER BY effective_on, employment_event_id, record_version
) AS next_observed_effective_on
FROM warehouse.employment_events e;

CREATE OR REPLACE VIEW history.eligibility_intervals AS SELECT * FROM warehouse.eligibility;
CREATE OR REPLACE VIEW history.dependent_intervals AS SELECT * FROM warehouse.dependent_coverage;
CREATE OR REPLACE VIEW history.plan_rate_versions AS SELECT * FROM warehouse.rates;
CREATE OR REPLACE VIEW history.election_versions AS SELECT * FROM warehouse.elections;
CREATE OR REPLACE VIEW history.coverage_versions AS SELECT * FROM warehouse.coverage;

CREATE OR REPLACE FUNCTION history.employment_as_of(business_on date, known_at timestamptz)
RETURNS SETOF warehouse.employment_events
LANGUAGE sql STABLE AS $$
    WITH versions AS (
        SELECT DISTINCT ON (employment_event_id) e.*
        FROM warehouse.employment_events e
        WHERE e._received_at <= known_at AND e.recorded_at <= known_at
        ORDER BY employment_event_id, record_version DESC, _received_at DESC
    )
    SELECT DISTINCT ON (employee_id) * FROM versions
    WHERE effective_on <= business_on
    ORDER BY employee_id, effective_on DESC, (event_type='termination') DESC,
             recorded_at DESC, employment_event_id DESC
$$;

CREATE OR REPLACE FUNCTION history.coverage_as_of(business_on date, known_at timestamptz)
RETURNS TABLE (
    coverage_id bigint, employee_id bigint, employer_id integer, plan_id bigint, tier text,
    effective_on date, expires_on date, coverage_version integer, election_version integer,
    coverage_received_at timestamptz, election_received_at timestamptz
)
LANGUAGE sql STABLE AS $$
    WITH coverage_versions AS (
        SELECT DISTINCT ON (c.coverage_id) c.*
        FROM warehouse.coverage c
        WHERE c._received_at <= known_at AND c.recorded_at <= known_at
        ORDER BY c.coverage_id, c.record_version DESC, c._received_at DESC
    ), election_versions AS (
        SELECT DISTINCT ON (e.election_id) e.*
        FROM warehouse.elections e
        WHERE e._received_at <= known_at AND e.recorded_at <= known_at
        ORDER BY e.election_id, e.record_version DESC, e._received_at DESC
    )
    SELECT c.coverage_id,c.employee_id,c.employer_id,
           CASE WHEN e.record_version>c.record_version THEN e.plan_id ELSE c.plan_id END,
           CASE WHEN e.record_version>c.record_version THEN e.tier ELSE c.tier END,
           greatest(c.effective_on,e.effective_on),c.expires_on,c.record_version,e.record_version,
           c._received_at,e._received_at
    FROM coverage_versions c
    JOIN election_versions e USING (election_id)
    LEFT JOIN history.employment_as_of(business_on,known_at) h ON h.employee_id=c.employee_id
    WHERE e.decision='elected'
      AND greatest(c.effective_on,e.effective_on)<=business_on
      AND (c.expires_on IS NULL OR c.expires_on>business_on)
      AND (h.event_type IS NULL OR h.event_type<>'termination')
$$;

CREATE OR REPLACE FUNCTION history.premiums_as_of(service_on date, known_at timestamptz)
RETURNS TABLE (
    coverage_id bigint, employer_id integer, employee_id bigint, plan_id bigint, carrier_id integer,
    tier text, rate_version integer, total_cents bigint, employer_cents bigint, employee_cents bigint
)
LANGUAGE sql STABLE AS $$
    SELECT c.coverage_id,c.employer_id,c.employee_id,c.plan_id,p.carrier_id,c.tier,
           r.record_version,r.total_cents,
           r.total_cents*r.employer_percent/100,
           r.total_cents-r.total_cents*r.employer_percent/100
    FROM history.coverage_as_of(service_on,known_at) c
    JOIN warehouse.plans p ON p.plan_id=c.plan_id
    JOIN LATERAL (
        SELECT current_rate.*
        FROM (
            SELECT DISTINCT ON (effective_on) *
            FROM warehouse.rates r0
            WHERE r0.plan_id=c.plan_id AND r0.tier=c.tier AND r0.effective_on<=service_on
              AND r0._received_at<=known_at AND r0.recorded_at<=known_at
            ORDER BY effective_on DESC,record_version DESC,_received_at DESC
        ) current_rate
        WHERE current_rate.expires_on IS NULL OR current_rate.expires_on>service_on
        ORDER BY current_rate.effective_on DESC LIMIT 1
    ) r ON true
    WHERE p.funding='insured' AND p._received_at<=known_at
      AND p.effective_on<=service_on AND (p.expires_on IS NULL OR p.expires_on>service_on)
$$;

CREATE OR REPLACE VIEW warehouse.carrier_monthly AS
SELECT employer_id, carrier_id, service_month, sum(amount_cents) AS billed_cents
FROM warehouse.carrier_lines GROUP BY employer_id, carrier_id, service_month;

CREATE OR REPLACE VIEW warehouse.carrier_header_residuals AS
SELECT employer_id, carrier_id, service_month, h.amount_cents AS header_cents, l.billed_cents,
       coalesce(h.amount_cents,0)-coalesce(l.billed_cents,0) AS residual_cents
FROM warehouse.carrier_invoices h FULL JOIN warehouse.carrier_monthly l
USING (employer_id,carrier_id,service_month);

CREATE OR REPLACE VIEW warehouse.admin_monthly AS
SELECT employer_id,service_month,fee_type,sum(amount_cents) AS fee_cents
FROM warehouse.billing_lines GROUP BY employer_id,service_month,fee_type;

CREATE OR REPLACE VIEW warehouse.payroll_monthly AS
SELECT employer_id,service_month,funding,installment,sum(deduction_cents) AS employee_cents,
       sum(contribution_cents) AS employer_cents
FROM warehouse.payroll_items GROUP BY employer_id,service_month,funding,installment;

CREATE OR REPLACE VIEW warehouse.financial_adjustments AS
SELECT 'carrier'::text AS source, employer_id, service_month, posting_month, reason, amount_cents
FROM warehouse.carrier_adjustments
UNION ALL
SELECT 'billing',employer_id,service_month,posting_month,reason,amount_cents FROM warehouse.billing_adjustments
UNION ALL
SELECT 'payroll',employer_id,service_month,posting_month,reason,amount_cents FROM warehouse.payroll_adjustments;

CREATE OR REPLACE VIEW audit.historical_issues AS
WITH latest_coverage AS (
    SELECT DISTINCT ON (coverage_id) c.* FROM warehouse.coverage c
    ORDER BY coverage_id, record_version DESC
), sequences AS (
    SELECT c.*, p.category, max(coalesce(c.expires_on,'infinity'::date)) OVER (
        PARTITION BY c.employee_id,p.category ORDER BY c.effective_on,c.coverage_id
        ROWS BETWEEN UNBOUNDED PRECEDING AND 1 PRECEDING
    ) AS prior_end
    FROM latest_coverage c JOIN warehouse.plans p USING (plan_id)
), rates_latest AS (
    SELECT DISTINCT ON (plan_id,tier,effective_on) r.*
    FROM warehouse.rates r ORDER BY plan_id,tier,effective_on,record_version DESC
), rate_sequences AS (
    SELECT r.*, lead(effective_on) OVER (PARTITION BY plan_id,tier ORDER BY effective_on) AS next_start
    FROM rates_latest r
)
SELECT 'coverage'::text AS dataset, c._record_id,c._checkpoint,c._file_id, issue.rule
FROM sequences c JOIN warehouse.employees e USING (employee_id)
JOIN warehouse.plans p USING (plan_id)
CROSS JOIN LATERAL (VALUES
    ('overlapping_coverage', c.prior_end>c.effective_on),
    ('invalid_interval', c.expires_on<=c.effective_on),
    ('employer_mismatch', c.employer_id<>e.employer_id OR c.employer_id<>p.employer_id),
    ('outside_employment', c.effective_on<e.eligibility_on OR c.expires_on>e.terminated_on),
    ('timestamp_order', c.event_at>c.recorded_at OR c.recorded_at>c.updated_at)
) issue(rule,violated)
WHERE issue.violated
UNION ALL
SELECT 'rates',r._record_id,r._checkpoint,r._file_id,issue.rule
FROM rate_sequences r
CROSS JOIN LATERAL (VALUES
    ('invalid_interval', r.expires_on<=r.effective_on),
    ('overlapping_rates', r.next_start IS NOT NULL AND (r.expires_on IS NULL OR r.expires_on>r.next_start))
) issue(rule,violated) WHERE issue.violated
UNION ALL
SELECT 'elections',e._record_id,e._checkpoint,e._file_id,'missing_prior_version'
FROM warehouse.elections e WHERE e.record_version>1 AND NOT EXISTS (
    SELECT 1 FROM warehouse.elections p WHERE p.election_id=e.election_id AND p.record_version=e.record_version-1
)
UNION ALL
SELECT 'coverage',c._record_id,c._checkpoint,c._file_id,'missing_prior_version'
FROM warehouse.coverage c WHERE c.record_version>1 AND NOT EXISTS (
    SELECT 1 FROM warehouse.coverage p WHERE p.coverage_id=c.coverage_id AND p.record_version=c.record_version-1
)
UNION ALL
SELECT 'rates',r._record_id,r._checkpoint,r._file_id,'missing_prior_version'
FROM warehouse.rates r WHERE r.record_version>1 AND NOT EXISTS (
    SELECT 1 FROM warehouse.rates p WHERE (p.plan_id,p.tier,p.effective_on,p.record_version)=
      (r.plan_id,r.tier,r.effective_on,r.record_version-1)
)
UNION ALL
SELECT 'carrier_lines',l._record_id,l._checkpoint,l._file_id,'carrier_plan_mismatch'
FROM warehouse.carrier_lines l JOIN warehouse.plans p USING (plan_id)
WHERE l.carrier_id IS DISTINCT FROM p.carrier_id
UNION ALL
SELECT 'employment_events',h._record_id,h._checkpoint,h._file_id,issue.rule
FROM warehouse.employment_events h JOIN warehouse.employees e USING(employee_id)
JOIN warehouse.organization o ON h.organization_id=o.organization_id
CROSS JOIN LATERAL (VALUES
    ('employer_mismatch',h.employer_id<>e.employer_id OR h.employer_id<>o.employer_id),
    ('event_before_employment',h.effective_on<e.hired_on),
    ('timestamp_order',h.event_at>h.recorded_at OR h.recorded_at>h.updated_at)
) issue(rule,violated) WHERE issue.violated
UNION ALL
SELECT 'plans',p._record_id,p._checkpoint,p._file_id,'carrier_category_mismatch'
FROM warehouse.plans p WHERE p.carrier_id IS NOT NULL AND NOT EXISTS (
    SELECT 1 FROM warehouse.carrier_categories c WHERE c.carrier_id=p.carrier_id AND c.category=p.category
)
UNION ALL
SELECT 'eligibility',e._record_id,e._checkpoint,e._file_id,'invalid_interval'
FROM warehouse.eligibility e WHERE e.expires_on<=e.effective_on
UNION ALL
SELECT 'dependent_coverage',d._record_id,d._checkpoint,d._file_id,'invalid_interval'
FROM warehouse.dependent_coverage d WHERE d.expires_on<=d.effective_on;
