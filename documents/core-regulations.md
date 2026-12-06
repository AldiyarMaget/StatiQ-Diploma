# Core Regulations

This regulatory manual establishes the operational procedures, validation lifecycle states, and accounting verification rules governing enterprise reporting package submissions on the StatIQ platform.

## Package Lifecycle

Every reporting package submitted through the Registry Submission Portal or the Reporting Gateway API progresses through a deterministic finite state machine. Operators and integration services must monitor state codes closely to guarantee timely period closure.

### Lifecycle States and Transitions

1. **Draft 010:** Initial working state created when an operator uploads a primary ledger XML or JSON payload. Packages in `Draft 010` may be edited freely, saved across intermediate sessions, and verified using the pre-submission dry-run check without triggering formal registry locks.
2. **Validation:** Automated asynchronous processing state entered immediately after the operator clicks **Submit Package** or transmits a signed request to `POST /api/v1/packages/submit` with a valid `X-Idempotency-Key` header. During `Validation`, the engine verifies structural schema conformance, mandatory contact envelopes, and cross-indicator arithmetic balances.
3. **Approved 020:** Terminal positive state reached when all structural, precision, and cross-ledger checks succeed. Once a package attains `Approved 020`, its balance aggregates are locked into the official reporting period snapshot and an immutable audit event is recorded.
4. **Error 104: Resubmit:** Actionable rejection state entered whenever schema boundary checks, precision constraints, or mandatory balance reconciliations fail during `Validation`.

### Error 104 Handling

If status `104` (`Error 104: Resubmit`) is returned, the package failed automated schema or indicator boundary checks. Do not create a duplicate package identifier when remediating an Error 104 rejection; instead, follow this remediation sequence:

1. Inspect the returned validation findings list to locate the failing `indicatorCode` and `fieldPath`.
2. Correct the balance indicator in accordance with **Article 4.2**, confirming non-negative values and exact two-decimal precision.
3. Verify that organization registration details and both billing and technical contacts remain valid.
4. Re-upload the rectified ledger through the portal or invoke `POST /api/v1/packages/{packageId}/resubmit`, which transitions the package back from `Error 104: Resubmit` into `Validation`.

## Annual Reporting & Verification Cycles

Annual balance reporting packages are submitted once per fiscal year during the open reporting window published in the Reference Calendar Service.

### Article 4.2 Balance Indicator Rules

Under **Article 4.2**, all monetary indicators (`metricValue`) submitted in `ANNUAL_BALANCE` and `QUARTERLY_TAX` packages must obey strict formatting and domain constraints:

- Every monetary metric must be strictly non-negative (`metricValue >= 0.00`) unless the indicator definition explicitly permits signed variance adjustments.
- Monetary quantities must be rounded to exactly two decimal places using half-up banking precision prior to serialization.
- Indicator codes must match the canonical pattern `^[A-Z]{3}_[0-9]{3}$`, and currency codes must conform to ISO-4217 (for example, `KZT`, `USD`, or `EUR`).
- If any line item violates Article 4.2 precision rules, the validation engine immediately halts approval and assigns `Error 104: Resubmit`.

### Comprehensive Ledger Validation and Reconciliation Protocol

Enterprise reporting entities submitting annual balance statements and quarterly tax summaries must complete a comprehensive multi-stage ledger reconciliation protocol before transitioning any working package out of `Draft 010`. Operational specialists begin by extracting trial balance snapshots from their internal accounting sub-ledgers as of midnight UTC on the closing date of the designated reporting period. Every asset, liability, equity, revenue, and expense account must map deterministically to one or more canonical catalog indicators defined in the active taxonomy tree. Unmapped general ledger accounts or deprecated category identifiers automatically cause structural discrepancies during automated ingestion and block progression to `Approved 020`.

Once account mapping is complete, the preparer must reconcile inter-company eliminations and verify that consolidated group totals equal the arithmetic sum of subsidiary trial balances minus verified intra-group transfers. Special attention is required when subsidiary organizations report in foreign currencies: each foreign-denominated sub-ledger balance must be translated into the primary reporting currency using the official closing exchange rate published for the reporting period, while income statement flows use the weighted average period rate specified in the treasury appendix. Translation differences must be isolated inside the dedicated currency reserve indicator rather than absorbed into operating revenue or administrative expense lines. Failure to segregate translation adjustments triggers a cross-balance variance alert and routes the submission directly into `Error 104: Resubmit`.

Before invoking the submission gateway, operators are strongly advised to execute a pre-flight dry-run verification against the validation service. The dry-run engine runs three independent rule families in deterministic order: first, structural envelope verification confirms that the organization profile, legal registration identifier, street address, geographic coordinates, billing contact, and technical contact are all populated and syntactically valid; second, precision and domain checks confirm that every indicator value satisfies Article 4.2 decimal rounding, non-negativity, and canonical code formatting requirements; third, cross-schedule arithmetic assertions verify fundamental accounting identities such as total assets equaling total liabilities plus shareholders equity within a zero-tolerance rounding threshold of one hundredth of a currency unit.

When a package enters `Validation`, the asynchronous worker acquires an idempotent lock keyed by the `X-Idempotency-Key` transaction header and persists an immutable checkpoint in the audit trail. If external registry lookups confirm that the organization holds an active compliance tier and the reporting period window is currently in `OPEN` or `GRACE` status, the worker evaluates all active business rules and writes structured findings for any warning or error condition. Packages exhibiting only non-blocking `WARNING` findings still advance to `Approved 020`, provided the operator acknowledges any variance commentary fields attached to the submission envelope. Conversely, any single `ERROR` finding halts promotion, transitions the lifecycle state to `Error 104: Resubmit`, and preserves the diagnostic payload so integration analysts can inspect exact field paths without re-uploading unaltered schedules.

Following an `Error 104: Resubmit` notification, teams must conduct root-cause verification rather than applying manual overrides to summary lines. If the error originated from a source ERP posting lag, the accounting specialist must post an adjusting journal entry in the source ledger, regenerate the canonical indicator extract, and verify the updated figures via a fresh dry-run check. Only after the dry-run returns zero `ERROR` findings should the specialist submit the rectified payload through the resubmission workflow. Every resubmission increments the internal revision counter on the package record, retains full traceability to prior rejected revisions for statutory audit inspection, and resets the lifecycle status to `Validation`. Once the subsequent automated pass confirms zero discrepancies, the package transitions cleanly to `Approved 020`, triggering downstream archival snapshots and notifying subscribed compliance auditors that the period package is finalized and immutable.
