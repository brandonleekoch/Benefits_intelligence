select employer_id,service_month,
       sum(case when funding='insured' then deduction_cents end) as insurance_deduction_cents,
       sum(case when funding='insured' then contribution_cents end) as insurance_contribution_cents,
       sum(case when funding='account' then deduction_cents end) as account_deduction_cents,
       sum(case when funding='account' then contribution_cents end) as account_contribution_cents
from {{ ref('fact_payroll_item') }}
group by employer_id,service_month
