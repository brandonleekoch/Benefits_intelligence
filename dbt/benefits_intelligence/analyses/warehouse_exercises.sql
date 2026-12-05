-- Compile with dbt compile --select warehouse_exercises. Execute individual statements in PostgreSQL.
-- Inspect an effective employee department and the organization assigned to a coverage month.
select c.coverage_id,c.service_month,e.employee_id,e.department,e.effective_on,e.expires_on
from {{ ref('fact_coverage_monthly') }} c
join {{ ref('dim_employee') }} e on c.employee_key=e.employee_key
where c.service_month=cast('2023-03-01' as date)
order by c.coverage_id limit 20;

-- Premium allocations at the same grain and evidence status.
select employer_id,service_month,expected_premium_cents,expected_employee_cents,expected_employer_cents,
       preliminary_premium_residual_cents,supported_premium_residual_cents,premium_comparison_status
from {{ ref('mart_billing_intelligence') }}
order by service_month,employer_id limit 20;

-- Eligible and covered counts come from the same distinct employee population.
select employer_id,service_month,eligible_employees,covered_eligible_employees,observed_enrollment_rate,enrollment_evidence
from {{ ref('mart_enrollment_intelligence') }}
order by service_month,employer_id limit 20;

-- An intentional fan-out compared to an independent transaction sum.
with original as (
    select sum(amount_cents) as cents from {{ ref('fact_carrier_invoice_line') }}
    where service_month=cast('2023-03-01' as date)
), inflated as (
    select sum(l.amount_cents) as cents from {{ ref('fact_carrier_invoice_line') }} l
    join {{ ref('fact_payroll_item') }} p
      on l.coverage_id=p.coverage_id and l.service_month=p.service_month
    where l.service_month=cast('2023-03-01' as date)
)
select original.cents as original_cents,inflated.cents as multiplied_cents from original cross join inflated;

-- A late parent or known schedule gap remains auditable.
select source_system,dataset,reporting_period,missing_files,pending_files,unresolved_records,evidence_status
from {{ ref('mart_data_observability') }}
where evidence_status='partial'
order by reporting_period,source_system,dataset limit 20;

-- A durable incremental key can be reconciled outside dbt's data tests.
select count(*) as rows,count(distinct enrollment_event_key) as distinct_events
from {{ ref('fact_enrollment_event') }};
