with eligible as (
    select employer_id,service_month,count(distinct employee_id) as eligible_employees
    from {{ ref('int_eligibility_monthly') }} group by employer_id,service_month
), covered as (
    select c.employer_id,c.service_month,count(distinct c.employee_id) as covered_employees,
           count(distinct case when e.employee_id is not null then c.employee_id end) as covered_eligible_employees,
           count(*) as coverage_months
    from {{ ref('fact_coverage_monthly') }} c
    left join (
        select distinct employer_id,employee_id,service_month from {{ ref('int_eligibility_monthly') }}
    ) e on c.employer_id=e.employer_id and c.employee_id=e.employee_id and c.service_month=e.service_month
    group by c.employer_id,c.service_month
), events as (
    select employer_id,{{ month_floor('effective_on') }} as service_month,
           count(*) as election_events,
           sum(case when event_type='annual' then 1 else 0 end) as annual_elections,
           sum(case when event_type='qualifying_life_event' then 1 else 0 end) as qualifying_life_elections
    from {{ ref('int_latest_elections') }}
    group by employer_id,{{ month_floor('effective_on') }}
)
select m.employer_id,m.employer_key,m.service_month,ec.eligible_employees,c.covered_employees,
       c.covered_eligible_employees,c.coverage_months,
       cast(c.covered_eligible_employees as numeric(18,6))/nullif(ec.eligible_employees,0) as observed_enrollment_rate,
       v.election_events,v.annual_elections,v.qualifying_life_elections,q.premium_evidence as enrollment_evidence
from {{ ref('int_employer_months') }} m
left join eligible ec on m.employer_id=ec.employer_id and m.service_month=ec.service_month
left join covered c on m.employer_id=c.employer_id and m.service_month=c.service_month
left join events v on m.employer_id=v.employer_id and m.service_month=v.service_month
join {{ ref('int_reporting_evidence') }} q on m.service_month=q.service_month
