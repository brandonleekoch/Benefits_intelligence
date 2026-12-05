select c.employer_id,c.service_month,c.category,c.tier,count(*) as coverage_months,
       count(distinct c.employee_id) as covered_employees_in_segment,q.premium_evidence as enrollment_evidence
from {{ ref('fact_coverage_monthly') }} c
join {{ ref('int_reporting_evidence') }} q on c.service_month=q.service_month
group by c.employer_id,c.service_month,c.category,c.tier,q.premium_evidence
