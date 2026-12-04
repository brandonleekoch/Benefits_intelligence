-- 1. Employees by employer.
SELECT e.employer_id, e.employer_name, count(w.employee_id) AS employees
FROM employers e LEFT JOIN employees w USING (employer_id)
GROUP BY e.employer_id, e.employer_name ORDER BY e.employer_id;

-- 2. Employees without an employer.
SELECT w.employee_id, w.employer_id
FROM employees w ANTI JOIN employers e USING (employer_id);

-- 3. Elected benefits by category.
SELECT category, count(*) AS elections
FROM elections WHERE decision='elected' GROUP BY category ORDER BY category;

-- 4. Monthly insured obligations.
SELECT service_month, sum(total_cents) AS premium_cents
FROM obligations WHERE funding='insured' GROUP BY service_month ORDER BY service_month;

-- 5. Repeated source invoice line keys.
SELECT coverage_id, service_month, count(*) AS rows
FROM raw_carrier_lines GROUP BY coverage_id, service_month HAVING count(*)>1;

-- 6. Effective time and later knowledge.
SELECT plan_id,tier,effective_on,recorded_at,record_version,
       date_diff('day',effective_on,recorded_at) AS lag_days
FROM rates WHERE recorded_at::DATE>effective_on
ORDER BY recorded_at,plan_id,tier LIMIT 12;

-- 7. Missing deliveries.
SELECT file_id, dataset, expected_reporting_period
FROM expected_files ANTI JOIN observed_files USING (file_id)
ORDER BY file_id;

-- 8. Aggregate payroll and carrier data to coverage-month before joining.
WITH payroll AS (
 SELECT coverage_id,service_month,sum(deduction_cents) AS employee_cents,
        sum(contribution_cents) AS employer_cents
 FROM payroll_items GROUP BY coverage_id,service_month
)
SELECT l.service_month,sum(l.amount_cents) AS base_carrier_cents,
       sum(p.employee_cents) AS employee_cents,sum(p.employer_cents) AS employer_cents
FROM carrier_lines l JOIN payroll p USING (coverage_id,service_month)
JOIN coverage c USING (coverage_id)
GROUP BY l.service_month ORDER BY l.service_month;
