select {{ key(['organization_id']) }} as organization_key,
       organization_id, employer_id, business_unit, department, employment_location, cost_center, billing_location, classification,
       _received_at,_record_id,_checkpoint,_file_id
from {{ ref('stg_hris__organization') }}
where _received_at <= {{ knowledge_at() }}
