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
