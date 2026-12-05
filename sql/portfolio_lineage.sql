-- Use the analytical operator role and the dbt schema from the published development run.
SELECT f.coverage_id,f.service_month,f.amount_cents,f._record_id AS record_id,
       s.file_id,s.checksum,c.checkpoint,c.ingestion_run
FROM :"analytics_schema".fact_carrier_invoice_line f
JOIN audit.source_files s ON (f._checkpoint,f._file_id)=(s.checkpoint,s.file_id)
JOIN audit.checkpoints c USING(checkpoint)
WHERE f.service_month='2023-03-01'
ORDER BY f.coverage_id LIMIT 1;

SELECT service_month,sum(invoiced_premium_cents) AS carrier_invoice_cents
FROM :"analytics_schema".mart_billing_intelligence
WHERE service_month='2023-03-01' GROUP BY service_month;
