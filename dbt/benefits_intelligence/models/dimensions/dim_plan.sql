select {{ key(['plan_id', date_key('effective_on')]) }} as plan_key,
       plan_id, employer_id, carrier_id, category, funding, effective_on, expires_on,
       _received_at,_record_id,_checkpoint,_file_id
from {{ ref('stg_enrollment__plans') }}
where _received_at <= {{ knowledge_at() }}
