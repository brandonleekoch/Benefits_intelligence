with available as (
    select *, row_number() over (
        partition by employment_event_id order by record_version desc, _received_at desc
    ) as version_order
    from {{ ref('stg_hris__employment_events') }}
    where recorded_at <= {{ knowledge_at() }} and _received_at <= {{ knowledge_at() }}
), daily as (
    select *, row_number() over (
        partition by employee_id, effective_on
        order by case when event_type = 'termination' then 0 when event_type = 'hire' then 2 else 1 end,
                 recorded_at desc, employment_event_id desc
    ) as daily_order
    from available where version_order=1
)
select employee_id, employer_id, organization_id, employment_event_id, record_version,
       effective_on, lead(effective_on) over (partition by employee_id order by effective_on) as expires_on,
       event_type, case when event_type='termination' then 'terminated' else 'active' end as employment_status,
       _received_at, _record_id, _checkpoint, _file_id
from daily where daily_order=1
