# OD-02: Proactive Suggestions and Planning Mode

- **Status:** Accepted (2026-12-03)
- **SRS Reference:** `OD-02`, `FR-PA-05`, `FR-PA-16`
- **Owner:** Product Owner (Ponduru Sampath Kumar)

## Decision
Agent 1 operates in **reactive mode by default**, with **opt-in daily/weekly briefings and calendar conflict alerts**.

## Implications
- Proactive runs are scheduled via `ARQ` only for users who explicitly enable briefings/conflict alerts and only when `agent_states.is_enabled == true` (`FR-PA-20`).
- Proactive outputs are advisory notifications/cards only; no external writes (calendar changes, emails, bookings) are performed autonomously (`SEC-07`).
