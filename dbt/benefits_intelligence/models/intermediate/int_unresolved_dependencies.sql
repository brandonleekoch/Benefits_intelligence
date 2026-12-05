select c.dataset,f.source_system,f.reporting_period,{{ audit_employer('d.payload') }} as employer_id,
       d.dependency_id,d.record_id,d.file_id,d.checkpoint,{{ audit_rule_value() }} as missing_relationship
from {{ source('audit','dependencies') }} d
join {{ source('audit','checkpoints') }} c on d.checkpoint=c.checkpoint
join {{ source('audit','source_files') }} f on d.checkpoint=f.checkpoint and d.file_id=f.file_id
{{ audit_rules('d') }}
where d.state='unresolved' and {{ utc_timestamp('d.received_at') }} <= {{ knowledge_at() }}
