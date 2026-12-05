INSERT INTO reconciliation.exceptions
(exception_id,rule,service_month,employer_id,carrier_id,business_key,status,last_known_at,last_run_id)
SELECT exception_id,rule,service_month,employer_id,carrier_id,business_key,new_status,known_at,run_id
FROM pg_temp.registry_changes WHERE old_status IS NULL;

INSERT INTO reconciliation.exception_evaluations
(exception_id,run_id,outcome,reason,severity,expected_cents,observed_cents,signed_cents,absolute_cents,
 original_expected_cents,original_observed_cents,adjustment_cents,evidence)
SELECT exception_id,run_id,outcome,reason,severity,expected_cents,observed_cents,signed_cents,abs(signed_cents),
       original_expected_cents,original_observed_cents,adjustment_cents,
       evidence
FROM pg_temp.registry_changes;

INSERT INTO reconciliation.status_history(exception_id,run_id,from_status,to_status,reason)
SELECT exception_id,run_id,old_status,new_status,reason
FROM pg_temp.registry_changes WHERE current_evaluation AND old_status IS DISTINCT FROM new_status;

UPDATE reconciliation.exceptions e SET
       status=c.new_status,last_known_at=c.known_at,last_run_id=c.run_id,last_evaluated_at=clock_timestamp(),
       resolved_at=CASE WHEN c.new_status='resolved' THEN coalesce(e.resolved_at,clock_timestamp()) END
FROM pg_temp.registry_changes c WHERE e.exception_id=c.exception_id AND c.current_evaluation
 AND NOT (c.old_status='resolved' AND c.new_status='resolved' AND c.outcome<>'reconciled');
