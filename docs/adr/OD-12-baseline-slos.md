# OD-12: Android Baseline, Performance Targets, Availability & Recovery SLOs

- **Status:** Accepted (2026-12-03)
- **SRS Reference:** `OD-12`, `NFR-01`, `NFR-02`, `NFR-08`, `NFR-10`
- **Owner:** Product Owner (Ponduru Sampath Kumar)

## Decision
- **Android OS Baseline:** Android 9+ (**API 28**, `minSdk = 28`).
- **Performance Target:** **< 2.5s** P95 latency for non-tool conversational turns (validated in Phase 4 load testing).
- **Availability SLO:** **99.5%** service availability.
- **Recovery Objectives:** **RPO 24 hours / RTO 4 hours**, backed by scheduled backups and Phase 4 restore drills (`NFR-10`).
