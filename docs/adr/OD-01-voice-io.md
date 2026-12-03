# OD-01: Voice Input and Output Scope in v1

- **Status:** Accepted (2026-12-03)
- **SRS Reference:** `OD-01`, `FR-PA-01`
- **Owner:** Product Owner (Ponduru Sampath Kumar)

## Decision
Support **full voice input (Speech-to-Text) and text-to-speech (TTS) output** in the first release (`v1`).

## Implications
- **Android Client:** `feature/chat/` must include push-to-talk / voice capture controls, microphone runtime permission handling, and TTS playback controls respecting accessibility (`NFR-11`).
- **Backend / LLM Layer:** Audio transcription (e.g., backend speech adapter or device STT feeding text to `/api/v1/agents/personal-assistant/messages`) must preserve the same untrusted-input boundaries and confirmation gates (`SEC-07`): spoken commands that trigger consequential actions still require explicit confirmation before execution.
