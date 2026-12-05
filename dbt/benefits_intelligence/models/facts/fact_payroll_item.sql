select {{ key(['coverage_id', date_key('service_month'), 'installment']) }} as payroll_item_key, s.*
from {{ ref('stg_payroll__payroll_items') }} s
where s._received_at <= {{ knowledge_at() }}
