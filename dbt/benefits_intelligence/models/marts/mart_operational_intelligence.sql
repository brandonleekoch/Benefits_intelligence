select c.*,cast(c.resolution_seconds as numeric(24,4))/nullif(c.resolved_cases,0) as avg_resolution_seconds,
       coalesce(e.evidence_status,'unavailable') as operational_evidence
from {{ ref('int_case_monthly') }} c
left join {{ ref('int_source_completeness') }} e
  on c.service_month=e.reporting_period and e.dataset='cases'
