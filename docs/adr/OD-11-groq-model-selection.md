# OD-11: Initial Groq Model Selection

- **Status:** Accepted (2026-12-03)
- **SRS Reference:** `OD-11`, `§6.1`–`6.2`, `NFR-12`
- **Owner:** Product Owner (Ponduru Sampath Kumar)

## Decision
Configure a **dual-tier Groq setup** via environment variables behind `BaseLLMProvider` (`app/llm/base.py`):
- **Primary reasoning / tool-calling model:** `openai/gpt-oss-120b`
- **Fast intent / routing model:** `openai/gpt-oss-20b` (or `llama-3.1-8b-instant` configurable via env)

## Implications
- Model identifiers are strictly environment-driven (`config.py`), never hard-coded in Agent 1 business logic (`§6.1`).
- `ProviderCapabilities` tracks context window, native tool calling, structured outputs, and streaming differences across models/providers.
