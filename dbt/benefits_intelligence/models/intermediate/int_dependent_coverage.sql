select d.coverage_id,d.dependent_id,r.employee_id,d.effective_on,d.expires_on,
       d._received_at,d._record_id,d._checkpoint,d._file_id
from {{ ref('stg_enrollment__dependent_coverage') }} d
join {{ ref('stg_enrollment__dependents') }} r on d.dependent_id=r.dependent_id
join {{ ref('int_coverage_intervals') }} c on d.coverage_id=c.coverage_id and r.employee_id=c.employee_id
where d._received_at <= {{ knowledge_at() }} and r._received_at <= {{ knowledge_at() }}
  and c.tier='family'
