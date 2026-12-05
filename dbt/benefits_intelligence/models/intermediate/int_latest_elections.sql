{{ config(materialized='table', post_hook=local_table_statistics(),
          indexes=[{'columns': ['election_id'], 'unique': true}] if target.type == 'postgres' else []) }}

with ranked as (
    select election_id,record_version,employee_id,employer_id,plan_id,decision,event_type,tier,
           effective_on,recorded_at,_received_at,row_number() over (
        partition by election_id order by record_version desc,_received_at desc
    ) as version_order
    from {{ ref('stg_enrollment__elections') }}
    where _received_at <= {{ knowledge_at() }} and recorded_at <= {{ knowledge_at() }}
)
select election_id,record_version,employee_id,employer_id,plan_id,decision,event_type,tier,
       effective_on,recorded_at,_received_at
from ranked where version_order=1
