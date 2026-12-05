{{ config(materialized='incremental', unique_key='enrollment_event_key', incremental_strategy='delete+insert') }}

select {{ key(['election_id','record_version']) }} as enrollment_event_key,
       election_id,record_version,employee_id,employer_id,plan_id,category,tier,decision,event_type,
       effective_on,event_at,recorded_at,_received_at,_loaded_at,_record_id,_file_id,_checkpoint
from {{ ref('stg_enrollment__elections') }}
{% if is_incremental() %}
where _loaded_at >= (select coalesce(max(_loaded_at),{{ utc_literal('1900-01-01') }}) from {{ this }})
{% endif %}
