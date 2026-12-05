select m.service_month,e.employee_id,e.employer_id,h.employee_key
from {{ ref('stg_hris__eligibility') }} e
join {{ ref('int_months') }} m
  on e.effective_on<=m.service_month and (e.expires_on is null or m.service_month<e.expires_on)
join {{ ref('dim_employee') }} h
  on e.employee_id=h.employee_id and e.employer_id=h.employer_id
 and h.effective_on<=m.service_month and (h.expires_on is null or m.service_month<h.expires_on)
where e._received_at <= {{ knowledge_at() }} and e.eligibility_status='eligible'
  and h.employment_status='active'
