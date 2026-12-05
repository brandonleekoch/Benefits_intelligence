# Benefits Intelligence learning curriculum

Start with the demo and learn to explain one number before loading the full local environment. Python 3.12 and uv are sufficient for the demo and generation. Later exercises use Java 17, Spark, PostgreSQL, SQL and the locked dbt and BI environments. Estimates below are independent study estimates, including hands-on time.

| Sequence | Estimated effort | Exercise and checkpoint |
|---|---:|---|
| [1 · Generation](milestone_01.md) | 1–2 hours | Inspect a contract and run a bounded profile. Explain raw and reference rows |
| [2 · Ingestion](milestone_02.md) | 2–3 hours | Inspect checksum, checkpoint and record outcomes. Explain why a record is deferred |
| [3 · Warehouse](milestone_03.md) | 2–3 hours | Query an as-of fact and inspect EXPLAIN. Explain effective and knowledge boundaries |
| [4 · dbt](milestone_04.md) | 2–3 hours | Build an incremental model and check the full-refresh fingerprint. Explain intended model grain |
| [5 · Reconciliation](milestone_05.md) | 2–3 hours | Reproduce net and gross cents. Compare unavailable and zero |
| [6 · BI](milestone_06.md) | 1–2 hours | Match an executive KPI and trace a tested publication |
| [Capstone](capstone.md) | 3–5 hours | Design, test and explain one source-to-dashboard check independently |

Each milestone workbook includes worked solutions. These [SQL starter exercises](../../sql/warehouse_examples.sql), [reconciliation exercises](../../sql/reconciliation_examples.sql), [BI exercises](../../sql/bi_examples.sql) and the runnable Python validation tools link to the live implementation. Work independently first, then compare the [capstone solution](capstone_solution.md).
