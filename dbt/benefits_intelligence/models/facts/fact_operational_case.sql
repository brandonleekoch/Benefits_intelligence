select {{ key(['case_id']) }} as operational_case_key,case_id,employer_id,employee_id,category,
       created_at,case when resolved_at <= {{ knowledge_at() }} then resolved_at end as resolved_at,
       case when resolved_at <= {{ knowledge_at() }} then {{ dbt.datediff('created_at','resolved_at','second') }} end as elapsed_seconds,
       _file_id,_record_id,_checkpoint,_received_at
from {{ ref('stg_operations__cases') }}
where _received_at <= {{ knowledge_at() }} and created_at <= {{ knowledge_at() }}
