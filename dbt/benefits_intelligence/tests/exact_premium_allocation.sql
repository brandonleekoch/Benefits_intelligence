select p.coverage_month_key
from {{ ref('fact_premium_obligation') }} p
left join {{ ref('dim_plan_rate') }} r on p.plan_rate_key=r.plan_rate_key
where (p.plan_rate_key is not null and (
    r.plan_rate_key is null or p.total_cents<>p.employee_cents+p.employer_cents
    or p.total_cents<>r.total_cents
    or p.employer_cents<>floor(cast(p.total_cents as numeric(24,0))*r.employer_percent/100.0)
    or p.service_month<r.effective_on or p.service_month>=r.expires_on
))
or (p.plan_rate_key is null and (
    p.total_cents is not null or p.employee_cents is not null or p.employer_cents is not null
))
