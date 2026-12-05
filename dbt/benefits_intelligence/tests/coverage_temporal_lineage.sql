select f.coverage_month_key
from {{ ref('fact_coverage_monthly') }} f
left join {{ ref('dim_employee') }} e on f.employee_key=e.employee_key
left join {{ ref('dim_employer') }} h on f.employer_key=h.employer_key
where f._checkpoint is null or f._record_id is null or f._file_id is null
   or f._received_at>f.knowledge_at or f.election_received_at>f.knowledge_at
   or f.service_month<f.effective_on or f.service_month>=f.expires_on
   or (e.employee_key is not null and (
       e.employee_id<>f.employee_id or e.employer_id<>f.employer_id
       or f.service_month<e.effective_on or f.service_month>=e.expires_on or e._received_at>f.knowledge_at
   ))
   or (h.employer_key is not null and (
       h.employer_id<>f.employer_id or f.service_month<h.effective_on
       or f.service_month>=h.expires_on or h._received_at>f.knowledge_at
   ))
