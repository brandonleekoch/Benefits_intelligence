select file_id from {{ ref('fact_data_quality') }}
where (missing and (received or not expected_due))
   or (expected_due and not received and not missing)
   or (late and not received)
   or (warehouse_checkpoint_present and not received)
   or (accepted_records is not null and declared_records <>
       accepted_records+deferred_records+quarantined_records+suppressed_records)
