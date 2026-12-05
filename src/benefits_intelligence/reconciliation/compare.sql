CREATE TEMP TABLE rule_scope ON COMMIT DROP AS
WITH required(rule,dataset) AS (
    SELECT 'CARRIER_PREMIUM', unnest(ARRAY['employers','employees','organization','plans','carriers','rates',
        'elections','coverage','employment_events','carrier_invoices','carrier_lines','carrier_adjustments'])
    UNION ALL SELECT 'CARRIER_HEADER',unnest(ARRAY['carrier_invoices','carrier_lines'])
    UNION ALL SELECT 'ADMIN_HEADER',unnest(ARRAY['billing_invoices','billing_lines'])
    UNION ALL SELECT p.rule, unnest(ARRAY['employers','employees','organization','plans','rates','elections',
        'coverage','employment_events','pay_periods','payroll_items','payroll_adjustments'])
      FROM (VALUES ('PAYROLL_EMPLOYEE'),('PAYROLL_EMPLOYER')) p(rule)
)
SELECT r.rule,bool_and(s.available) AS available,
       coalesce(array_agg(r.dataset ORDER BY r.dataset) FILTER (WHERE NOT s.available),ARRAY[]::text[]) AS missing
FROM required r JOIN input_scope s USING(dataset) GROUP BY r.rule;
ANALYZE rule_scope;

CREATE TEMP TABLE scoped_blockers ON COMMIT DROP AS
SELECT r.rule,b.employer_id,b.coverage_id,sum(b.records) AS records
FROM blockers b CROSS JOIN rule_scope r
WHERE CASE r.rule
    WHEN 'CARRIER_PREMIUM' THEN b.dataset IN ('employers','employees','organization','plans','carriers','rates',
        'elections','coverage','employment_events','carrier_invoices','carrier_lines','carrier_adjustments')
    WHEN 'CARRIER_HEADER' THEN b.dataset IN ('carrier_invoices','carrier_lines')
    WHEN 'ADMIN_HEADER' THEN b.dataset IN ('billing_invoices','billing_lines')
    ELSE b.dataset IN ('employers','employees','organization','plans','rates','elections','coverage',
        'employment_events','pay_periods','payroll_items','payroll_adjustments') END
GROUP BY 1,2,3;

CREATE TEMP TABLE employer_blockers ON COMMIT DROP AS
SELECT rule,employer_id,sum(records) AS records FROM scoped_blockers GROUP BY 1,2;
CREATE INDEX ON employer_blockers(rule,employer_id);
CREATE TEMP TABLE coverage_blockers ON COMMIT DROP AS
SELECT rule,coverage_id,sum(records) AS records
FROM scoped_blockers WHERE coverage_id IS NOT NULL GROUP BY 1,2;
CREATE INDEX ON coverage_blockers(rule,coverage_id);
ANALYZE employer_blockers;
ANALYZE coverage_blockers;

CREATE TEMP TABLE carrier_control ON COMMIT DROP AS
WITH lines AS (
    SELECT l.employer_id,l.carrier_id,sum(l.amount_cents) AS line_cents
    FROM warehouse.carrier_lines l CROSS JOIN context x
    WHERE l.service_month=x.service_month AND l._received_at<=x.known_at GROUP BY 1,2
), headers AS (
    SELECT h.employer_id,h.carrier_id,h.amount_cents AS header_cents,h._record_id
    FROM warehouse.carrier_invoices h CROSS JOIN context x
    WHERE h.service_month=x.service_month AND h._received_at<=x.known_at AND h.issued_at<=x.known_at
)
SELECT coalesce(h.employer_id,l.employer_id) AS employer_id,coalesce(h.carrier_id,l.carrier_id) AS carrier_id,
       h.header_cents,l.line_cents,h._record_id
FROM headers h FULL JOIN lines l USING(employer_id,carrier_id);
CREATE UNIQUE INDEX ON carrier_control(employer_id,carrier_id);
ANALYZE carrier_control;

CREATE TEMP TABLE evaluated ON COMMIT DROP AS
WITH revised AS (
    SELECT * FROM obligations WHERE label='revised'
), original AS (
    SELECT * FROM obligations WHERE label='original'
), carrier_lines AS (
    SELECT l.*,l._received_at<=x.original_known_at AS original_visible
    FROM warehouse.carrier_lines l CROSS JOIN context x
    WHERE l.service_month=x.service_month AND l._received_at<=x.known_at
), adjustments AS (
    SELECT a.coverage_id,a.employer_id,a.carrier_id,a.amount_cents,a._record_id
    FROM warehouse.carrier_adjustments a CROSS JOIN context x
    WHERE a.service_month=x.service_month AND a._received_at<=x.known_at AND a.posting_month<=x.known_at::date
), carrier_keys AS (
    SELECT coverage_id FROM revised WHERE funding='insured'
    UNION SELECT coverage_id FROM original WHERE funding='insured'
    UNION SELECT coverage_id FROM carrier_lines
    UNION SELECT coverage_id FROM adjustments
), carrier_joined AS (
    SELECT k.coverage_id,coalesce(r.employer_id,l.employer_id,a.employer_id,o.employer_id) AS employer_id,
           coalesce(r.carrier_id,l.carrier_id,a.carrier_id,o.carrier_id) AS carrier_id,
           r.coverage_id IS NOT NULL AS has_expected,r.total_cents AS expected,l.amount_cents AS line_cents,
           a.amount_cents AS adjustment,o.total_cents AS original_expected,
           CASE WHEN l.original_visible THEN l.amount_cents END AS original_observed,
           l.coverage_id IS NOT NULL AS has_line,
           coalesce(r.employee_id,l.employee_id,o.employee_id) AS employee_id,
           coalesce(r.plan_id,l.plan_id,o.plan_id) AS plan_id,
           r.tier AS expected_tier,l.tier AS billed_tier,o.tier AS original_tier,
           r.rate_record_id,l._record_id AS line_record_id,a._record_id AS adjustment_record_id,
           (r.coverage_id IS NOT NULL AND l.coverage_id IS NOT NULL AND
             (r.carrier_id IS DISTINCT FROM l.carrier_id OR r.employer_id<>l.employer_id
              OR r.employee_id<>l.employee_id OR (r.plan_id<>l.plan_id AND (o.plan_id IS NULL OR r.plan_id=o.plan_id))))
           OR (a.coverage_id IS NOT NULL AND
               (a.employer_id IS DISTINCT FROM coalesce(r.employer_id,l.employer_id,o.employer_id,a.employer_id)
               OR a.carrier_id IS DISTINCT FROM coalesce(r.carrier_id,l.carrier_id,o.carrier_id,a.carrier_id))) AS conflict
    FROM carrier_keys k LEFT JOIN revised r USING(coverage_id) LEFT JOIN original o USING(coverage_id)
    LEFT JOIN carrier_lines l USING(coverage_id) LEFT JOIN adjustments a USING(coverage_id)
), carrier_gated AS (
    SELECT j.*,q.available AND b.employer_id IS NULL AND g.rule IS NULL
               AND ctl.header_cents=coalesce(ctl.line_cents,0) AS sufficient,
           cb.coverage_id IS NOT NULL AS unresolved,q.missing
    FROM carrier_joined j JOIN rule_scope q ON q.rule='CARRIER_PREMIUM'
    LEFT JOIN carrier_control ctl USING(employer_id,carrier_id)
    LEFT JOIN employer_blockers b ON b.rule=q.rule AND b.employer_id=j.employer_id
    LEFT JOIN employer_blockers g ON g.rule=q.rule AND g.employer_id IS NULL
    LEFT JOIN coverage_blockers cb ON cb.rule=q.rule AND cb.coverage_id=j.coverage_id
), payroll AS (
    SELECT p.coverage_id,min(p.employer_id) AS employer_id,
           min(p.plan_id) AS plan_id,min(p.employee_id) AS employee_id,
           sum(p.deduction_cents) AS deductions,sum(p.contribution_cents) AS contributions,
           count(DISTINCT p.installment) AS installments,
           count(DISTINCT (p.employer_id,p.employee_id,p.plan_id,p.funding))>1
             OR count(*) FILTER (WHERE cal.installment IS NULL)>0 AS conflict,
           min(p.funding) AS funding
    FROM warehouse.payroll_items p CROSS JOIN context x
    LEFT JOIN warehouse.pay_periods cal ON (p.employer_id,p.service_month,p.installment)=
      (cal.employer_id,cal.service_month,cal.installment) AND cal._received_at<=x.known_at
    WHERE p.service_month=x.service_month AND p._received_at<=x.known_at GROUP BY 1
), calendar AS (
    SELECT c.employer_id,count(DISTINCT c.installment) FILTER (WHERE c.installment IN (1,2)) AS installments
    FROM warehouse.pay_periods c CROSS JOIN context x
    WHERE c.service_month=x.service_month AND c._received_at<=x.known_at GROUP BY 1
), reversals AS (
    SELECT a.coverage_id,a.amount_cents,a._record_id FROM warehouse.payroll_adjustments a CROSS JOIN context x
    WHERE a.service_month=x.service_month AND a._received_at<=x.known_at AND a.posting_month<=x.known_at::date
      AND a.reason='deduction_reversal'
), payroll_keys AS (
    SELECT coverage_id FROM revised UNION SELECT coverage_id FROM payroll
), administration_lines AS (
    SELECT l.employer_id,sum(l.amount_cents) AS line_cents
    FROM warehouse.billing_lines l CROSS JOIN context x
    WHERE l.service_month=x.service_month AND l._received_at<=x.known_at GROUP BY 1
), administration_headers AS (
    SELECT h.employer_id,h.amount_cents AS header_cents,h._record_id
    FROM warehouse.billing_invoices h CROSS JOIN context x
    WHERE h.service_month=x.service_month AND h.issued_at<=x.known_at AND h._received_at<=x.known_at
), raw_signals AS (
    SELECT 'CARRIER_PREMIUM'::text AS rule,c.coverage_id AS business_key,c.employer_id,c.carrier_id,
           CASE WHEN NOT c.has_expected AND c.sufficient THEN 0 ELSE c.expected END AS expected_cents,
           CASE WHEN c.has_line THEN c.line_cents+coalesce(c.adjustment,0)
                WHEN c.sufficient THEN coalesce(c.adjustment,0) END AS observed_cents,
           c.original_expected AS original_expected_cents,c.original_observed AS original_observed_cents,
           c.adjustment AS adjustment_cents,true AS applicable,c.sufficient,c.unresolved,c.conflict,
           (c.expected_tier IS DISTINCT FROM c.billed_tier AND c.has_line AND c.has_expected
              AND c.expected_tier IS NOT NULL AND c.billed_tier IS NOT NULL
              AND (c.original_tier IS NULL OR c.original_tier IS DISTINCT FROM c.billed_tier)) AS nonmoney_defect,
           CASE WHEN c.expected_tier IS DISTINCT FROM c.billed_tier AND c.has_line AND c.has_expected
                     AND (c.original_tier IS NULL OR c.original_tier IS DISTINCT FROM c.billed_tier) THEN 'tier_mismatch'
                WHEN c.has_expected AND c.expected IS NULL THEN 'missing_rate'
                WHEN NOT c.has_line AND c.has_expected THEN 'missing_carrier_charge'
                WHEN NOT c.has_expected AND c.has_line AND c.original_expected IS NOT NULL THEN 'coverage_ended_or_waived'
                WHEN NOT c.has_expected AND c.has_line THEN 'unexpected_carrier_charge'
                WHEN c.original_expected IS DISTINCT FROM c.expected AND c.original_expected IS NOT NULL THEN 'corrected_obligation'
                ELSE 'carrier_premium_amount' END AS reason,
           c.missing,jsonb_strip_nulls(jsonb_build_object('employee_id',c.employee_id,'plan_id',c.plan_id,
              'expected_tier',c.expected_tier,'billed_tier',c.billed_tier,'original_tier',c.original_tier,
              'rate_record_id',c.rate_record_id,'invoice_line_record_id',c.line_record_id,
              'adjustment_record_id',c.adjustment_record_id)) AS evidence
    FROM carrier_gated c
    UNION ALL
    SELECT 'CARRIER_HEADER',c.employer_id::bigint*4294967296+c.carrier_id::bigint,c.employer_id,c.carrier_id,c.line_cents,c.header_cents,
           NULL,NULL,NULL,true,q.available AND b.employer_id IS NULL AND g.rule IS NULL,false,false,false,
           'carrier_header_control',q.missing,jsonb_build_object('header_record_id',c._record_id)
    FROM carrier_control c JOIN rule_scope q ON q.rule='CARRIER_HEADER'
    LEFT JOIN employer_blockers b ON b.rule=q.rule AND b.employer_id=c.employer_id
    LEFT JOIN employer_blockers g ON g.rule=q.rule AND g.employer_id IS NULL
    UNION ALL
    SELECT 'ADMIN_HEADER',coalesce(h.employer_id,l.employer_id),coalesce(h.employer_id,l.employer_id),NULL,
           l.line_cents,h.header_cents,NULL,NULL,NULL,true,
           q.available AND b.employer_id IS NULL AND g.rule IS NULL,false,false,false,
           'administration_header_control',q.missing,jsonb_build_object('header_record_id',h._record_id)
    FROM (administration_headers h FULL JOIN administration_lines l USING(employer_id))
    JOIN rule_scope q ON q.rule='ADMIN_HEADER'
    LEFT JOIN employer_blockers b ON b.rule=q.rule AND b.employer_id=coalesce(h.employer_id,l.employer_id)
    LEFT JOIN employer_blockers g ON g.rule=q.rule AND g.employer_id IS NULL
    UNION ALL
    SELECT p.rule,k.coverage_id,coalesce(r.employer_id,y.employer_id),NULL,
           CASE WHEN r.coverage_id IS NULL AND q.available AND b.employer_id IS NULL AND g.rule IS NULL
                     AND cal.installments=2 THEN 0
                WHEN p.rule='PAYROLL_EMPLOYEE' THEN r.employee_cents ELSE r.employer_cents END,
           CASE WHEN y.coverage_id IS NULL AND q.available AND b.employer_id IS NULL AND g.rule IS NULL
                    AND cb.coverage_id IS NULL AND cal.installments=2
                THEN CASE WHEN p.rule='PAYROLL_EMPLOYEE' THEN coalesce(v.amount_cents,0) ELSE 0 END
                WHEN p.rule='PAYROLL_EMPLOYEE' THEN y.deductions+coalesce(v.amount_cents,0) ELSE y.contributions END,
           CASE WHEN p.rule='PAYROLL_EMPLOYEE' THEN o.employee_cents ELSE o.employer_cents END,NULL,
           CASE WHEN p.rule='PAYROLL_EMPLOYEE' THEN v.amount_cents END,
           coalesce(r.funding,y.funding)='insured',
           q.available AND b.employer_id IS NULL AND g.rule IS NULL AND cal.installments=2,
           cb.coverage_id IS NOT NULL,
           coalesce(y.conflict,false) OR (r.coverage_id IS NOT NULL AND y.coverage_id IS NOT NULL
             AND (r.employer_id<>y.employer_id OR r.employee_id<>y.employee_id OR r.funding<>y.funding
                  OR (r.plan_id<>y.plan_id AND (o.plan_id IS NULL OR r.plan_id=o.plan_id)))),
           false,
           CASE WHEN y.installments IS NULL THEN 'payroll_detail_missing'
                WHEN y.installments<>2 THEN 'incomplete_installments'
                WHEN p.rule='PAYROLL_EMPLOYEE' THEN 'employee_deduction_amount' ELSE 'employer_contribution_amount' END,
           q.missing,jsonb_strip_nulls(jsonb_build_object('employee_id',coalesce(r.employee_id,y.employee_id),
                'plan_id',coalesce(r.plan_id,y.plan_id),'observed_installments',y.installments,
                'rate_record_id',r.rate_record_id,'adjustment_record_id',v._record_id))
    FROM payroll_keys k LEFT JOIN revised r USING(coverage_id) LEFT JOIN original o USING(coverage_id)
    LEFT JOIN payroll y USING(coverage_id) LEFT JOIN reversals v USING(coverage_id)
    LEFT JOIN calendar cal ON cal.employer_id=coalesce(r.employer_id,y.employer_id)
    CROSS JOIN (VALUES ('PAYROLL_EMPLOYEE'),('PAYROLL_EMPLOYER')) p(rule)
    JOIN rule_scope q ON q.rule=p.rule
    LEFT JOIN employer_blockers b ON b.rule=q.rule AND b.employer_id=coalesce(r.employer_id,y.employer_id)
    LEFT JOIN employer_blockers g ON g.rule=q.rule AND g.employer_id IS NULL
    LEFT JOIN coverage_blockers cb ON cb.rule=q.rule AND cb.coverage_id=k.coverage_id
), placeholders AS (
    -- Unavailable comparisons are explicit at the employer-month grain if both sides lack detail.
    SELECT q.rule,-e.employer_id::bigint AS business_key,e.employer_id,NULL::bigint AS carrier_id,
           NULL::numeric AS expected_cents,NULL::numeric AS observed_cents,NULL::numeric AS original_expected_cents,
           NULL::numeric AS original_observed_cents,NULL::numeric AS adjustment_cents,true AS applicable,
           false AS sufficient,false AS unresolved,false AS conflict,false AS nonmoney_defect,
           'no_comparable_detail' AS reason,q.missing,'{"scope":"employer_placeholder"}'::jsonb AS evidence
    FROM warehouse.employers e CROSS JOIN context x CROSS JOIN rule_scope q
    WHERE e.onboarded_on<=x.service_month AND e._received_at<=x.known_at
      AND NOT EXISTS (SELECT 1 FROM raw_signals s WHERE s.rule=q.rule AND s.employer_id=e.employer_id)
), signals AS (
    SELECT * FROM raw_signals UNION ALL SELECT * FROM placeholders
)
SELECT s.*,x.service_month,
       md5(s.rule||':'||to_char(x.service_month,'YYYY-MM-DD')||':'||s.business_key::text) AS exception_id,
       reconciliation.classify(s.applicable,s.conflict,s.unresolved,s.sufficient,
           s.expected_cents,s.observed_cents,s.nonmoney_defect,x.tolerance_cents) AS outcome,
       CASE WHEN s.applicable AND NOT s.conflict THEN s.observed_cents-s.expected_cents END AS signed_cents
FROM signals s CROSS JOIN context x
WHERE s.rule=ANY(x.rules);
CREATE UNIQUE INDEX ON evaluated(exception_id);
ANALYZE evaluated;
