{{ config(materialized='table', post_hook=local_table_statistics(),
          indexes=[{'columns': ['plan_id', 'tier', 'effective_on'], 'unique': true}] if target.type == 'postgres' else []) }}

select {{ key(['plan_id','tier',date_key('effective_on'),'record_version']) }} as plan_rate_key,
       plan_id,tier,effective_on,expires_on,record_version,total_cents,employer_percent,
       _received_at,_record_id,_checkpoint,_file_id
from {{ ref('int_rate_versions') }}
