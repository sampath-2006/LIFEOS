# LIFEOS — Personal Multi-Agent AI Ecosystem

Android-first, backend-orchestrated personal AI ecosystem (**Agent 1: Personal Assistant** & Shared Platform Core), aligned with `LIFEOS-SRS-AGENT-01` (v1.0) and `LIFEOS-SDD-AGENT-01` (v1.0).

## Repository Layout

```text
.
├── .github/workflows/   # CI pipelines (backend, android, security-scan)
├── docs/
│   ├── srs/             # Approved SRS baseline (LIFEOS-SRS-AGENT-01)
│   ├── sdd/             # Software Design Plan (LIFEOS-SDD-AGENT-01)
│   └── adr/             # Architecture Decision Records (OD-01..OD-12)
├── contracts/
│   ├── openapi/         # Versioned OpenAPI 3.1 specs (v1)
│   └── schemas/         # Cross-agent shared memory JSON schemas
├── infra/               # Docker Compose, backend Dockerfile, scripts
├── backend/             # Python 3.12+ / FastAPI modular monolith
└── android/             # Kotlin + Jetpack Compose Android client
```

## Quickstart (Phase 0 Foundation)

### 1. Local Infrastructure
```bash
docker compose -f infra/docker-compose.yml up -d
```

### 2. Backend Checks
```bash
cd backend
python -m pip install -e ".[dev]"
ruff check .
mypy app
pytest
```

### 3. Pre-commit & Git Workflow
* Protected trunk: `main` (PRs required, Squash & Merge, Conventional Commits `<type>(<scope>): <summary>`).
* Install local hooks:
  ```bash
  pre-commit install
  ```
