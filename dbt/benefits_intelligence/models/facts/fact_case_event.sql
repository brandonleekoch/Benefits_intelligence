select {{ key(['case_id', 'record_version']) }} as case_event_key, s.*
from {{ ref('stg_operations__case_events') }} s
where s._received_at <= {{ knowledge_at() }}
