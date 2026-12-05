{{ config(materialized='table', post_hook=local_table_statistics()) }}

with available as (
    select *, row_number() over (
        partition by employer_id,effective_on order by record_version desc,_received_at desc
    ) as version_order
    from {{ ref('stg_hris__employer_history') }}
    where _received_at <= {{ knowledge_at() }} and recorded_at <= {{ knowledge_at() }}
), history as (
    select employer_id, effective_on, region, record_version, _received_at,_record_id,_checkpoint,_file_id,
           lead(effective_on) over (partition by employer_id order by effective_on) as expires_on
    from available where version_order=1
), versions as (
    select * from history
    union all
    select e.employer_id,e.onboarded_on,e.region,1,e._received_at,e._record_id,e._checkpoint,e._file_id,cast(null as date)
    from {{ ref('stg_hris__employers') }} e
    where e._received_at <= {{ knowledge_at() }}
      and not exists (select 1 from history h where h.employer_id=e.employer_id)
)
select {{ key(['h.employer_id', date_key('h.effective_on'), 'h.record_version']) }} as employer_key,
       h.employer_id,e.employer_name,e.industry,h.region,h.effective_on,h.expires_on,
       h.expires_on is null as is_current, h.record_version,h._received_at,h._record_id,h._checkpoint,h._file_id,
       e.administrative_fee_arrangement as observed_fee_arrangement
from versions h
join {{ ref('stg_hris__employers') }} e
  on h.employer_id=e.employer_id and e._received_at <= {{ knowledge_at() }}
