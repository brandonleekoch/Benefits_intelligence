with operations as (
    select employer_id,service_month,sum(opened_cases) as opened_cases,sum(resolved_cases) as resolved_cases
    from {{ ref('mart_operational_intelligence') }} group by employer_id,service_month
)
select m.employer_id,m.employer_key,m.service_month,1 as observed_employer_groups,
       e.observed_active_employees,e.eligible_employees,e.covered_employees,
       b.expected_premium_cents,b.invoiced_premium_cents,b.billed_fee_cents,
       o.opened_cases,o.resolved_cases,
       b.premium_comparison_status,b.payroll_evidence,b.administration_evidence,e.enrollment_evidence
from {{ ref('int_employer_months') }} m
left join {{ ref('mart_eligibility_intelligence') }} e
  on m.employer_id=e.employer_id and m.service_month=e.service_month
left join {{ ref('mart_billing_intelligence') }} b
  on m.employer_id=b.employer_id and m.service_month=b.service_month
left join operations o on m.employer_id=o.employer_id and m.service_month=o.service_month
