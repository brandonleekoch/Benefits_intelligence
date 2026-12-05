with ranked as (
    select *, row_number() over (
        partition by election_id order by record_version desc,_received_at desc
    ) as version_order
    from {{ ref('stg_enrollment__elections') }}
    where _received_at <= {{ knowledge_at() }} and recorded_at <= {{ knowledge_at() }}
)
select * from ranked where version_order=1
