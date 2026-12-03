# OD-03: Messaging Service Integration (WhatsApp)

- **Status:** Accepted (2026-12-03)
- **SRS Reference:** `OD-03`, `FR-PA-01`, `SEC-01`, `SEC-03`, `SEC-07`
- **Owner:** Product Owner (Ponduru Sampath Kumar)

## Decision
Include a **two-way WhatsApp conversational channel** in `v1` via official provider APIs (WhatsApp Business Cloud API), subject to Meta provider policy and business verification compliance.

## Implications
- **Backend Integrations:** Add `integrations/whatsapp.py` and webhook signature verification at `POST /api/v1/webhooks/whatsapp`.
- **Identity & Tenant Isolation:** A WhatsApp phone number (`wa_id`) must be explicitly verified and linked to an authenticated LIFEOS `user_id` before routing messages to Agent 1 (`SEC-01`, `SEC-03`).
- **Untrusted Input & Confirmation:** Incoming WhatsApp text is untrusted user input and follows the same LangGraph confirmation gate (`SEC-07`); consequential actions cannot bypass confirmation.
- **Compliance Dependency:** Official Meta WhatsApp Cloud API verification, 24-hour messaging window rules, and approved message templates apply before production launch.
