select
    amount_cents,
    carrier_id,
    coverage_id,
    employer_id,
    posting_month,
    reason,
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
from {{ source('carrier', 'carrier_adjustments') }}
