with ranked as (
    select *, row_number() over (
        partition by plan_id,tier,effective_on order by record_version desc,_received_at desc
    ) as version_order
    from {{ ref('stg_enrollment__rates') }}
    where _received_at <= {{ knowledge_at() }} and recorded_at <= {{ knowledge_at() }}
)
select plan_id,tier,effective_on,expires_on,record_version,total_cents,employer_percent,
       _received_at,_record_id,_checkpoint,_file_id
from ranked where version_order=1
