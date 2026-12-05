# Dimensional modeling

The star fits one analytical question per grain. Natural source keys have business meaning. Deterministic surrogate keys are MD5 of ordered, length-prefixed strings with a distinct null marker. Keys use integral identifiers and canonical numeric date keys where possible. Each model declares its grain in YAML. Source transaction references remain degenerate identifiers, including election, case and coverage IDs.

```mermaid
erDiagram
  DIM_DATE ||--o{ FACT_COVERAGE_MONTHLY : month_open
  DIM_EMPLOYER o|--o{ FACT_COVERAGE_MONTHLY : employer_version
  DIM_EMPLOYEE o|--o{ FACT_COVERAGE_MONTHLY : employee_version
  DIM_ORGANIZATION o|--o{ FACT_COVERAGE_MONTHLY : assignment
  DIM_PLAN ||--o{ FACT_COVERAGE_MONTHLY : applicable_plan
  DIM_BENEFIT_CATEGORY ||--o{ FACT_COVERAGE_MONTHLY : category
  DIM_COVERAGE_TIER ||--o{ FACT_COVERAGE_MONTHLY : tier
  FACT_COVERAGE_MONTHLY ||--o| FACT_PREMIUM_OBLIGATION : insured_coverage
  DIM_PLAN_RATE o|--o{ FACT_PREMIUM_OBLIGATION : applicable_rate
```

| Dimension | Natural version grain and history policy |
| --- | --- |
| Date | One calendar date, keyed by YYYYMMDD |
| Employer | Employer and observed effective start, with source version and region at the declared cutoff |
| Employee | Employee and employment-event version selected per effective day, including transitions and organization assignment |
| Organization | One observed organization identity. Department attributes reflect the observed master, and changes in employee assignment are historical in the employee dimension |
| Plan | One plan business identity and source effective start. Plan definitions are source intervals. Rate history lives separately |
| Plan rate | Plan, tier and effective start with highest visible recorded version |
| Carrier | One observed carrier identity |
| Benefit category | One observed plan category |
| Coverage tier | Employee, family or structurally optional unknown |
| Billing location | Employer and billing location |

Employee and employer dimensions use Type 2 business-effective intervals as known at the configured cutoff. Receipt and source recording determine visibility before ranking. Intervals are half-open. Late termination closes a prior effective segment only after the termination observation is available. Rate revisions retain their original effective dates in warehouse source rows. The mart chooses the visible version without pretending to recreate a changed master attribute that was never observed. Employer fee arrangement is the visible snapshot attribute, while employer region changes are historical. Organization and carrier registers are Type 1 observations. Plan metadata comes from bounded source definitions, and rate changes have a distinct Type 2 schedule grain. dbt observation-time snapshots would describe a different clock and are intentionally unused.

| Fact | Grain and behavior |
| --- | --- |
| Enrollment event | One election identity and version, append-version transaction |
| Coverage monthly | One visible coverage identity on service-month opening at the configured cutoff, periodic snapshot |
| Premium obligation | One insured coverage month with applicable effective pricing or a missing-rate state |
| Carrier invoice line | One coverage and service month, observed source transaction |
| Administration billing line | One employer, employee, service month and fee type |
| Payroll item | One coverage, service month and installment |
| Financial adjustment | One identified source adjustment with independent service and posting months |
| Operational case | One case with observed creation, resolution and duration, an accumulating lifecycle view |
| Case event | One case and event version |
| Data quality | One scheduled or received file identity |

A coverage-month relation may have no employees or employers available as historical dimension members despite having a valid integrated business key. Preserve that null with lineage. The unknown tier member is only for an optional missing tier, never a surrogate for unresolved required relationships. The deferred queue is outside ordinary facts. Dependent observations have their own bridge-like `int_dependent_coverage` grain and do not multiply premium facts. Include a child count only after grouping at the approved grain.

Additive amounts sum over compatible service, posting or transaction grain. Month-opening headcount and case inventory are semi-additive over time. Ratios and distinct employee counts across benefit slices are non-additive. Financial marts aggregate each input before joining facts. The reporting models use an explicit `start_month`, exclusive `end_month`, and independent UTC `knowledge_at` cutoff.
