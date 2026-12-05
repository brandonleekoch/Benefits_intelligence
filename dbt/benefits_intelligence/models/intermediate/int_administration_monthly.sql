with lines as (
    select employer_id,service_month,sum(amount_cents) as billed_fee_cents,
           sum(case when fee_type='account_plan' then amount_cents else 0 end) as plan_fee_cents,
           sum(case when fee_type='administration' then amount_cents else 0 end) as administration_fee_cents
    from {{ ref('fact_administration_billing_line') }}
    group by employer_id,service_month
), headers as (
    select employer_id,service_month,sum(amount_cents) as administration_header_cents
    from {{ ref('stg_billing__billing_invoices') }}
    where _received_at <= {{ knowledge_at() }} and issued_at <= {{ knowledge_at() }}
    group by employer_id,service_month
)
select coalesce(l.employer_id,h.employer_id) as employer_id,coalesce(l.service_month,h.service_month) as service_month,
       l.billed_fee_cents,l.plan_fee_cents,l.administration_fee_cents,h.administration_header_cents
from lines l full outer join headers h on l.employer_id=h.employer_id and l.service_month=h.service_month
