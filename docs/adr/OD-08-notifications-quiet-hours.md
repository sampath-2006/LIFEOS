# OD-08: Notification Channels and Quiet-Hour Preferences

- **Status:** Accepted (2026-12-03)
- **SRS Reference:** `OD-08`, `FR-PA-09`, `FR-PA-18`
- **Owner:** Product Owner (Ponduru Sampath Kumar)

## Decision
Support **FCM Push**, **In-App notifications**, and **WhatsApp alerts** (`OD-03`), governed by **user-configurable quiet hours** with an **urgent-bypass option**.

## Implications
- User preferences store quiet-hour window (`start_local`, `end_local`, `timezone`) and per-channel enablement.
- `core/jobs.py` evaluates quiet hours before dispatching non-urgent reminder/briefing notifications and respects device-level notification permission status (`FR-PA-18`).
