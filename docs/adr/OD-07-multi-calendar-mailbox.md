# OD-07: Multiple Calendars and Mailboxes per User

- **Status:** Accepted (2026-12-03)
- **SRS Reference:** `OD-07`, `FR-PA-03`–`06`, `FR-PA-10`–`12`
- **Owner:** Product Owner (Ponduru Sampath Kumar)

## Decision
Support **multiple Google calendars under a single connected Google account** and a **single Gmail mailbox** per user in `v1`.

## Implications
- `calendar_event_refs` and Google Calendar sync logic must store `provider_calendar_id` (not hardcode `"primary"`).
- Conflict detection (`FR-PA-05`) checks across all user-selected calendars under that Google account.
- Schema design (`integration_connections`) preserves room for multi-account support in future releases.
