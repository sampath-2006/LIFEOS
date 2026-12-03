# OD-05: Appointment Booking Categories and Scope

- **Status:** Accepted (2026-12-03)
- **SRS Reference:** `OD-05`, `FR-PA-13`–`15`, `§4.2`
- **Owner:** Product Owner (Ponduru Sampath Kumar)

## Decision
For `v1`, support **appointment discovery via Google Maps Platform (Places/Routes)** combined with **one sandbox/partner booking flow** behind the provider-neutral booking adapter (`app/integrations/booking/`).

## Implications
- Discovery returns grounded venue/provider options (`FR-PA-13`).
- Automated booking (`FR-PA-14`) is attempted only where the partner/sandbox adapter supports it, requires explicit confirmation (`SEC-07`), and reports confirmed vs. uncertain outcomes with provider reference IDs (`FR-PA-15`, `FR-PA-22`).
