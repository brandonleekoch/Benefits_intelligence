select {{ key(['employer_id', 'billing_location']) }} as billing_location_key,
       employer_id, billing_location,
       _received_at,_record_id,_checkpoint,_file_id
from {{ ref('stg_billing__billing_locations') }}
where _received_at <= {{ knowledge_at() }}
