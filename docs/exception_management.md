# Exception management

A stable hash identifies each rule, service month and business key. Detection time uses the database execution clock. Run metadata carries the original and revised source knowledge cutoffs. Every published evaluation retains amounts, reason, severity and evidence. Replay appends evaluation history and preserves one exception identity.

Supported discrepancies and conflicting evidence start a case. Preliminary comparisons remain available in the aggregate results. Existing findings can move to awaiting source data when a later comparison loses sufficient evidence. A finding that disappears from the comparison universe keeps its state. A later complete passing comparison resolves an existing finding, and a later supported discrepancy can reopen it. Historical reevaluation appends evidence and leaves newer status unchanged. Superseded cases retain history.

High severity indicates a conflict or a supported absolute variance of at least 10,000 cents. Other supported findings are medium. Awaiting findings use low severity. The CLI sorts by severity, detection date and absolute variance.

    benefits-intelligence reconciliation exceptions --limit 10
    benefits-intelligence reconciliation trace "$EXCEPTION_ID"
    benefits-intelligence reconciliation transition "$EXCEPTION_ID" investigating --reason "Review posted adjustment"

Use trace to link coverage, rates, invoice or payroll records to file, checksum, bundle, checkpoint, ingestion run and warehouse attempt. The trace includes the registry history and scheduled evidence. The result is capped at 40 source rows per dataset and 80 scheduled observations. Consult restricted warehouse tables for a larger investigation. Operator changes require a reason. Resolution requires sufficient later evidence.
