with monthly as (
    select m.service_month,
           max(case when c.dataset='carrier_lines' then c.evidence_status end) as carrier_lines_status,
           max(case when c.dataset='payroll_items' then c.evidence_status end) as payroll_items_status,
           max(case when c.dataset='billing_lines' then c.evidence_status end) as billing_lines_status,
           sum(case when c.dataset in ('coverage','elections','rates','employment_events')
                         and c.evidence_status='available' then 1 else 0 end) as supported_history_sources
    from {{ ref('int_months') }} m
    left join {{ ref('int_source_completeness') }} c on m.service_month=c.reporting_period
    group by m.service_month
), gaps as (
    select sum(case when dataset in ('employers','employees','organization','carriers','plans')
                         and evidence_status='available' then 1 else 0 end) as supported_master_sources,
           sum(case when dataset in ('coverage','elections','rates','employment_events','eligibility')
                         and evidence_status='partial' then 1 else 0 end) as prior_history_gaps
    from {{ ref('int_source_completeness') }}
)
select m.service_month,
       coalesce(m.carrier_lines_status,'unavailable') as carrier_evidence,
       coalesce(m.payroll_items_status,'unavailable') as payroll_evidence,
       coalesce(m.billing_lines_status,'unavailable') as administration_evidence,
       case when m.supported_history_sources=4 and g.supported_master_sources=5 and g.prior_history_gaps=0
            then 'available' when m.supported_history_sources=0 then 'unavailable' else 'partial' end as premium_evidence
from monthly m cross join gaps g
