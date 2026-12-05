select
    case_id,
    event_type,
    record_version,
    {{ utc_timestamp('recorded_at') }} as recorded_at,
    service_month,
    _file_id,
    _checkpoint,
    _checksum,
    _run_id,
    _schema_version,
    _record_id,
    _record_version,
    {{ utc_timestamp('_received_at') }} as _received_at,
    {{ utc_timestamp('_ingested_at') }} as _ingested_at,
    {{ utc_timestamp('_loaded_at') }} as _loaded_at
from {{ source('operations', 'case_events') }}
