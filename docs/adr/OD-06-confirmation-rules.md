# OD-06: Confirmation Rules for Consequential Actions

- **Status:** Accepted (2026-12-03)
- **SRS Reference:** `OD-06`, `FR-PA-04`, `FR-PA-12`, `FR-PA-14`, `SEC-07`
- **Owner:** Product Owner (Ponduru Sampath Kumar)

## Decision
Always require **explicit user confirmation** on the backend before executing:
1. Sending any email (`FR-PA-12`)
2. Making or cancelling any appointment booking (`FR-PA-14`)
3. Deleting or rescheduling existing calendar events (`FR-PA-04`)

## Implications
- Enforced deterministically via the backend Policy & Confirmation Gate (`pending_confirmations` + LangGraph interrupt), never by LLM prompt alone (`§6.3`).
- Email drafts, task CRUD, and read/search queries execute without a blocking confirmation card.
