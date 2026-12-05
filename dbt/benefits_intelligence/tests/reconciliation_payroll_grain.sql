-- Check that insurance and account funding remain separate after installment aggregation.
with input as (
    select employer_id, service_month,
           sum(case when funding='insured' then deduction_cents end) as insurance,
           sum(case when funding='account' then deduction_cents end) as account
    from {{ ref('fact_payroll_item') }}
    group by employer_id, service_month
)
select i.employer_id, i.service_month
from input i
full join {{ ref('int_payroll_monthly') }} m
    on i.employer_id=m.employer_id and i.service_month=m.service_month
where i.insurance is distinct from m.insurance_deduction_cents
   or i.account is distinct from m.account_deduction_cents
   or i.employer_id is null or m.employer_id is null
