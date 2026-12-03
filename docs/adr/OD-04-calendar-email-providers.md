# OD-04: Initial Calendar and Email Providers

- **Status:** Accepted (2026-12-03)
- **SRS Reference:** `OD-04`, `§4.2`, `FR-PA-03`–`06`, `FR-PA-10`–`12`
- **Owner:** Product Owner (Ponduru Sampath Kumar)

## Decision
Support **Google Calendar and Gmail only** for the first release (`v1`), accessed strictly through provider-neutral interfaces (`app/integrations/base.py`).

## Implications
- Other providers (e.g., Microsoft 365 / Outlook) are deferred without blocking v1, while neutral adapter contracts preserve clean extensibility (`NFR-06`).
- OAuth 2.0 scopes follow least privilege (`SEC-06`) and Google verification requirements.
