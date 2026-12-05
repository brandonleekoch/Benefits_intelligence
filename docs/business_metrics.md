# Business metrics

Use the first day of a service month for coverage and eligibility, calendar month boundaries for case flows, and the configured UTC `knowledge_at` to determine source visibility. The universe consists of committed warehouse observations. Source completeness is separately tested because unresolved or absent observations can understate business activity. Metric suffix `_cents` means exact integer USD cents.

| Metric and model | Grain and formula | Interpretation and inclusion |
| --- | --- | --- |
| Employer groups, executive | One employer per month with a visible effective employer interval | Sum observed group flags across the same month |
| Active headcount, eligibility | Distinct active employee IDs at month opening within employer | Visible historical employment intervals only. Semi-additive over time |
| Eligible employees, enrollment | Distinct active employees with an overlapping eligible interval | Denominator for enrollment rate. Pending dependencies count separately |
| Covered employees, enrollment | Distinct employees with visible coverage in any category | Do not sum segment counts or distinct counts over time |
| Covered eligible employees, enrollment | Distinct active eligible employees also covered in month | Numerator is the intersection with the denominator |
| Observed enrollment rate, enrollment | Covered eligible employees divided by eligible employees | Null where the denominator is absent or zero. Evidence status remains visible. Recompute at the consumer's desired grain |
| Election activity, enrollment | Distinct latest-known election identities by effective month | Includes known elected and waived decisions. Separate counts flag annual and qualifying-life events |
| Coverage months and tier mix, enrollment mix | Count existing coverage identities by employer, month, category and tier | Each segment may share employee identities with other segments |
| Coverage changes, eligibility | Count visible interval commencements and exclusive expirations in reporting month | Enrollment intervals reflect source changes. A late employment notice is separately respected by coverage selection |
| Expected premium, premium obligation and billing | Sum effective insured rates by coverage month | Excludes account-funded plans. Missing rate stays null and contributes an unpriced obligation |
| Employee and employer allocation, billing | Employer cents are floor of rate times employer percentage divided by 100. Employee gets the remainder | Only insured premiums. Exact allocation should sum to the obligation |
| Carrier-invoiced premium, billing | Sum committed carrier line cents collapsed to employer/month | Carrier header totals are separate controls. Missing line data remains null |
| Administration billed fees, billing | Sum administrative line cents, split into administration and account plan fees | Measures observed billed charges. Revenue recognition and cash collection are out of scope |
| Payroll deductions and contributions, billing | Sum installments by employer, month and observed funding | Employee deductions and employer contributions stay separate. Account funding stays separate from insurance |
| Credits and reversals, adjustment posting | Sum observed signed amounts by employer, adjustment source, service month and posting month | Posting-month activity may relate to an earlier coverage period. Do not subtract adjustments twice |
| Preliminary financial residual, billing | Observed carrier line cents minus visible expected premiums | Both operands required. With incomplete data the result is a partial-evidence residual |
| Supported comparison residual, billing | Same arithmetic, gated by available required inputs and no unpriced obligations | Evidence-supported preliminary reconciliation. It is never classified as a confirmed loss |
| Cases opened and resolved, operational | Count creation and resolution events in their own calendar period, grouped by employer and category | Creation and resolution cohorts differ |
| Open at month end and resolution time, operational | Cases active immediately before following month. Average seconds is resolved duration sum divided by cases resolved in the month | Inventory is semi-additive. Compute a weighted average across buckets |
| Expected, received, missing and late files, observability | Count file identities by source/dataset/reporting period from the operational ledger | Expected means scheduled and due at the observation cutoff. Receipts and corrections can exceed schedule count. Replays are counted separately |
| Accepted, deferred, quarantine and suppression, observability | Sum committed quality outcomes for visible files | Outcome totals reconcile for classified rows. The accepted field is staging acceptance. Warehouse presence and unresolved counts supplement it |
| Unresolved record reasons, unresolved relationships | Count distinct dependencies by source, dataset, period, employer where attributable, and rule | Multiple reasons can apply to a row. Do not sum reason counts for a unique record total |

The premium comparison checks carrier line evidence for the period and conservatively requires all five master sources, required monthly coverage/election/rate/employment feeds and no observed relevant history gaps in the modeled corpus. There are independent payroll and administration completeness states. A historical pending file may become available after the current observed snapshot is refreshed. Structural validation can pass even while legitimate discrepancies remain visible.

## Reconciliation and monitoring metrics

| Metric | Model and grain | Definition |
|---|---|---|
| Supported overbilling and underbilling | reconciliation.financial_exposure by rule, run, employer, carrier and month | Positive and negative signed cents summarized separately as magnitudes |
| Supported net and gross variance | Same exposure grain | Sum signed cents for net and absolute cents for gross. Carrier header controls contribute no exposure |
| Preliminary residual | Same exposure grain | Signed difference when both amounts exist but rule evidence is incomplete. Null when no comparable amount exists |
| Unavailable comparisons | reconciliation.results, run and classified comparison | Count grains with missing required amounts. Employer-month placeholders represent evidence gaps |
| Open and resolved inventory | reconciliation.exception_inventory, stable exception ID | Count distinct identities by current status. Age is days from first detection |
| Obligation correction | reconciliation.retroactive_adjustments, rule, run, employer, carrier, month and outcome | Revised less original expected cents where both amounts are known. Posted adjustments remain a distinct measure |
| Pipeline freshness | reconciliation observability, local warehouse | Elapsed execution-clock time from the latest successful pipeline |
| Due delivery completion | Same report, source, dataset and period | Scheduled files received by cutoff divided by scheduled files due by cutoff. General receipt counts include unscheduled deliveries |

Financial charts need one run, one compatible financial rule grain and an explicit evidence outcome filter. Drill through employer, carrier, service month and exception ID. All monetary amounts are synthetic cents. See [reconciliation rules](reconciliation_rules.md) for evidence precedence and deduplication.

## BI semantic interface

Every BI projection retains the publication run and its knowledge cutoff. Apply one service month for population and inventory KPIs. A date filter within a publication changes the view, and a different knowledge cutoff requires a different validated run.

| BI metric | Identifier and source | Grain and aggregation |
|---|---|---|
| Observed employer groups | observed_employer_groups from mart_executive_intelligence | One employer flag per month. Sum only within a month |
| Population and participation | observed_active_employees, eligible_employees, covered_employees and covered_eligible_employees from the executive and enrollment marts | Distinct employer-month source counts. Divide covered eligible by eligible across comparable employer groups and use null for no denominator |
| Coverage mix | coverage_months from mart_enrollment_mix | Employer, month, category and tier. Sum coverage identity-months. Category counts cannot establish the number of unique people |
| Expected and observed premiums | expected_premium_cents and invoiced_premium_cents from mart_billing_intelligence | Employer and service month. Carrier detail exposes invoices at employer-carrier-month grain without introducing expected premium cross-joins |
| Insurance and account contributions | insurance_deduction_cents, insurance_contribution_cents, account_deduction_cents and account_contribution_cents from the billing mart | Separate flows, additive cents within compatible slices. Amounts of unknown completeness remain marked and missing amounts remain null |
| Adjustments | adjustment_cents from mart_adjustment_posting | Employer, service month, posting month and source. Use source-specific trends |
| Open and resolved operations | opened_cases, resolved_cases, open_at_month_end and resolution_seconds from mart_operational_intelligence | Employer, month and category. Divide observed resolved-case elapsed seconds by resolved cases. Month-end inventory is nonadditive across months |
| Supported and preliminary exposure | signed_cents, absolute_cents, over_cents and under_cents from reconciliation.published_results | One rule and run with available employer, carrier and evidence filters. Diagnostics excluded from exposure. No eligible monetary observation remains null |
| Delivery and freshness | expected_files, received_files, missing_files, last_receipt and evidence_status from mart_data_observability | Dataset and reporting period. Synthetic receipt time is distinct from recorded processing timestamps |

The reconciliation page can identify groups with all measured differences equal to zero and groups containing nonzero differences using the gross residual. It cannot count individual nonzero identities within a mixed pre-aggregated group. Full-mode record references are bounded and its operational history reports the actual run context.

## Portfolio reading order

Start with the employer-month definitions for population and eligibility. Use the billing and adjustment definitions to choose the transaction grain before comparing money. For discrepancy and exposure, keep one reconciliation rule and one run in scope. A count of zero supported discrepancies is distinct from an unavailable supported amount. The [worked SQL](../sql/bi_examples.sql) and [portfolio lineage example](../sql/portfolio_lineage.sql) connect those conventions to the dashboard.
