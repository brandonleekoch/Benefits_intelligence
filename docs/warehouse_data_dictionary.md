# Warehouse data dictionary

Tables in `warehouse` use the corresponding Milestone 1 dataset and its candidate key as the natural primary key. The primary key enforces uniqueness. Source identifiers remain source keys. Compound keys retain their original grain and include `record_version` where appropriate. Tables load through bounded bulk COPY and checkpoint transactions. Records with missing parents or a deferred staging disposition enter the dependency queue before integration.

Monetary fields ending in `_cents` are signed integer US cents. Dates are business dates except receipt and load times, which use UTC timestamps. `service_month` describes the month being billed; `posting_month` describes the accounting month of credits or reversals. Listed nullable fields mirror the source contract. All other typed input fields are required.

## arrangements

Billing terms. Grain is employer arrangement snapshot. Source is `billing.arrangements`.

- Natural primary key `employer_id`.
- Reference relationships `employer_id → employers.employer_id`.
- Dates and source timestamps `effective_on`.
- Nullable source fields —.
- Currency fields `monthly_account_plan_cents`, `monthly_admin_cents`.

## billing_adjustments

Retroactive administrative charges. Grain is employer employee service-month adjustment. Source is `billing.billing_adjustments`.

- Natural primary key `employer_id`, `employee_id`, `service_month`.
- Reference relationships `employee_id → employees.employee_id`, `employer_id → employers.employer_id`.
- Dates and source timestamps `posting_month`, `service_month`.
- Nullable source fields —.
- Currency fields `amount_cents`.

## billing_invoices

Administrative invoice totals. Grain is employer and service month. Source is `billing.billing_invoices`.

- Natural primary key `employer_id`, `service_month`.
- Reference relationships `employer_id → employers.employer_id`.
- Dates and source timestamps `issued_at`, `service_month`.
- Nullable source fields —.
- Currency fields `amount_cents`.

## billing_lines

Administrative charges and fee classes. Grain is employer, employee, service month, and fee type. Source is `billing.billing_lines`.

- Natural primary key `employer_id`, `employee_id`, `service_month`, `fee_type`.
- Reference relationships `employee_id → employees.employee_id`, `employer_id → employers.employer_id`.
- Dates and source timestamps `service_month`.
- Nullable source fields —.
- Currency fields `amount_cents`.

## billing_locations

Billing routing. Grain is employer and billing location. Source is `billing.billing_locations`.

- Natural primary key `employer_id`, `billing_location`.
- Reference relationships `employer_id → employers.employer_id`.
- Dates and source timestamps —.
- Nullable source fields —.
- Currency fields —.

## carrier_adjustments

Premium credits and corrections. Grain is coverage and service-month adjustment. Source is `carrier.carrier_adjustments`.

- Natural primary key `coverage_id`, `service_month`.
- Reference relationships `carrier_id → carriers.carrier_id`, `coverage_id → coverage.coverage_id`, `employer_id → employers.employer_id`.
- Dates and source timestamps `posting_month`, `service_month`.
- Nullable source fields —.
- Currency fields `amount_cents`.

## carrier_categories

Carrier product availability. Grain is carrier and benefit category. Source is `carrier.carrier_categories`.

- Natural primary key `carrier_id`, `category`.
- Reference relationships `carrier_id → carriers.carrier_id`.
- Dates and source timestamps —.
- Nullable source fields —.
- Currency fields —.

## carrier_coverage

Coverage reported to carriers. Grain is carrier coverage identity and record version. Source is `carrier.carrier_coverage`.

- Natural primary key `coverage_id`, `record_version`.
- Reference relationships `carrier_id → carriers.carrier_id`, `coverage_id → coverage.coverage_id`, `employee_id → employees.employee_id`, `employer_id → employers.employer_id`, `plan_id → plans.plan_id`.
- Dates and source timestamps `effective_on`, `expires_on`, `recorded_at`.
- Nullable source fields —.
- Currency fields —.

## carrier_invoices

Carrier invoice totals. Grain is employer, carrier, and service month. Source is `carrier.carrier_invoices`.

- Natural primary key `employer_id`, `carrier_id`, `service_month`.
- Reference relationships `carrier_id → carriers.carrier_id`, `employer_id → employers.employer_id`.
- Dates and source timestamps `issued_at`, `service_month`.
- Nullable source fields —.
- Currency fields `amount_cents`.

## carrier_lines

Carrier premium billing detail. Grain is coverage and service month. Source is `carrier.carrier_lines`.

- Natural primary key `coverage_id`, `service_month`.
- Reference relationships `carrier_id → carriers.carrier_id`, `coverage_id → coverage.coverage_id`, `employee_id → employees.employee_id`, `employer_id → employers.employer_id`, `plan_id → plans.plan_id`.
- Dates and source timestamps `service_month`.
- Nullable source fields —.
- Currency fields `amount_cents`.

## carriers

Carrier registry. Grain is carrier snapshot. Source is `carrier.carriers`.

- Natural primary key `carrier_id`.
- Reference relationships —.
- Dates and source timestamps —.
- Nullable source fields —.
- Currency fields —.

## case_events

Operations change tracking. Grain is case and record version. Source is `operations.case_events`.

- Natural primary key `case_id`, `record_version`.
- Reference relationships `case_id → cases.case_id`.
- Dates and source timestamps `recorded_at`, `service_month`.
- Nullable source fields —.
- Currency fields —.

## cases

Operations case registry. Grain is case snapshot. Source is `operations.cases`.

- Natural primary key `case_id`.
- Reference relationships `employee_id → employees.employee_id`, `employer_id → employers.employer_id`.
- Dates and source timestamps `created_at`, `resolved_at`, `service_month`.
- Nullable source fields `resolved_at`.
- Currency fields —.

## coverage

Enrollment coverage intervals. Grain is coverage identity and record version. Source is `enrollment.coverage`.

- Natural primary key `coverage_id`, `record_version`.
- Reference relationships `election_id → elections.election_id`, `employee_id → employees.employee_id`, `employer_id → employers.employer_id`, `plan_id → plans.plan_id`.
- Dates and source timestamps `effective_on`, `event_at`, `expires_on`, `recorded_at`, `updated_at`.
- Nullable source fields —.
- Currency fields —.

## dependent_coverage

Covered dependent participation. Grain is coverage and dependent. Source is `enrollment.dependent_coverage`.

- Natural primary key `coverage_id`, `dependent_id`.
- Reference relationships `coverage_id → coverage.coverage_id`, `dependent_id → dependents.dependent_id`.
- Dates and source timestamps `effective_on`, `expires_on`.
- Nullable source fields —.
- Currency fields —.

## dependents

Employee dependents. Grain is dependent snapshot. Source is `enrollment.dependents`.

- Natural primary key `dependent_id`.
- Reference relationships `employee_id → employees.employee_id`.
- Dates and source timestamps `effective_on`, `expires_on`.
- Nullable source fields `expires_on`.
- Currency fields —.

## elections

Employee decisions and corrections. Grain is election identity and record version. Source is `enrollment.elections`.

- Natural primary key `election_id`, `record_version`.
- Reference relationships `employee_id → employees.employee_id`, `employer_id → employers.employer_id`, `plan_id → plans.plan_id`.
- Dates and source timestamps `effective_on`, `event_at`, `recorded_at`, `updated_at`.
- Nullable source fields `tier`.
- Currency fields —.

## eligibility

Eligibility over time. Grain is employee and effective date. Source is `employer_hris.eligibility`.

- Natural primary key `employee_id`, `effective_on`.
- Reference relationships `employee_id → employees.employee_id`, `employer_id → employers.employer_id`.
- Dates and source timestamps `effective_on`, `expires_on`.
- Nullable source fields `expires_on`.
- Currency fields —.

## employees

Employee registry. Grain is employee snapshot. Source is `employer_hris.employees`.

- Natural primary key `employee_id`.
- Reference relationships `employer_id → employers.employer_id`, `organization_id → organization.organization_id`.
- Dates and source timestamps `eligibility_on`, `hired_on`, `terminated_on`.
- Nullable source fields `terminated_on`.
- Currency fields `annual_compensation_cents`.

## employer_history

Employer organizational changes. Grain is employer and record version. Source is `employer_hris.employer_history`.

- Natural primary key `employer_id`, `record_version`.
- Reference relationships `employer_id → employers.employer_id`.
- Dates and source timestamps `effective_on`, `expires_on`, `recorded_at`.
- Nullable source fields `expires_on`.
- Currency fields —.

## employers

Employer registry. Grain is employer snapshot. Source is `employer_hris.employers`.

- Natural primary key `employer_id`.
- Reference relationships —.
- Dates and source timestamps `onboarded_on`.
- Nullable source fields —.
- Currency fields —.

## employment_events

Employment and organization changes. Grain is employment event and record version. Source is `employer_hris.employment_events`.

- Natural primary key `employment_event_id`, `record_version`.
- Reference relationships `employee_id → employees.employee_id`, `employer_id → employers.employer_id`, `organization_id → organization.organization_id`.
- Dates and source timestamps `effective_on`, `event_at`, `recorded_at`, `updated_at`.
- Nullable source fields —.
- Currency fields —.

## enrollment_events

Enrollment lifecycle events. Grain is employee and effective date. Source is `enrollment.enrollment_events`.

- Natural primary key `employee_id`, `effective_on`.
- Reference relationships `employee_id → employees.employee_id`.
- Dates and source timestamps `effective_on`, `recorded_at`.
- Nullable source fields —.
- Currency fields —.

## organization

Employer organization registry. Grain is organization snapshot. Source is `employer_hris.organization`.

- Natural primary key `organization_id`.
- Reference relationships `employer_id → employers.employer_id`.
- Dates and source timestamps —.
- Nullable source fields —.
- Currency fields —.

## pay_periods

Payroll reporting calendar. Grain is employer, service month, and installment. Source is `payroll.pay_periods`.

- Natural primary key `employer_id`, `service_month`, `installment`.
- Reference relationships `employer_id → employers.employer_id`.
- Dates and source timestamps `effective_on`, `expires_on`, `service_month`.
- Nullable source fields —.
- Currency fields —.

## payroll_adjustments

Retroactive payroll charges and credits. Grain is coverage and service-month adjustment. Source is `payroll.payroll_adjustments`.

- Natural primary key `coverage_id`, `service_month`.
- Reference relationships `coverage_id → coverage.coverage_id`, `employee_id → employees.employee_id`, `employer_id → employers.employer_id`.
- Dates and source timestamps `posting_month`, `service_month`.
- Nullable source fields —.
- Currency fields `amount_cents`.

## payroll_items

Payroll employee and employer amounts. Grain is coverage, service month, and installment. Source is `payroll.payroll_items`.

- Natural primary key `coverage_id`, `service_month`, `installment`.
- Reference relationships `coverage_id → coverage.coverage_id`, `employee_id → employees.employee_id`, `employer_id → employers.employer_id`, `plan_id → plans.plan_id`.
- Dates and source timestamps `service_month`.
- Nullable source fields —.
- Currency fields `contribution_cents`, `deduction_cents`.

## plans

Employer plan and carrier assignments. Grain is plan snapshot with a business interval. Source is `enrollment.plans`.

- Natural primary key `plan_id`.
- Reference relationships `carrier_id → carriers.carrier_id`, `employer_id → employers.employer_id`.
- Dates and source timestamps `effective_on`, `expires_on`.
- Nullable source fields `carrier_id`.
- Currency fields —.

## rates

Plan premium schedules and corrections. Grain is plan, tier, effective date, and record version. Source is `enrollment.rates`.

- Natural primary key `plan_id`, `tier`, `effective_on`, `record_version`.
- Reference relationships `plan_id → plans.plan_id`.
- Dates and source timestamps `effective_on`, `expires_on`, `recorded_at`.
- Nullable source fields —.
- Currency fields `total_cents`.

## Common metadata

`_source`, `_dataset`, `_file_id`, `_checksum`, `_run_id`, `_received_at`, `_ingested_at`, `_schema_version`, `_record_id`, `_record_version`, `_payload_hash`, `_checkpoint`, `_extensions`, and `_loaded_at` preserve ingestion identity, exact payload identity, compatible extensions and warehouse insertion. File lineage joins `(_checkpoint,_file_id)` to `audit.source_files`, and then to `audit.checkpoints`. Single-column source references with a unique target are enforced as physical foreign keys. Other versioned business-key references are enforced by loader lookups. See the [field contracts](../src/benefits_intelligence/contracts.json) for exact allowed values.

## Control and analytical views

| Object | Grain and purpose |
| --- | --- |
| `audit.schema_revision`, `audit.source_binding` | One configuration record per database |
| `audit.checkpoints` | One published ingestion bundle |
| `audit.source_files` | One originating file in a checkpoint |
| `audit.attempts` | One load or resolution attempt |
| `audit.dependencies` | One deferred source record per checkpoint/file/key, with original and current rules |
| `audit.conflicts` | One conflicting observation per attempted load |
| `audit.historical_issues` | One observation and rule per historical exception |
| `warehouse.carrier_monthly`, `warehouse.carrier_header_residuals` | One employer, carrier and service month |
| `warehouse.admin_monthly` | One employer, service month and fee type |
| `warehouse.payroll_monthly` | One employer, service month, funding type and installment |
| `warehouse.financial_adjustments` | Source adjustment observations with both service and posting dates |
| `history.coverage_as_of`, `history.premiums_as_of` | One visible coverage identity at business date and knowledge cutoff |
