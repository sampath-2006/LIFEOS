# OD-09: Data Retention, Export, and Deletion Policy

- **Status:** Accepted (2026-12-03)
- **SRS Reference:** `OD-09`, `§5.2`, `SEC-08`, `SEC-09`, `SEC-12`
- **Owner:** Product Owner (Ponduru Sampath Kumar)

## Decision
- **Retention:** **90-day retention** for conversational chat history and redacted audit/LLM telemetry logs.
- **Export:** Provide **JSON user data export** covering user-scoped records.
- **Deletion:** Perform **immediate hard-delete** of user data, tokens, and agent state upon user account deletion.

## Implications
- Scheduled `ARQ` cleanup job purges expired chat/audit records older than 90 days.
- Account deletion triggers synchronous OAuth token revocation where supported plus cascading hard-delete across PostgreSQL, Redis checkpoints, and S3/MinIO objects.
