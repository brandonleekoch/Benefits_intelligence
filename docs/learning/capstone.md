# Capstone · Defend one monthly carrier metric

Use the validated development publication, a local operator connection and a disposable dbt target for model changes. Use March 2023 and pin knowledge to March 1, 2024 UTC. The exercises are for independent practice.

1. Inspect the carrier-line contract and list required fields and the business key.
2. State the warehouse record grain, staging grain and business mart grain.
3. Identify a real synthetic ingestion quality issue. Report the declared record outcome and checkpoint context, without reading anomaly truth.
4. Query accepted carrier records in PostgreSQL and trace one file and checkpoint.
5. Add a small dbt model to aggregate carrier lines using the existing fact.
6. Add a data test that fails on duplicate employer-month output. Run the model and test.
7. Reconcile its exact cents against the existing billing mart and the dashboard.
8. Explain an original versus corrected premium and which dates drive the comparison.
9. Use the model manifest to trace the carrier fact into the published mart.
10. Demonstrate the pinned Billing page and the separately labeled controlled reconciliation fixture.

Submit your SQL, the selected profile and run, command results and a short explanation of why preliminary evidence cannot establish a supported financial discrepancy. See the [separate worked approach](capstone_solution.md) after attempting the task.
