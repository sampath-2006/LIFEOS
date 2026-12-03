# OD-10: Approved Technology Stack

- **Status:** Accepted (2026-12-03)
- **SRS Reference:** `OD-10`, `§9`
- **Owner:** Product Owner (Ponduru Sampath Kumar)

## Decision
Approve the SDD proposed stack (`LIFEOS-SDD-AGENT-01` §3):
- **Android Client:** Kotlin, Jetpack Compose + Material 3, Hilt, Retrofit/OkHttp + Kotlinx Serialization, Room + DataStore, WorkManager + Coroutines/Flow, Firebase Messaging.
- **Backend & Orchestration:** Python 3.12+, FastAPI, Pydantic v2, LangGraph (with PostgreSQL checkpointer), `BaseLLMProvider` adapter.
- **Data & Infra:** PostgreSQL + `pgvector`, Redis + `ARQ`, S3-compatible object storage (MinIO locally), Docker, OpenTelemetry + `structlog`, OpenAPI 3.1.
