{{ config(materialized='table', post_hook=local_table_statistics()) }}

with ranked as (
    select *, row_number() over (
        partition by coverage_id order by record_version desc,_received_at desc
    ) as version_order
    from {{ ref('stg_enrollment__coverage') }}
    where _received_at <= {{ knowledge_at() }} and recorded_at <= {{ knowledge_at() }}
)
select c.coverage_id,c.employee_id,c.employer_id,c.election_id,c.record_version as coverage_version,
       e.record_version as election_version,
       case when e.record_version>c.record_version then e.plan_id else c.plan_id end as plan_id,
       case when e.record_version>c.record_version then e.tier else c.tier end as tier,
       greatest(c.effective_on,e.effective_on) as effective_on,c.expires_on,
       c._record_id,c._checkpoint,c._file_id,c._received_at,e._received_at as election_received_at
from ranked c
join {{ ref('int_latest_elections') }} e
  on c.election_id=e.election_id and c.employee_id=e.employee_id and c.employer_id=e.employer_id
where c.version_order=1 and e.decision='elected'
