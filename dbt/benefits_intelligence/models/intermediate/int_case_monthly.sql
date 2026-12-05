select c.employer_id,m.service_month,c.category,
       sum(case when c.created_at>=m.service_month and c.created_at<m.next_month then 1 else 0 end) as opened_cases,
       sum(case when c.resolved_at>=m.service_month and c.resolved_at<m.next_month then 1 else 0 end) as resolved_cases,
       sum(case when c.resolved_at is null or c.resolved_at>=m.next_month then 1 else 0 end) as open_at_month_end,
       sum(case when c.resolved_at>=m.service_month and c.resolved_at<m.next_month then c.elapsed_seconds end) as resolution_seconds
from {{ ref('fact_operational_case') }} c
join {{ ref('int_months') }} m
  on c.created_at<m.next_month and (c.resolved_at is null or c.resolved_at>=m.service_month)
where m.next_month <= {{ knowledge_at() }}
group by c.employer_id,m.service_month,c.category
