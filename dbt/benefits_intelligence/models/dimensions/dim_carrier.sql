select {{ key(['carrier_id']) }} as carrier_key,
       carrier_id, carrier_name, status, billing_arrangement,
       _received_at,_record_id,_checkpoint,_file_id
from {{ ref('stg_carrier__carriers') }}
where _received_at <= {{ knowledge_at() }}
