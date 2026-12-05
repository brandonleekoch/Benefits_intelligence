with availability as (
    select o.file_id,o.source_system,o.dataset,o.reporting_period,o.scheduled,
           {{ utc_timestamp('o.scheduled_at') }} as scheduled_at,
           {{ utc_timestamp('o.received_at') }} as received_at,
           {{ utc_timestamp('o.observed_through') }} as observed_through,
           o.file_status,o.late,o.declared_records,o.accepted,o.deferred,o.quarantined,o.suppressed,
           case when f.file_id is null then false else true end as warehouse_checkpoint_present
    from {{ source('audit','dbt_delivery_observations') }} o
    left join (select distinct file_id from {{ source('audit','source_files') }}) f on o.file_id=f.file_id
), temporal as (
    select *,
           scheduled and scheduled_at<=least(observed_through,{{ knowledge_at() }}) as expected_due,
           received_at is not null and received_at<=least(observed_through,{{ knowledge_at() }}) as visible
    from availability
)
select file_id,source_system,dataset,reporting_period,scheduled,scheduled_at,received_at,observed_through,
       expected_due,visible as received,
       expected_due and not visible as missing,
       case when visible then coalesce(late,false) else false end as late,
       case when visible then file_status else 'not_observed' end as file_status,
       case when visible then declared_records end as declared_records,
       case when visible then accepted end as accepted_records,
       case when visible then deferred end as deferred_records,
       case when visible then quarantined end as quarantined_records,
       case when visible then suppressed end as suppressed_records,
       visible and warehouse_checkpoint_present as warehouse_checkpoint_present
from temporal
