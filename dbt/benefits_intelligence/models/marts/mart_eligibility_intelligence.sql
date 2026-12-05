with active as (
    select h.employer_id,m.service_month,count(distinct h.employee_id) as observed_active_employees
    from {{ ref('dim_employee') }} h
    join {{ ref('int_months') }} m
      on h.effective_on<=m.service_month and (h.expires_on is null or m.service_month<h.expires_on)
    where h.employment_status='active'
    group by h.employer_id,m.service_month
), transitions as (
    select c.employer_id,m.service_month,
           sum(case when c.effective_on>=m.service_month and c.effective_on<m.next_month then 1 else 0 end) as commencements,
           sum(case when c.expires_on>=m.service_month and c.expires_on<m.next_month then 1 else 0 end) as expirations
    from {{ ref('int_coverage_intervals') }} c
    join {{ ref('int_months') }} m
      on (c.effective_on>=m.service_month and c.effective_on<m.next_month)
      or (c.expires_on>=m.service_month and c.expires_on<m.next_month)
    group by c.employer_id,m.service_month
), pending as (
    select employer_id,reporting_period,count(distinct dependency_id) as unresolved_records
    from {{ ref('int_unresolved_dependencies') }}
    where dataset in ('employees','eligibility','employment_events','elections','coverage','dependent_coverage')
    group by employer_id,reporting_period
)
select n.employer_id,n.employer_key,n.service_month,a.observed_active_employees,n.eligible_employees,
       n.covered_employees,t.commencements as coverage_commencements,t.expirations as coverage_expirations,
       coalesce(p.unresolved_records,0) as attributed_unresolved_records,n.enrollment_evidence
from {{ ref('mart_enrollment_intelligence') }} n
left join active a on n.employer_id=a.employer_id and n.service_month=a.service_month
left join transitions t on n.employer_id=t.employer_id and n.service_month=t.service_month
left join pending p on n.employer_id=p.employer_id and n.service_month=p.reporting_period
