with c as (
    select employer_id,service_month,sum(amount_cents) as invoice_cents
    from {{ ref('fact_carrier_invoice_line') }} group by employer_id,service_month
), b as (
    select employer_id,service_month,sum(amount_cents) as fee_cents
    from {{ ref('fact_administration_billing_line') }} group by employer_id,service_month
), p as (
    select employer_id,service_month,
           sum(case when funding='insured' then deduction_cents end) as insurance_cents,
           sum(case when funding='account' then deduction_cents end) as account_cents
    from {{ ref('fact_payroll_item') }} group by employer_id,service_month
)
select m.employer_id,m.service_month
from {{ ref('mart_billing_intelligence') }} m
left join c on m.employer_id=c.employer_id and m.service_month=c.service_month
left join b on m.employer_id=b.employer_id and m.service_month=b.service_month
left join p on m.employer_id=p.employer_id and m.service_month=p.service_month
where m.invoiced_premium_cents is distinct from c.invoice_cents
   or m.billed_fee_cents is distinct from b.fee_cents
   or m.insurance_deduction_cents is distinct from p.insurance_cents
   or m.account_deduction_cents is distinct from p.account_cents
