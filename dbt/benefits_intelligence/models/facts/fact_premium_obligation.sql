with matches as (
    select c.coverage_month_key,c.coverage_id,c.employee_key,c.employer_key,c.plan_key,
           c.employee_id,c.employer_id,c.plan_id,c.service_month,p.carrier_id,c.tier,c.knowledge_at,
           r.plan_rate_key,r.record_version as rate_version,r.total_cents,
           cast(floor(cast(r.total_cents as numeric(24,0))*r.employer_percent/100.0) as numeric(24,0)) as employer_cents,
           row_number() over (
               partition by c.coverage_month_key order by r.effective_on desc,r.record_version desc
           ) as rate_order
    from {{ ref('fact_coverage_monthly') }} c
    join {{ ref('dim_plan') }} p on c.plan_key=p.plan_key
    left join {{ ref('dim_plan_rate') }} r
      on c.plan_id=r.plan_id and c.tier=r.tier and r.effective_on<=c.service_month
     and (r.expires_on is null or c.service_month<r.expires_on)
    where c.funding='insured'
)
select coverage_month_key,coverage_id,employee_key,employer_key,plan_key,employee_id,employer_id,
       plan_id,service_month,carrier_id,tier,knowledge_at,plan_rate_key,rate_version,total_cents,employer_cents,
       total_cents-employer_cents as employee_cents,
       case when plan_rate_key is null then 'missing_rate' else 'observed_rate' end as pricing_status
from matches where rate_order=1
