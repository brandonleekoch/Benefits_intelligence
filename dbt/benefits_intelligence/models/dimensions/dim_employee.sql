{{ config(materialized='table', post_hook=local_table_statistics()) }}

select {{ key(['h.employee_id','h.employment_event_id','h.record_version']) }} as employee_key,
       h.employee_id, h.employer_id, h.organization_id, o.department,
       h.employment_status, h.event_type, h.effective_on, h.expires_on,
       (h.expires_on is null) as is_current, h.record_version, h._received_at,
       h._record_id, h._checkpoint, h._file_id
from {{ ref('int_employment_intervals') }} h
left join {{ ref('stg_hris__organization') }} o
  on h.organization_id=o.organization_id and o._received_at <= {{ knowledge_at() }}
