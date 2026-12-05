select {{ key(['employer_id', 'employee_id', date_key('service_month'), 'fee_type']) }} as administration_billing_line_key, s.*
from {{ ref('stg_billing__billing_lines') }} s
where s._received_at <= {{ knowledge_at() }}
