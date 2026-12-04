-- Each statement returns the number of violations.
-- employment lifecycle
SELECT count(*) FROM employees
WHERE eligibility_on<hired_on OR terminated_on<=hired_on
   OR (status='terminated')<>(terminated_on IS NOT NULL)
   OR currently_eligible<>(terminated_on IS NULL);

-- employee employer and organization
SELECT count(*) FROM employees e JOIN organization o USING(organization_id)
WHERE e.employer_id<>o.employer_id;

-- employment event sequence
SELECT count(*) FROM employment_events x JOIN employees e USING(employee_id)
JOIN organization o ON o.organization_id=x.organization_id
WHERE x.employer_id<>e.employer_id OR x.employer_id<>o.employer_id OR x.effective_on<e.hired_on
   OR (x.event_type='hire' AND x.effective_on<>e.hired_on)
   OR (x.event_type='termination' AND x.effective_on IS DISTINCT FROM e.terminated_on)
   OR (x.event_type='eligible' AND x.effective_on<>e.eligibility_on)
   OR (x.event_type<>'termination' AND x.effective_on>=e.terminated_on);

-- election relationships and timestamps
SELECT count(*) FROM elections x JOIN employees e USING(employee_id) JOIN plans p USING(plan_id)
WHERE x.employer_id<>e.employer_id OR x.employer_id<>p.employer_id OR x.category<>p.category
   OR x.effective_on<e.eligibility_on OR x.effective_on>=e.terminated_on
   OR x.effective_on<p.effective_on OR x.effective_on>=p.expires_on
   OR (x.decision='waived')<>(x.tier IS NULL)
   OR (x.tier='family' AND p.category_id>3)
   OR x.event_at::DATE<>x.effective_on OR x.event_at>x.recorded_at
   OR x.updated_at<x.recorded_at;

-- employee coverage bounds
SELECT count(*) FROM coverage c JOIN elections x USING(election_id)
JOIN employees e ON e.employee_id=c.employee_id JOIN plans p ON c.plan_id=p.plan_id
WHERE c.employee_id<>x.employee_id OR c.employer_id<>e.employer_id OR c.employer_id<>p.employer_id
   OR c.plan_id<>x.plan_id OR c.tier IS DISTINCT FROM x.tier OR c.effective_on<>x.effective_on
   OR x.decision<>'elected' OR c.expires_on<=c.effective_on OR c.expires_on>e.terminated_on
   OR c.expires_on>p.expires_on;

-- no coverage overlaps for an employee and category
SELECT count(*) FROM (
 SELECT c.expires_on,lead(c.effective_on) OVER(
    PARTITION BY c.employee_id,p.category ORDER BY c.effective_on
 ) AS next_start FROM coverage c JOIN plans p USING(plan_id)
) WHERE expires_on>next_start;

-- dependent coverage bounds
SELECT count(*) FROM dependent_coverage x JOIN dependents d USING(dependent_id)
JOIN coverage c USING(coverage_id)
WHERE d.employee_id<>c.employee_id OR c.tier<>'family'
   OR x.effective_on<>greatest(c.effective_on,d.effective_on)
   OR x.expires_on<>least(c.expires_on,d.expires_on) OR x.expires_on<=x.effective_on;

-- family coverage has eligible dependents
SELECT count(*) FROM coverage c
WHERE c.tier='family' AND NOT EXISTS (
 SELECT 1 FROM dependent_coverage d WHERE d.coverage_id=c.coverage_id AND d.effective_on=c.effective_on
);

-- hsa medical dependency
SELECT count(*) FROM coverage c JOIN plans p USING(plan_id)
WHERE p.category='hsa' AND NOT EXISTS (
 SELECT 1 FROM coverage med JOIN plans mp USING(plan_id) WHERE med.employee_id=c.employee_id
   AND mp.category='medical' AND mp.option_number=2
   AND med.effective_on<=c.effective_on AND med.expires_on>=c.expires_on
);

-- rate history and version ordering
SELECT count(*) FROM rates r
LEFT JOIN rates prior ON prior.plan_id=r.plan_id AND prior.tier=r.tier
 AND prior.effective_on=r.effective_on AND prior.record_version=r.record_version-1
WHERE r.expires_on<=r.effective_on OR r.total_cents<0 OR r.employer_percent NOT BETWEEN 0 AND 100
   OR (r.record_version>1 AND (prior.plan_id IS NULL OR r.recorded_at<=prior.recorded_at))
   OR r.recorded_at<r.effective_on;

-- scheduled monthly coverage obligations
SELECT abs(
    (SELECT coalesce(sum(date_diff('month',effective_on,expires_on)),0) FROM coverage)
    -(SELECT count(*) FROM obligations)
);

-- obligation rates, dates and financial shares
-- scope: service_month
WITH rate AS (
 SELECT * FROM rates QUALIFY row_number() OVER (
  PARTITION BY plan_id,tier,effective_on ORDER BY record_version DESC)=1
)
SELECT count(*) FROM obligations o JOIN coverage c USING(coverage_id)
JOIN plans p ON p.plan_id=o.plan_id
LEFT JOIN rate r ON r.plan_id=o.plan_id AND r.tier=o.tier
  AND o.service_month>=r.effective_on AND o.service_month<r.expires_on
WHERE r.plan_id IS NULL OR o.service_month<c.effective_on OR o.service_month>=c.expires_on
   OR day(o.service_month)<>1 OR o.funding<>p.funding OR o.carrier_id IS DISTINCT FROM p.carrier_id
   OR o.employee_id<>c.employee_id OR o.employer_id<>c.employer_id OR o.plan_id<>c.plan_id OR o.tier<>c.tier
   OR o.total_cents<>r.total_cents OR o.employer_cents<>r.total_cents*r.employer_percent//100
   OR o.employee_cents<>o.total_cents-o.employer_cents;

-- base carrier invoices and subsequent adjustments
-- scope: service_month
WITH adjustment AS (
 SELECT coverage_id,service_month,sum(amount_cents) AS amount FROM carrier_adjustments GROUP BY ALL
)
SELECT count(*) FROM obligations o FULL JOIN carrier_lines l USING(coverage_id,service_month)
LEFT JOIN adjustment a USING(coverage_id,service_month)
WHERE (o.funding='insured' OR l.coverage_id IS NOT NULL)
 AND (o.coverage_id IS NULL OR l.coverage_id IS NULL OR o.funding<>'insured'
  OR o.carrier_id<>l.carrier_id OR o.employer_id<>l.employer_id
  OR o.total_cents<>l.amount_cents+coalesce(a.amount,0));

-- carrier invoice headers
-- scope: service_month
WITH lines AS (
 SELECT employer_id,carrier_id,service_month,sum(amount_cents) AS amount FROM carrier_lines GROUP BY ALL
)
SELECT count(*) FROM carrier_invoices i FULL JOIN lines l USING(employer_id,carrier_id,service_month)
WHERE i.amount_cents IS DISTINCT FROM l.amount;

-- administrator invoice headers
-- scope: service_month
WITH lines AS (
 SELECT employer_id,service_month,sum(amount_cents) AS amount FROM billing_lines GROUP BY ALL
)
SELECT count(*) FROM billing_invoices i FULL JOIN lines l USING(employer_id,service_month)
WHERE i.amount_cents IS DISTINCT FROM l.amount;

-- payroll schedule and installments
-- scope: service_month
SELECT count(*) FROM payroll_items p LEFT JOIN pay_periods pp USING(employer_id,service_month,installment)
LEFT JOIN obligations o USING(coverage_id,service_month)
WHERE pp.installment IS NULL OR o.coverage_id IS NULL OR o.employee_id<>p.employee_id
 OR o.employer_id<>p.employer_id OR o.plan_id<>p.plan_id OR o.funding<>p.funding
 OR p.deduction_cents<>CASE WHEN p.installment=1 THEN o.employee_cents//2
    ELSE o.employee_cents-o.employee_cents//2 END
 OR p.contribution_cents<>CASE WHEN p.installment=1 THEN o.employer_cents//2
    ELSE o.employer_cents-o.employer_cents//2 END;

-- payroll monthly reconciliation
-- scope: service_month
WITH payroll AS (
 SELECT coverage_id,service_month,count(*) AS installments,sum(deduction_cents) AS employee,
        sum(contribution_cents) AS employer FROM payroll_items GROUP BY ALL
)
SELECT count(*) FROM obligations o FULL JOIN payroll p USING(coverage_id,service_month)
WHERE p.installments IS DISTINCT FROM 2 OR o.employee_cents IS DISTINCT FROM p.employee
 OR o.employer_cents IS DISTINCT FROM p.employer;

-- adjustment posting chronology
SELECT (SELECT count(*) FROM carrier_adjustments WHERE posting_month<=service_month)
 + (SELECT count(*) FROM billing_adjustments WHERE posting_month<=service_month OR amount_cents>=0)
 + (SELECT count(*) FROM payroll_adjustments WHERE posting_month<=service_month OR amount_cents>=0);

-- operations case chronology
SELECT count(*) FROM cases WHERE resolved_at<created_at OR (status='resolved')<>(resolved_at IS NOT NULL);

-- rate schedule boundaries
WITH base AS (
 SELECT *,lead(effective_on) OVER(PARTITION BY plan_id,tier ORDER BY effective_on) AS next_start
 FROM rates WHERE record_version=1
)
SELECT count(*) FROM base r JOIN plans p USING(plan_id)
WHERE (next_start IS NOT NULL AND next_start<>r.expires_on)
   OR r.effective_on<p.effective_on OR r.expires_on>p.expires_on
   OR (next_start IS NULL AND r.expires_on<>p.expires_on)
   OR r.plan_year<>year(r.effective_on);

-- employer attribute intervals
SELECT count(*) FROM (
 SELECT *,lead(effective_on) OVER(PARTITION BY employer_id ORDER BY record_version) AS next_start
 FROM employer_history
) WHERE expires_on IS DISTINCT FROM next_start OR effective_on>=expires_on OR recorded_at<effective_on;

-- benefit funding and carrier compatibility
SELECT count(*) FROM plans p
WHERE (p.funding='account')<>(p.carrier_id IS NULL)
  OR (p.carrier_id IS NOT NULL AND NOT EXISTS (
      SELECT 1 FROM carrier_categories c WHERE c.carrier_id=p.carrier_id AND c.category=p.category
  ));

-- administrative fee amounts
-- scope: service_month
WITH enrolled AS (
 SELECT o.employer_id,o.employee_id,o.service_month,
        count(*) FILTER (WHERE o.funding='account') AS accounts
 FROM obligations o GROUP BY ALL
), fees AS (
 SELECT employer_id,employee_id,service_month,
        sum(amount_cents) FILTER (WHERE fee_type='administration') AS admin,
        sum(amount_cents) FILTER (WHERE fee_type='account_plan') AS account
 FROM billing_lines GROUP BY ALL
)
SELECT count(*) FROM enrolled e FULL JOIN fees f USING(employer_id,employee_id,service_month)
LEFT JOIN arrangements a ON a.employer_id=coalesce(e.employer_id,f.employer_id)
WHERE e.employee_id IS NULL OR f.employee_id IS NULL OR f.admin IS DISTINCT FROM a.monthly_admin_cents
   OR coalesce(f.account,0)<>e.accounts*a.monthly_account_plan_cents;

-- recorded historical rate versions preserve their billing interval
SELECT count(*) FROM rates corrected JOIN rates original
 ON corrected.plan_id=original.plan_id AND corrected.tier=original.tier
 AND corrected.effective_on=original.effective_on AND original.record_version=1
WHERE corrected.record_version>1 AND (corrected.expires_on<>original.expires_on
 OR corrected.plan_year<>original.plan_year OR corrected.recorded_at<=original.recorded_at);
