# Architecture Decision Records (ADRs)

Approved Product Owner & Technical Baseline decisions resolving SRS §12 Open Decisions (`OD-01`–`OD-12`) prior to Phase 1/2/3 implementation.

| ID | Decision | Status | File |
| :--- | :--- | :--- | :--- |
| OD-01 | Full voice input (STT) and TTS output in v1 | Accepted | [OD-01-voice-io.md](OD-01-voice-io.md) |
| OD-02 | Reactive + opt-in daily/weekly briefing and conflict alerts | Accepted | [OD-02-proactive-planning.md](OD-02-proactive-planning.md) |
| OD-03 | Two-way WhatsApp conversational channel in v1 | Accepted | [OD-03-whatsapp-messaging.md](OD-03-whatsapp-messaging.md) |
| OD-04 | Google Calendar + Gmail only for v1 | Accepted | [OD-04-calendar-email-providers.md](OD-04-calendar-email-providers.md) |
| OD-05 | Places discovery (Google Maps) + 1 sandbox/partner booking flow in v1 | Accepted | [OD-05-booking-scope.md](OD-05-booking-scope.md) |
| OD-06 | Always require explicit confirmation for email send, bookings/cancels, calendar delete/reschedule | Accepted | [OD-06-confirmation-rules.md](OD-06-confirmation-rules.md) |
| OD-07 | Multiple Google calendars under 1 Google account, single Gmail mailbox in v1 | Accepted | [OD-07-multi-calendar-mailbox.md](OD-07-multi-calendar-mailbox.md) |
| OD-08 | FCM Push + In-App + WhatsApp alerts with user-configurable quiet hours & urgent bypass | Accepted | [OD-08-notifications-quiet-hours.md](OD-08-notifications-quiet-hours.md) |
| OD-09 | 90-day chat/audit retention, JSON data export, immediate hard-delete on account deletion | Accepted | [OD-09-data-retention-deletion.md](OD-09-data-retention-deletion.md) |
| OD-10 | Approve SDD stack (Kotlin/Compose, FastAPI, LangGraph, Postgres+pgvector, Redis/ARQ, S3/MinIO, Docker) | Accepted | [OD-10-tech-stack-approval.md](OD-10-tech-stack-approval.md) |
| OD-11 | Dual-tier Groq configuration (`openai/gpt-oss-120b` + fast routing model) via `BaseLLMProvider` | Accepted | [OD-11-groq-model-selection.md](OD-11-groq-model-selection.md) |
| OD-12 | Android 9+ (API 28), <2.5s non-tool P95 latency, 99.5% availability, RPO 24h / RTO 4h | Accepted | [OD-12-baseline-slos.md](OD-12-baseline-slos.md) |
