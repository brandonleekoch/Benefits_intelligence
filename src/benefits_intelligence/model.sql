CREATE TABLE months AS
SELECT i::INTEGER AS month_id, ($start + i * INTERVAL '1 month')::DATE AS service_month,
       ($start + (i+1) * INTERVAL '1 month')::DATE AS next_month
FROM range($months) AS t(i);

CREATE TABLE employers AS
SELECT i::INTEGER AS employer_id, 'Fictional Employer ' || i AS employer_name,
       ['Manufacturing','Education','Technology','Logistics'][1+i%4] AS industry,
       ['Midwest','South','West','Northeast'][1+i%4] AS region,
       ['small','medium','large'][1+i%3] AS size_band,
       ($start - (1+i%24) * INTERVAL '1 month')::DATE AS onboarded_on,
       'active' AS status, 1::INTEGER AS plan_year_start_month,
       'monthly' AS billing_frequency, 'carrier_direct' AS billing_arrangement,
       'per_enrolled_employee' AS administrative_fee_arrangement
FROM range(1,$employers+1) AS t(i);

CREATE TABLE organization AS
SELECT employer_id*10+j AS organization_id, employer_id, 'Unit ' || j AS business_unit,
       'Department ' || j AS department, region || ' Site ' || j AS employment_location,
       'CC-' || employer_id || '-' || j AS cost_center, 'BL-' || region AS billing_location,
       CASE WHEN j=3 THEN 'part_time' ELSE 'full_time' END AS classification
FROM employers CROSS JOIN range(1,4) AS t(j);

CREATE TABLE employer_history AS
SELECT employer_id, 1::INTEGER AS record_version, onboarded_on AS effective_on,
       CASE WHEN employer_id%4=0 AND $months>2 THEN ($start+INTERVAL '2 months')::DATE END AS expires_on,
       region, onboarded_on::TIMESTAMP AS recorded_at
FROM employers
UNION ALL
SELECT employer_id, 2, ($start+INTERVAL '2 months')::DATE, NULL, 'Multi-region',
       $start+INTERVAL '2 months 1 day'
FROM employers WHERE employer_id%4=0 AND $months>2;

CREATE TABLE employee_draws AS
SELECT i AS employee_id, (1+(i-1)%$employers)::INTEGER AS employer_id,
       hash(i,$seed)::UBIGINT AS draw
FROM range(1,$employees+1) AS t(i);

CREATE TABLE employees AS
WITH lifecycle AS (
  SELECT *, CASE WHEN draw%5=0 THEN (draw//13%$months)::INTEGER ELSE 0 END AS hire_month
  FROM employee_draws
), dates AS (
  SELECT *, CASE WHEN draw//101%5=0 AND hire_month+1<$months
                 THEN hire_month+1+(draw//401%($months-hire_month-1))::INTEGER END AS term_month
  FROM lifecycle
)
SELECT employee_id, employer_id, 'W-' || employee_id AS employer_employee_id,
       CASE WHEN draw%5=0 THEN ($start+hire_month*INTERVAL '1 month')::DATE
            ELSE ($start-(1+draw%48)::BIGINT*INTERVAL '1 month')::DATE END AS hired_on,
       ($start+term_month*INTERVAL '1 month')::DATE AS terminated_on,
       CASE WHEN term_month IS NULL THEN 'active' ELSE 'terminated' END AS status,
       employer_id*10+CASE WHEN draw//51%8=0 THEN 3 ELSE 1 END AS organization_id,
       (3200000+draw//17%11500000)::BIGINT AS annual_compensation_cents,
       ['18-29','30-44','45-59','60+'][(1+draw//7%4)::BIGINT] AS age_band,
       ($start+(hire_month+CASE WHEN draw%5=0 THEN 1 ELSE 0 END)*INTERVAL '1 month')::DATE AS eligibility_on,
       term_month IS NULL AS currently_eligible
FROM dates;

CREATE TABLE employment_events AS
WITH events AS (
 SELECT employee_id, employer_id, organization_id, hired_on AS effective_on, 'hire' AS event_type, 1 AS ordinal FROM employees
 UNION ALL
 SELECT employee_id, employer_id, organization_id, eligibility_on, 'eligible', 2 FROM employees
 WHERE (terminated_on IS NULL OR terminated_on>eligibility_on) AND eligibility_on<($start+$months*INTERVAL '1 month')
 UNION ALL
 SELECT employee_id, employer_id, organization_id, terminated_on, 'termination', 3 FROM employees WHERE terminated_on IS NOT NULL
 UNION ALL
 SELECT e.employee_id, e.employer_id, e.employer_id*10+2, m.service_month,
        CASE WHEN e.organization_id%10=3 THEN 'classification_change' ELSE 'transfer' END, 4
 FROM employees e JOIN months m ON m.month_id=3
 WHERE e.employee_id%19=0 AND e.eligibility_on<m.service_month
   AND (e.terminated_on IS NULL OR e.terminated_on>m.service_month)
)
SELECT employee_id*10+ordinal AS employment_event_id, employee_id, employer_id, organization_id, effective_on, event_type,
       effective_on::TIMESTAMP AS event_at, effective_on+INTERVAL '1 day' AS recorded_at,
       effective_on+INTERVAL '1 day 1 hour' AS updated_at, 1 AS record_version
FROM events;

CREATE TABLE dependents AS
SELECT e.employee_id*10+j AS dependent_id, e.employee_id,
       CASE WHEN j=1 THEN 'spouse' ELSE 'child' END AS relationship,
       CASE WHEN j=1 THEN '30-44' ELSE '0-17' END AS age_band,
       CASE WHEN j=2 AND e.employee_id%8=0 THEN (e.eligibility_on+INTERVAL '2 months')::DATE
            ELSE e.eligibility_on END AS effective_on,
       CASE WHEN j=2 AND e.employee_id%8=1 THEN least(e.terminated_on,(e.eligibility_on+INTERVAL '3 months')::DATE)
            ELSE e.terminated_on END AS expires_on
FROM employees e JOIN employee_draws d USING(employee_id)
CROSS JOIN range(1,3) AS t(j)
WHERE d.draw//113%10<5 AND (j=1 OR d.draw//311%10<6)
 AND (e.terminated_on IS NULL OR e.terminated_on>
      e.eligibility_on+CASE WHEN j=2 AND e.employee_id%8=0 THEN INTERVAL '2 months' ELSE INTERVAL '0 months' END)
 AND e.eligibility_on+CASE WHEN j=2 AND e.employee_id%8=0 THEN INTERVAL '2 months' ELSE INTERVAL '0 months' END
     < ($start+$months*INTERVAL '1 month');

CREATE TABLE carriers AS
SELECT i::INTEGER AS carrier_id, 'Fictional Carrier ' || i AS carrier_name,
       'active' AS status, 'monthly_in_arrears' AS billing_arrangement
FROM range(1,$carriers+1) AS t(i);

CREATE TEMP TABLE categories AS
SELECT * FROM (VALUES
 (1,'medical','insured',56000,80),(2,'dental','insured',4800,60),
 (3,'vision','insured',1800,50),(4,'basic_life','insured',950,100),
 (5,'supplemental_life','insured',1500,0),(6,'short_term_disability','insured',2450,65),
 (7,'long_term_disability','insured',2050,75),(8,'fsa','account',8500,0),
 (9,'hsa','account',12500,25)
) t(category_id,category,funding,base_cents,employer_percent);

CREATE TABLE plans AS
SELECT e.employer_id*100+c.category_id*2+v AS plan_id, e.employer_id,
       CASE WHEN c.funding='insured' THEN (1+(e.employer_id+c.category_id+v)%$carriers)::INTEGER END AS carrier_id,
       c.category_id,c.category,c.funding, v::INTEGER AS option_number,
       CASE WHEN c.category_id=9 THEN 'eligible_medical_option_2' ELSE 'benefit_eligible' END AS eligibility_rule,
       $start::DATE AS effective_on, ($start+$months*INTERVAL '1 month')::DATE AS expires_on
FROM employers e CROSS JOIN categories c CROSS JOIN range(1,3) t(v)
WHERE v=1 OR c.category_id=1;

CREATE TABLE carrier_categories AS
SELECT DISTINCT carrier_id, category FROM plans WHERE carrier_id IS NOT NULL;

CREATE TABLE rates AS
WITH boundaries AS (
 SELECT *, lead(service_month,1,($start+$months*INTERVAL '1 month')::DATE) OVER(ORDER BY service_month) AS expires_on
 FROM months WHERE month_id=0 OR month(service_month) IN (1,7)
), schedule AS (
 SELECT p.plan_id, t.tier, b.service_month AS effective_on, b.expires_on,
        year(b.service_month) AS plan_year,
        (c.base_cents*t.multiplier//100 + CASE WHEN p.funding='insured'
           THEN p.employer_id%17*17+b.month_id*13-p.option_number*37 ELSE 0 END)::BIGINT AS total_cents,
        c.employer_percent, b.month_id
 FROM plans p JOIN categories c USING(category_id) CROSS JOIN boundaries b
 CROSS JOIN (VALUES ('employee',100),('family',225)) t(tier,multiplier)
 WHERE t.tier='employee' OR p.category_id<=3
)
SELECT plan_id,tier,effective_on,expires_on,plan_year,total_cents,employer_percent,
       effective_on::TIMESTAMP AS recorded_at,1 AS record_version
FROM schedule
UNION ALL
SELECT plan_id,tier,effective_on,expires_on,plan_year,total_cents+175,employer_percent,
       effective_on+INTERVAL '1 month 5 days',2
FROM schedule WHERE month_id>0 AND month_id+1<$months AND plan_id%11=0 AND plan_id%100<15;

CREATE TABLE eligibility AS
SELECT employee_id, employer_id, eligibility_on AS effective_on, terminated_on AS expires_on,
       'eligible' AS eligibility_status
FROM employees WHERE (terminated_on IS NULL OR eligibility_on<terminated_on)
 AND eligibility_on<($start+$months*INTERVAL '1 month');

CREATE TABLE elections AS
WITH decision_months AS (
 SELECT e.employee_id,e.employer_id,m.service_month AS effective_on,m.month_id,
        CASE WHEN m.service_month=e.eligibility_on THEN 'initial'
             WHEN month(m.service_month)=1 THEN 'annual' ELSE 'qualifying_life_event' END AS event_type
 FROM employees e JOIN months m ON m.service_month>=e.eligibility_on
   AND (e.terminated_on IS NULL OR m.service_month<e.terminated_on)
 WHERE m.service_month=e.eligibility_on OR month(m.service_month)=1
    OR EXISTS (SELECT 1 FROM dependents d WHERE d.employee_id=e.employee_id
         AND (d.effective_on=m.service_month OR d.expires_on=m.service_month))
    OR (m.month_id>1 AND (m.month_id+e.employee_id)%37=0)
), choices AS (
 SELECT d.*,c.category_id,c.category, hash(d.employee_id,year(d.effective_on),$seed)%100 AS medical_draw,
        hash(d.employee_id,year(d.effective_on),c.category_id,$seed)%100 AS participation
 FROM decision_months d CROSS JOIN categories c
), decisions AS (
 SELECT *, CASE category_id WHEN 1 THEN medical_draw<91 WHEN 2 THEN participation<77
   WHEN 3 THEN participation<58 WHEN 4 THEN true WHEN 5 THEN participation<28
   WHEN 6 THEN participation<76 WHEN 7 THEN participation<72
   WHEN 8 THEN medical_draw>=30 AND participation<19
   WHEN 9 THEN medical_draw<30 AND participation<75 END AS elected,
   CASE WHEN category_id=1 AND medical_draw<30 THEN 2 ELSE 1 END AS option_number
 FROM choices
)
SELECT employee_id*10000+month_id*10+category_id AS election_id,employee_id,employer_id,
       category, employer_id*100+category_id*2+option_number AS plan_id,effective_on,event_type,
       CASE WHEN elected THEN 'elected' ELSE 'waived' END AS decision,
       CASE WHEN elected AND category_id<=3 AND EXISTS (
          SELECT 1 FROM dependents dep WHERE dep.employee_id=d.employee_id
           AND dep.effective_on<=d.effective_on AND (dep.expires_on IS NULL OR dep.expires_on>d.effective_on)
       ) THEN 'family' WHEN elected THEN 'employee' END AS tier,
       effective_on::TIMESTAMP AS event_at, effective_on+INTERVAL '1 day' AS recorded_at,
       effective_on+INTERVAL '1 day 1 hour' AS updated_at,1 AS record_version
FROM decisions d;

CREATE TABLE coverage AS
WITH intervals AS (
 SELECT *, lead(effective_on) OVER(PARTITION BY employee_id,category ORDER BY effective_on) AS next_election
 FROM elections
)
SELECT i.election_id AS coverage_id,i.election_id,i.employee_id,i.employer_id,i.plan_id,i.tier,i.effective_on,
       least(i.next_election,e.terminated_on,($start+$months*INTERVAL '1 month')::DATE) AS expires_on,
       i.event_at,i.recorded_at,i.updated_at,i.record_version
FROM intervals i JOIN employees e USING(employee_id) WHERE i.decision='elected';

CREATE TABLE dependent_coverage AS
SELECT c.coverage_id,d.dependent_id,greatest(c.effective_on,d.effective_on) AS effective_on,
       least(c.expires_on,d.expires_on) AS expires_on
FROM coverage c JOIN dependents d USING(employee_id)
WHERE c.tier='family' AND d.effective_on<c.expires_on
 AND (d.expires_on IS NULL OR d.expires_on>c.effective_on);

CREATE TABLE enrollment_events AS
SELECT employee_id, effective_on, event_type, min(recorded_at) AS recorded_at
FROM elections GROUP BY ALL;

CREATE TABLE obligations AS
WITH current_rates AS (
 SELECT * FROM rates QUALIFY row_number() OVER(PARTITION BY plan_id,tier,effective_on ORDER BY record_version DESC)=1
), charges AS (
 SELECT c.coverage_id,c.employee_id,c.employer_id,c.plan_id,p.carrier_id,p.funding,c.tier,
        m.service_month,m.next_month,r.total_cents,
        r.total_cents*r.employer_percent//100 AS employer_cents,
        old.total_cents AS original_cents
 FROM coverage c JOIN months m ON m.service_month>=c.effective_on AND m.service_month<c.expires_on
 JOIN plans p USING(plan_id)
 JOIN current_rates r ON r.plan_id=c.plan_id AND r.tier=c.tier
   AND m.service_month>=r.effective_on AND m.service_month<r.expires_on
 JOIN rates old ON old.plan_id=r.plan_id AND old.tier=r.tier AND old.effective_on=r.effective_on AND old.record_version=1
)
SELECT coverage_id,employee_id,employer_id,plan_id,carrier_id,funding,tier,service_month,total_cents,
       employer_cents,total_cents-employer_cents AS employee_cents, original_cents
FROM charges;

CREATE VIEW carrier_coverage AS
SELECT c.coverage_id,c.employee_id,c.employer_id,c.plan_id,p.carrier_id,c.tier,c.effective_on,c.expires_on,
       c.recorded_at+INTERVAL '2 days' AS recorded_at,c.record_version
FROM coverage c JOIN plans p USING(plan_id) WHERE p.carrier_id IS NOT NULL;

CREATE VIEW carrier_lines AS
SELECT employer_id,carrier_id,service_month,coverage_id,employee_id,plan_id,tier,
       original_cents AS amount_cents
FROM obligations WHERE funding='insured';

CREATE TABLE carrier_invoices AS
SELECT employer_id,carrier_id,service_month,
       service_month+INTERVAL '1 month 2 days' AS issued_at, sum(amount_cents)::BIGINT AS amount_cents
FROM carrier_lines GROUP BY ALL;

CREATE VIEW carrier_adjustments AS
SELECT coverage_id,employer_id,carrier_id,service_month,
       (service_month+INTERVAL '1 month')::DATE AS posting_month, total_cents-original_cents AS amount_cents,
       'rate_revision' AS reason
FROM obligations WHERE funding='insured' AND total_cents<>original_cents;

CREATE VIEW arrangements AS
SELECT employer_id, administrative_fee_arrangement AS arrangement,
       (400+employer_id%10*25)::BIGINT AS monthly_admin_cents,
       125::BIGINT AS monthly_account_plan_cents, onboarded_on AS effective_on
FROM employers;

CREATE VIEW billing_locations AS
SELECT DISTINCT employer_id,billing_location FROM organization;

CREATE TABLE billing_lines AS
WITH enrolled AS (
 SELECT employer_id,employee_id,service_month,count(*) FILTER(WHERE funding='account') AS accounts
 FROM obligations GROUP BY ALL
)
SELECT employer_id,employee_id,service_month,'administration' AS fee_type,monthly_admin_cents AS amount_cents
FROM enrolled JOIN arrangements USING(employer_id)
UNION ALL
SELECT employer_id,employee_id,service_month,'account_plan',monthly_account_plan_cents*accounts
FROM enrolled JOIN arrangements USING(employer_id) WHERE accounts>0;

CREATE TABLE billing_invoices AS
SELECT employer_id,service_month,service_month+INTERVAL '1 month 4 days' AS issued_at,
       sum(amount_cents)::BIGINT AS amount_cents
FROM billing_lines GROUP BY ALL;

CREATE VIEW billing_adjustments AS
SELECT employer_id,employee_id,service_month,(service_month+INTERVAL '1 month')::DATE AS posting_month,
       -amount_cents AS amount_cents,'service_credit' AS reason
FROM billing_lines
WHERE fee_type='administration' AND employee_id%211=0 AND month(service_month)=3;

CREATE VIEW pay_periods AS
SELECT e.employer_id,m.service_month,p.installment,
       (m.service_month + (p.installment-1)*INTERVAL '15 days')::DATE AS effective_on,
       CASE WHEN p.installment=1 THEN (m.service_month+INTERVAL '15 days')::DATE ELSE m.next_month END AS expires_on
FROM employers e CROSS JOIN months m CROSS JOIN (VALUES (1),(2)) p(installment);

CREATE VIEW payroll_items AS
SELECT o.coverage_id,o.employee_id,o.employer_id,o.plan_id,o.funding,o.service_month,p.installment,
       CASE WHEN p.installment=1 THEN o.employee_cents//2 ELSE o.employee_cents-o.employee_cents//2 END AS deduction_cents,
       CASE WHEN p.installment=1 THEN o.employer_cents//2 ELSE o.employer_cents-o.employer_cents//2 END AS contribution_cents
FROM obligations o CROSS JOIN (VALUES (1),(2)) p(installment);

CREATE VIEW payroll_adjustments AS
SELECT coverage_id,employee_id,employer_id,service_month,
       (service_month+INTERVAL '1 month')::DATE AS posting_month,
       -deduction_cents AS amount_cents,'deduction_reversal' AS reason
FROM payroll_items WHERE installment=2 AND employee_id%271=0 AND month(service_month)=4 AND deduction_cents>0;

CREATE TABLE cases AS
WITH candidates AS (
 SELECT employee_id,employer_id,service_month,
        ['client_request','billing_exception','enrollment_exception','processing_issue'][1+employee_id%4] AS category
 FROM employees JOIN months ON eligibility_on<=service_month
   AND (terminated_on IS NULL OR terminated_on>service_month)
 WHERE hash(employee_id,month_id,$seed,'case')%157=0
)
SELECT employee_id*1000+date_diff('month',$start,service_month) AS case_id,employee_id,employer_id,
       service_month,category,service_month+INTERVAL '9 days' AS created_at,
       CASE WHEN employee_id%5<>0 THEN service_month+INTERVAL '15 days' END AS resolved_at,
       CASE WHEN employee_id%5=0 THEN 'open' ELSE 'resolved' END AS status
FROM candidates;

CREATE VIEW case_events AS
SELECT case_id, service_month, created_at AS recorded_at,'opened' AS event_type, 1 AS record_version FROM cases
UNION ALL
SELECT case_id,service_month,resolved_at,'resolved',2 FROM cases WHERE resolved_at IS NOT NULL;
