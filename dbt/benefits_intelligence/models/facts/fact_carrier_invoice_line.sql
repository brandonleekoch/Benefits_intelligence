select {{ key(['coverage_id', date_key('service_month')]) }} as carrier_invoice_line_key, s.*
from {{ ref('stg_carrier__carrier_lines') }} s
where s._received_at <= {{ knowledge_at() }}
