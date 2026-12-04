# LIFEOS — Personal Multi-Agent AI Ecosystem

LIFEOS is an **Android-first, backend-orchestrated** personal AI ecosystem built around **Agent 1: Personal Assistant** and a shared, tenant-isolated platform core. It is implemented to align with `LIFEOS-SRS-AGENT-01` (v1.0), `LIFEOS-SDD-AGENT-01` (v1.0), and the Architecture Decision Records in `docs/adr/` (`OD-01`–`OD-12`).

---

## System Architecture & Trust Boundaries

The system uses a **modular monolith** backend so shared platform services and Agent 1 communicate over explicit internal contracts and can later scale or extract independently as Agents 2–5 are introduced.

* **Untrusted Mobile Client (`android/`):** Kotlin + Jetpack Compose + Material 3 (`minSdk = 28`), Hilt, Retrofit/OkHttp, and `EncryptedSharedPreferences`. The Android client stores only user session JWTs/refresh tokens and **never** holds OAuth refresh tokens, provider API keys, or LLM keys (`SEC-05`).
* **Trusted Backend Gateway (`backend/`):** Python 3.12+, FastAPI, Async SQLAlchemy + Alembic, PostgreSQL (+ `pgvector`), Redis + `ARQ`, `structlog` (redacted JSON logs), and OpenTelemetry.
* **Tenant Isolation (`SEC-02`, `SEC-03`):** Every user-owned table inherits `TenantScopedBase` (non-null `user_id` FK with `ON DELETE CASCADE`) and is queried exclusively through tenant-scoped helpers (`fetch_user_owned`, `list_user_owned`).
* **Encrypted Credential Vault (`SEC-05`):** OAuth access/refresh tokens are encrypted in `app/core/security.py` using AES-256-GCM envelope encryption with per-record DEKs and AAD bound to `user_id` and `provider`.

---

## Agent 1: Personal Assistant — LangGraph StateGraph

Agent 1 runs as a deterministic 5-node LangGraph state machine defined in `backend/app/agents/personal_assistant/` (`state.py`, `nodes.py`, `graph.py`, `policies.py`, `tools.py`).

```mermaid
flowchart TD
    S(["START"]) --> N1["1. guardrail_lifecycle<br/>Verify Agent 1 enabled (FR-PA-20)<br/>Load user-scoped shared memory (FR-PA-19)<br/>Scan input for injection signals"]

    N1 -- "is_agent_enabled == false<br/>(error_code: agent_disabled)" --> E1(["END"])
    N1 -- "is_agent_enabled == true" --> N2["2. intent_slot_filling<br/>Call BaseLLMProvider (Groq)<br/>Record LLMTelemetry (§6.3)<br/>Validate required slots (FR-PA-02)"]

    N2 -- "error_code set<br/>(LLM unavailable / rate limit)" --> E2(["END"])
    N2 -- "clarification_needed == true<br/>(missing slots)" --> E3(["END"])
    N2 -- "valid intent & slots" --> N3["3. untrusted_content_isolation<br/>Block injection flags<br/>Check ALLOWLISTED_ACTIONS (§6.4)"]

    N3 -- "error_code set<br/>(prompt_injection_blocked / not allowlisted)" --> E4(["END"])
    N3 -- "allowlisted & clean" --> N4["4. policy_confirmation_gate<br/>Deterministic requires_confirmation check<br/>(OD-06, SEC-07)"]

    N4 -- "requires_confirmation == true<br/>Persist PendingConfirmation card" --> E5(["END<br/>(awaits POST /confirmations/{id})"])
    N4 -- "requires_confirmation == false" --> N5["5. idempotent_execution_audit<br/>Execute allowlisted tool in tools.py<br/>Record redacted AuditLog (FR-PA-21)"]

    N5 --> E6(["END"])
```

### Node Responsibilities & Safety Invariants
1. **`guardrail_lifecycle`:** Blocks execution if `agent_states.is_enabled == false` (`FR-PA-20`), loads only shared memory items explicitly authorized for `personal_assistant` (`FR-PA-19`), and scans input for prompt-injection patterns (`§6.4`).
2. **`intent_slot_filling`:** Invokes `BaseLLMProvider.structured_output(..., IntentExtractionResult)` through `app/llm/factory.py` (Groq initial provider; never imported directly by agent code), logs token/latency telemetry without raw prompts (`§6.3`), and deterministically enforces missing required slots (`FR-PA-02`).
3. **`untrusted_content_isolation`:** Rejects flagged injection overrides, blocks any intent not in `ALLOWLISTED_ACTIONS`, and wraps external provider text (e.g., Gmail snippets) in `<untrusted_data>` delimiters with XML escaping.
4. **`policy_confirmation_gate`:** Deterministic backend policy (`requires_confirmation`) that **never** lets the LLM authorize consequential actions (`OD-06`, `SEC-07`). Sending emails, booking/cancelling appointments, and deleting/rescheduling calendar events create an expiring `PendingConfirmation` record and pause execution until an authenticated `POST /api/v1/agents/personal-assistant/confirmations/{id}` approval.
5. **`idempotent_execution_audit`:** Executes allowlisted tools (`tasks`, `reminders`, `shared_memory`, `calendar_read`/`create`, `email_search`/`draft`, `discover_appointments`, `daily_weekly_plan`) with idempotency keys and writes redacted `AuditLog` entries (`FR-PA-21`).

---

## Provider Portability & Integrations

* **LLM Adapter (`backend/app/llm/`):** `BaseLLMProvider` + `ProviderCapabilities` (`base.py`) abstract `chat_complete()` and `structured_output()`. Initial dual-tier Groq models (`OD-11`: `openai/gpt-oss-120b` primary, `openai/gpt-oss-20b` fast) are configured via environment variables (`LLM_PROVIDER`, `LLM_PRIMARY_MODEL`, `LLM_FAST_MODEL`, `GROQ_API_KEY`).
* **Google Calendar & Gmail (`backend/app/integrations/`):** OAuth 2.0 PKCE (`google_oauth.py`), multi-calendar selection & overlap conflict detection (`google_calendar.py`, `OD-07`), Gmail search/draft/confirmed-send (`gmail.py`), and watch/push webhook receivers (`webhooks.py`).
* **Maps Discovery & Sandbox Booking (`OD-05`):** Google Maps Places search (`google_maps.py`) paired with `SandboxBookingAdapter` (`booking/sandbox_partner.py`) supporting idempotent bookings and explicit `confirmed` vs. `uncertain` status reporting (`FR-PA-15`, `FR-PA-22`).
* **Two-Way WhatsApp (`OD-03`):** Meta WhatsApp Cloud API (`whatsapp.py`) with HMAC-SHA256 `X-Hub-Signature-256` verification and verified phone-to-tenant mapping (`whatsapp_links`).
* **Background Jobs, FCM Push & Quiet Hours (`OD-08`, `OD-09`):** `ARQ` worker (`core/jobs.py`) + Firebase Cloud Messaging (`fcm.py`) honoring user-configured quiet-hour windows with urgent bypass and enforcing 90-day retention cleanup.
* **API Integration Center (`GET /api/v1/integrations/status`):** Exposes health, scopes, last operation, HTTP status, latency, and sanitized errors without ever exposing tokens or secrets (`SDD §4.3`).

---

## REST API Surface (`/api/v1`)

All endpoints are versioned under `/api/v1` and documented in [contracts/openapi/openapi.v1.json](contracts/openapi/openapi.v1.json):

| Group | Endpoints |
| :--- | :--- |
| **Auth & Account** | `POST /auth/register`, `POST /auth/login`, `POST /auth/refresh`, `POST /auth/logout`, `GET /auth/me`, `GET /auth/export`, `DELETE /auth/me` |
| **Personal Assistant** | `POST /agents/personal-assistant/messages`, `GET /agents/personal-assistant/threads/{thread_id}/messages`, `POST /agents/personal-assistant/confirmations/{confirmation_id}`, `PATCH /agents/personal-assistant/state` |
| **Tasks & Reminders** | `GET/POST /tasks`, `PATCH/DELETE /tasks/{task_id}`, `GET/POST /reminders`, `PATCH/DELETE /reminders/{reminder_id}`, `POST /notifications/devices` |
| **Calendar** | `GET /calendar/events`, `GET /calendar/calendars`, `PATCH /calendar/calendars` |
| **Integrations & Webhooks** | `GET /integrations/status`, `POST/DELETE /integrations/{provider}/connect`, `GET /integrations/{provider}/callback`, `POST /integrations/whatsapp/link`, `GET/POST /webhooks/whatsapp`, `POST /webhooks/{provider}` |

---

## Repository Layout

```text
.
├── .github/workflows/       # Backend CI, Android CI, and Security Scan (Gitleaks + pip-audit)
├── docs/
│   ├── srs/                 # Approved SRS baseline (LIFEOS-SRS-AGENT-01 v1.0)
│   ├── sdd/                 # Software Design Plan (LIFEOS-SDD-AGENT-01 v1.0)
│   └── adr/                 # Architecture Decision Records (OD-01..OD-12)
├── contracts/
│   ├── openapi/             # Versioned OpenAPI 3.1 contract (openapi.v1.json)
│   └── schemas/             # Cross-agent shared memory JSON schema
├── infra/                   # Docker Compose, backend Dockerfile, backup & OpenAPI scripts
├── backend/
│   ├── app/
│   │   ├── api/v1/          # FastAPI v1 route modules
│   │   ├── agents/          # Agent 1 LangGraph state machine, nodes, policies, tools, prompts
│   │   ├── core/            # Auth, Authz, Security/TokenVault, DB, Memory, Audit, Telemetry, Jobs
│   │   ├── integrations/    # Google OAuth, Calendar, Gmail, Maps, FCM, WhatsApp, Booking
│   │   ├── llm/             # BaseLLMProvider, LLMFactory, GroqAdapter
│   │   └── models/          # SQLAlchemy ORM models & Pydantic DTOs
│   ├── migrations/          # Alembic migrations (0001..0003)
│   └── tests/               # unit/, integration/, security/, performance/, evals/
└── android/                 # Kotlin + Jetpack Compose client (Welcome, Auth, Chat+Voice, Tasks, Calendar, Connect, Settings)
```

---

## Locked Decisions & SLO Baselines (`docs/adr/`)

* **Voice & Channels:** Full Android STT/TTS voice I/O (`OD-01`), two-way WhatsApp (`OD-03`), FCM + In-App + WhatsApp alerts with quiet hours & urgent bypass (`OD-08`).
* **Providers & Scope:** Google Calendar (multi-calendar under 1 Google account) + single Gmail (`OD-04`, `OD-07`), Google Maps Places discovery + sandbox booking partner (`OD-05`).
* **Confirmation & Retention:** Mandatory confirmation for email send, bookings/cancellations, and calendar delete/reschedule (`OD-06`); 90-day chat/audit retention, JSON export, immediate account hard-delete (`OD-09`).
* **Platform Targets (`OD-12`):** Android 9+ (`minSdk = 28`), `< 2.5s` non-tool P95 latency, `99.5%` availability target, `RPO 24h / RTO 4h`.

---

## Quickstart & Verification

### 1. Local Infrastructure & Migrations
```bash
docker compose -f infra/docker-compose.yml up -d
cd backend
alembic upgrade head
```

### 2. Local Secrets Generation (Never Commit `.env`)
```bash
python infra/scripts/generate_local_keys.py
# Add generated JWT_SECRET_KEY, TOKEN_ENCRYPTION_KEY, and GROQ_API_KEY to backend/.env
```

### 3. Backend Quality, Security, Load & Eval Suites
```bash
cd backend
python -m pip install -e ".[dev]"
ruff check .
ruff format --check .
mypy app
pytest -v
pip-audit --skip-editable
```

### 4. Android Lint, Unit Tests & Build
```bash
cd android
ktlint "app/src/**/*.kt"
gradle testDebugUnitTest assembleDebug
```

### 5. OpenAPI Drift Check & Backup/Restore Drill
```bash
python infra/scripts/export_openapi.py
# Automated backup/restore integrity drill runs in backend/tests/integration/test_backup_restore.py
```
