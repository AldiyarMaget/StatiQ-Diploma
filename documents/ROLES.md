# Role-Based Access Control (RBAC) Matrix

This document defines the authorized enterprise personas, permission boundaries, and operational capabilities enforced across the StatIQ Knowledge Discovery Portal and Reporting Gateway services.

## Role Definitions

| Role Identifier | Primary Persona | Default UI Mode | Primary Responsibilities |
|---|---|---|---|
| `OPERATIONAL_USER` | Business Methodologist / Registry Operator | `User` | Prepare `Draft 010` packages, monitor lifecycle status, and remediate `Error 104` ledger findings. |
| `INTEGRATION_ANALYST` | System Analyst / Backend Integration Engineer | `Analyst` | Inspect OpenAPI contracts, configure idempotency headers, debug `400`/`422` schema payloads, and run dry-run checks. |
| `REGISTRY_ADMIN` | Platform & Calendar Administrator | `Analyst` | Manage reporting period windows (`OPEN`, `GRACE`, `CLOSED`), organization compliance tiers, and indicator catalog definitions. |
| `AUDITOR` | Internal / External Compliance Auditor | `User` | Perform read-only inspection of `Approved 020` packages, review transition trails, and export signed audit archives. |

## Endpoint and Capability Access Matrix

| Capability / API Scope | `OPERATIONAL_USER` | `INTEGRATION_ANALYST` | `REGISTRY_ADMIN` | `AUDITOR` |
|---|---|---|---|---|
| Submit reporting packages (`POST /api/v1/packages/submit`) | Allow (Own Org) | Allow (Sandbox & Prod) | Deny | Deny |
| Resubmit rectified packages (`POST /api/v1/packages/{packageId}/resubmit`) | Allow (Own Org) | Allow (Sandbox & Prod) | Deny | Deny |
| Check package status (`GET /api/v1/packages/{packageId}/status`) | Allow (Own Org) | Allow | Allow | Allow (Read-Only) |
| Execute dry-run validation (`POST /api/v1/validation/dry-run`) | Allow | Allow | Allow | Deny |
| Browse indicators and category tree (`GET /api/v1/catalog/*`) | Allow | Allow | Allow | Allow |
| Manage reporting periods & registry records (`/api/v1/registries/*`) | Read-Only | Read-Only | Full Write | Read-Only |
| Query audit events & create exports (`/api/v1/audit/*`) | Deny | Own Service Logs | Full Access | Full Access |

## Governance and Separation of Duties

### Operational Segregation Rules

- **Submission vs. Administration Separation:** Users holding `REGISTRY_ADMIN` privileges cannot submit or resubmit financial reporting packages on behalf of reporting organizations (`POST /api/v1/packages/submit` and `resubmit` are strictly denied).
- **Auditor Immutability Guarantee:** The `AUDITOR` role is strictly read-only with respect to reporting packages and catalog schemas, retaining write capability solely for requesting asynchronous signed archive exports (`POST /api/v1/audit/exports`).
- **Dual-Persona UI Enforcement:** While `OPERATIONAL_USER` accounts default to `User` mode in the StatIQ assistant (suppressing raw JSON trees), authenticated analysts may switch between `User` and `Analyst` views depending on the troubleshooting task.
