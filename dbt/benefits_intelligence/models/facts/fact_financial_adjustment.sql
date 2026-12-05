select 'carrier' as adjustment_source,employer_id,service_month,posting_month,amount_cents,reason,
       _record_id,_checkpoint,_file_id,_received_at
from {{ ref('stg_carrier__carrier_adjustments') }}
where _received_at <= {{ knowledge_at() }}
union all
select 'administration',employer_id,service_month,posting_month,amount_cents,reason,
       _record_id,_checkpoint,_file_id,_received_at
from {{ ref('stg_billing__billing_adjustments') }}
where _received_at <= {{ knowledge_at() }}
union all
select 'payroll',employer_id,service_month,posting_month,amount_cents,reason,
       _record_id,_checkpoint,_file_id,_received_at
from {{ ref('stg_payroll__payroll_adjustments') }}
where _received_at <= {{ knowledge_at() }}
