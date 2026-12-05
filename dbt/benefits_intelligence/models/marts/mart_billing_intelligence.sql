with expected as (
    select employer_id,service_month,sum(total_cents) as expected_premium_cents,
           sum(employer_cents) as expected_employer_cents,sum(employee_cents) as expected_employee_cents,
           sum(case when pricing_status='missing_rate' then 1 else 0 end) as unpriced_obligations
    from {{ ref('fact_premium_obligation') }}
    group by employer_id,service_month
), carrier as (
    select employer_id,service_month,sum(invoiced_cents) as invoiced_premium_cents,
           sum(header_cents) as carrier_invoice_header_cents
    from {{ ref('int_carrier_monthly') }} group by employer_id,service_month
), adjustments as (
    select employer_id,service_month,
           sum(case when adjustment_source='carrier' then amount_cents end) as carrier_adjustment_cents,
           sum(case when adjustment_source='administration' then amount_cents end) as administration_adjustment_cents,
           sum(case when adjustment_source='payroll' then amount_cents end) as payroll_adjustment_cents
    from {{ ref('fact_financial_adjustment') }} group by employer_id,service_month
), joined as (
    select m.employer_id,m.employer_key,m.service_month,
           e.expected_premium_cents,e.expected_employer_cents,e.expected_employee_cents,e.unpriced_obligations,
           c.invoiced_premium_cents,c.carrier_invoice_header_cents,a.administration_header_cents,
           a.billed_fee_cents,a.plan_fee_cents,a.administration_fee_cents,
           p.insurance_deduction_cents,p.insurance_contribution_cents,p.account_deduction_cents,p.account_contribution_cents,
           j.carrier_adjustment_cents,j.administration_adjustment_cents,j.payroll_adjustment_cents,
           q.carrier_evidence,q.premium_evidence,q.payroll_evidence,q.administration_evidence
    from {{ ref('int_employer_months') }} m
    left join expected e on m.employer_id=e.employer_id and m.service_month=e.service_month
    left join carrier c on m.employer_id=c.employer_id and m.service_month=c.service_month
    left join {{ ref('int_administration_monthly') }} a on m.employer_id=a.employer_id and m.service_month=a.service_month
    left join {{ ref('int_payroll_monthly') }} p on m.employer_id=p.employer_id and m.service_month=p.service_month
    left join adjustments j on m.employer_id=j.employer_id and m.service_month=j.service_month
    join {{ ref('int_reporting_evidence') }} q on m.service_month=q.service_month
)
select *,
       invoiced_premium_cents-expected_premium_cents as preliminary_premium_residual_cents,
       case when invoiced_premium_cents is null or expected_premium_cents is null then 'unavailable'
            when carrier_evidence='available' and premium_evidence='available' and unpriced_obligations=0
              then 'complete_available_evidence'
            else 'partial_available_evidence' end as premium_comparison_status,
       case when carrier_evidence='available' and premium_evidence='available' and unpriced_obligations=0
         then invoiced_premium_cents-expected_premium_cents end as supported_premium_residual_cents
from joined
