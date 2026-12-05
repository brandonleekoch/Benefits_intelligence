# Business intelligence architecture

Flask and Jinja render read-only synthetic benefits analytics from validated runs. Responsive CSS and native canvas charts provide charts, hover values and series controls. The isolated BI dependency lock keeps Spark and dbt outside the demo environment.

```mermaid
flowchart LR
  W[PostgreSQL warehouse] --> M[dbt marts]
  W --> R[Reconciliation and audit evidence]
  M --> P[Run-pinned publication]
  R --> P
  P --> F[Full mode read-only PostgreSQL]
  P --> E[Versioned aggregate export]
  E --> D[Portfolio demo]
  F --> U[Enterprise analytics interface]
  D --> U
  P -. prepared datasets .-> Q[Future QuickSight]
  S[Prepared Snowflake reporting] -. connectivity .-> Q
```

Publication requires a succeeded pipeline and reconciliation evaluation, a complete passing dbt build and matching manifest and run-results invocation IDs. It verifies schema, database and latest imported dbt invocation. Publish immediately after the designated pipeline while its materializations still reflect that invocation. A repeatable-read snapshot captures bounded result sets. Replaying a published run returns the existing data. Full mode queries the immutable PostgreSQL publication by parameterized run ID and caches sections by immutable context. Its reader has connection and statement timeouts and access limited to curated tables. It serves one warehouse database per instance.

The demo verifies version, file checksum, context and row counts. It contains clipped source lineage and excludes full exception evidence and detailed historical versions. A separate checksum-verified fixture artifact contains measured complete-evidence examples. Neither mode queries clean reference or anomaly truth.

Monthly point-in-time metrics select one employer-month slice. Trends use the published date domain. Changing a month leaves knowledge and publication fixed. Billing flows and overlapping reconciliation rules stay separate. The authoritative marts and reconciliation outputs supply cents and evidence. Unavailable amounts remain null.

Run the publisher and app with separate credentials. The app binds to loopback and has no authentication or employer-level security. An approved shared deployment would require authentication, dataset allowlists and verified employer access.
