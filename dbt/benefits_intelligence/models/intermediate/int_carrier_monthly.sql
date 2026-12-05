with lines as (
    select employer_id,carrier_id,service_month,sum(amount_cents) as invoiced_cents,count(*) as invoice_lines
    from {{ ref('fact_carrier_invoice_line') }}
    group by employer_id,carrier_id,service_month
), headers as (
    select employer_id,carrier_id,service_month,sum(amount_cents) as header_cents
    from {{ ref('stg_carrier__carrier_invoices') }}
    where _received_at <= {{ knowledge_at() }} and issued_at <= {{ knowledge_at() }}
    group by employer_id,carrier_id,service_month
)
select coalesce(l.employer_id,h.employer_id) as employer_id,coalesce(l.carrier_id,h.carrier_id) as carrier_id,
       coalesce(l.service_month,h.service_month) as service_month,l.invoiced_cents,l.invoice_lines,h.header_cents
from lines l full outer join headers h
  on l.employer_id=h.employer_id and l.carrier_id=h.carrier_id and l.service_month=h.service_month
