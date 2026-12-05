select e.employer_id,e.employer_key,m.service_month,m.next_month
from {{ ref('dim_employer') }} e
join {{ ref('int_months') }} m
  on e.effective_on<=m.service_month and (e.expires_on is null or m.service_month<e.expires_on)
