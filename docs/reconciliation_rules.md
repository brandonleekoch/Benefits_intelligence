# Reconciliation rules

Amounts are exact numeric cents. Signed variance is observed minus expected. Over and under amounts are positive magnitudes for positive and negative signed variances respectively. Invoice controls use header minus lines. Exact-cent equality is the default. The optional tolerance applies to monetary classification.

| Rule | Grain | Comparison | Supporting evidence |
|---|---|---|---|
| CARRIER_PREMIUM | Coverage and service month | Applicable insured rate versus carrier line plus posted adjustment | Foundation and financial feeds, attributed dependencies resolved, eligible plan and rate, matching carrier and employer, and agreement of scoped carrier header and detail |
| CARRIER_HEADER | Employer, carrier and service month | Invoice-line sum versus issued header | Both feeds and employer dependencies assessable. Diagnostic excluded from exposure |
| ADMIN_HEADER | Employer and service month | Administrative and plan fee line sum versus issued header | Both scheduled feeds with scoped dependencies resolved |
| PAYROLL_EMPLOYEE | Coverage and service month | Insured employee obligation versus monthly deductions plus deduction reversals | Coverage and rates, employer identity, both pay periods, payroll and adjustment feeds, and scoped dependencies resolved |
| PAYROLL_EMPLOYER | Coverage and service month | Insured employer obligation versus monthly employer contributions | Same calendar and supporting feeds. Employee reversals remain employee-only |

Scheduled inputs require successful processing, a receipt visible at cutoff, recorded classifications, zero quarantined rows and a committed warehouse file for deliveries with records. Foundation feeds are checked through the service period. Adjustment feeds must cover the current and following month. Attributed unresolved relationships block the respective employer or coverage identity. Unattributable gaps block the impacted rule. Carrier compares against the relevant carrier and employer control. Payroll uses that employer’s installment calendar. A proven absence in a complete scope can establish zero. An unobserved amount in incomplete data remains null.

The outcome precedence is not applicable, conflicting evidence, unresolved dependency when a linked gap leaves one side unknown, unavailable when an amount is unknown, preliminary when both amounts exist but evidence is incomplete, supported discrepancy when a sufficient comparison exceeds the tolerance or has a nonmonetary defect, and reconciled for passing comparisons with sufficient evidence.

Carrier reasons distinguish missing rates or charges, unexpected charges, tier mismatches, ended or waived coverage and corrected obligations. Multiple explanations retain one canonical coverage-level result. An incorrect tier can yield zero financial variance. Ingestion suppresses duplicate invoice records. Header and coverage rules overlap economically, so the header is a diagnostic and contributes no exposure. Select one run and one compatible financial grain. Administration fees, premiums and payroll allocations represent different flows.

The available contracts support administration header controls and preserve fees by type. Independently establishing historical contracted administration rates and credit entitlement remains unavailable. Account-based funding stays separate from insured premium evaluation. Historical adjustment analysis uses posted carrier adjustments and employee deduction reversals. All comparisons and recommendations are synthetic.
