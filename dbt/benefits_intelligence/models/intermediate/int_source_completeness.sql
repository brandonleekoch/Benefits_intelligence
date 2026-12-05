{{ config(materialized='table', post_hook=local_table_statistics()) }}

with files as (
    select source_system,dataset,reporting_period,
           sum(case when expected_due then 1 else 0 end) as expected_files,
           sum(case when received then 1 else 0 end) as received_files,
           sum(case when missing then 1 else 0 end) as missing_files,
           sum(case when late then 1 else 0 end) as late_files,
           sum(case when received and file_status='duplicate' then 1 else 0 end) as duplicate_files,
           sum(case when received and file_status in ('received','validating','processing','failed') then 1 else 0 end) as pending_files,
           sum(case when received and file_status='quarantined' then 1 else 0 end) as quarantined_files,
           sum(case when received and coalesce(accepted_records,0)+coalesce(deferred_records,0)>0
                         and not warehouse_checkpoint_present then 1 else 0 end) as files_excluded_from_warehouse,
           sum(case when received and warehouse_checkpoint_present then 1 else 0 end) as warehouse_files,
           sum(accepted_records) as accepted_records,sum(deferred_records) as deferred_records,
           sum(quarantined_records) as quarantined_records,sum(suppressed_records) as suppressed_records,
           max(case when received then received_at end) as last_receipt
    from {{ ref('fact_data_quality') }}
    group by source_system,dataset,reporting_period
), pending as (
    select source_system,dataset,reporting_period,count(distinct dependency_id) as unresolved_records
    from {{ ref('int_unresolved_dependencies') }}
    group by source_system,dataset,reporting_period
)
select f.*,coalesce(p.unresolved_records,0) as unresolved_records,
       case when f.expected_files=0 then 'outside_observed_schedule'
            when f.missing_files+f.pending_files+f.quarantined_files+f.files_excluded_from_warehouse
                  +coalesce(p.unresolved_records,0)+coalesce(f.quarantined_records,0)>0 then 'partial'
            else 'available' end as evidence_status
from files f left join pending p
  on f.source_system=p.source_system and f.dataset=p.dataset and f.reporting_period=p.reporting_period
