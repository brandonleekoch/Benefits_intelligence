# Data dictionary

The versioned machine-readable dictionary lives in [contracts.json](../src/benefits_intelligence/contracts.json). It lists fields, physical types, nullable columns, keys, relationships and enumerated values for each dataset.

Identifiers are stable synthetic integers. Row keys may combine a business identifier with a record version, a service month, or a pay period. Cents fields are signed integer USD minor units. Service month identifies the obligation, and posting month identifies the period in which an adjustment was processed. A plan ID identifies an employer-specific benefit option across renewals. The plan ID and effective date identify a rate schedule, and a version identifies its revision.
