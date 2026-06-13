# A.R.I.S. Capability Checklist

Historical global audit snapshot after the safe file manager milestone. This file is retained as a compatibility-era checklist and may lag behind focused current checkers.

## Status Legend

- WORKING: Implemented, configured enough to run, and covered by tests or smoke checks.
- PARTIAL: Implemented in part, but limited by configuration, coverage, or scope.
- NOT_CONFIGURED: Code path exists, but local configuration is missing.
- COMING_SOON: Not implemented in the current phase.
- DISABLED: Present but intentionally disabled.
- ERROR: Failing health check or known runtime error.

## Current Score

- Estimate: 139/252 after safe file manager verification.
- Last verification date: 2026-06-05 local verification.
- Latest backend health smoke: 30/44 functions working with Ollama running.
- Daily-drive readiness: NOT READY.

## Major Modules

| Module | Status | Notes |
| --- | --- | --- |
| Permissions and broker | WORKING | Mode gating, confirmation requirements, emergency stop, and action logging exist. More edge cases are being hardened. |
| Natural command understanding | PARTIAL | Rule-based parser handles supported commands, context references, corrections, and basic exceptions. It is not general AI planning. |
| Context stack | PARTIAL | Stores recent context and supports explicit context choice. Real OS selected text and browser context still depend on integrations. |
| Notes and memory | WORKING | SQLite notes, generic memories, aliases, macros, and correction memory exist. Severe secret-looking plaintext is refused. |
| Memory embeddings | PARTIAL | Minimal Ollama embedding client, local SQLite embedding storage, cosine search, and secret refusal are implemented and test-covered. This is not full RAG. |
| App launch safety | PARTIAL | Known/configured apps are allowed through policy; unknown executables and scripts require confirmation or are blocked. |
| Safe file manager | WORKING | Allowed-folder enforcement, list/search/info/preview, recent/large files, folder size, create folder/file, rename/copy/move, ZIP/extract, backup, local recycle, permanent-delete gates, and undo for supported actions are implemented and test-covered. |
| Android delivery | PARTIAL | ntfy and Syncthing paths are implemented when configured. Delivery is honestly reported as SENT, QUEUED, NOT_CONFIGURED, FAILED, or BLOCKED_SENSITIVE. |
| Ollama/local AI models | WORKING | MAIN_CHAT chat, FAST_COMMAND classification, JSON-mode generation, embeddings, model role fallback, and hidden thinking metadata are implemented. |
| GUI | PARTIAL | Main window, health view, Files tab, AI Models workflow statuses, logs, confirmation flow, recent errors, and context choice buttons exist. Full settings UX is not built. |
| Backend API | WORKING | FastAPI exposes health, files allowed/list/search/info, AI chat, classifier, memory embedding store/search, vision smoke, model status/route/test, command, preview, context-choice, tools, connectors, and action routes. |
| Voice input/output | NOT_CONFIGURED | Placeholder interfaces only; no Phase 1.8 voice implementation. |
| Web search/news | NOT_CONFIGURED | SearXNG provider is configurable, but full news/search workflows are out of scope. |
| Vision smoke | PARTIAL | VISION_SCREEN role is installed and a debug image-path smoke workflow passed with a generated PNG. No silent screenshots or screen reader are implemented. |
| Screen reader | COMING_SOON | Explicitly deferred. |
| Spotify playback/OBS control | COMING_SOON | App status/launch connectors only; rich control is not implemented. |

## Verification Commands

```powershell
.\.venv\Scripts\python.exe -m pytest
.\.venv\Scripts\python.exe -m compileall jarvis tests tools
.\.venv\Scripts\python.exe tools\update_checklist_status.py
.\.venv\Scripts\python.exe tools\check_ollama.py
.\.venv\Scripts\python.exe tools\check_model_roles.py
.\.venv\Scripts\python.exe tools\check_vision_model.py
.\.venv\Scripts\python.exe tools\check_all.py
.\tools\pull_ollama_models.ps1
```

## Latest Audit Notes

- `pytest`, `pip check`, `compileall`, backend health, GUI smoke, Ollama, model role, and vision smoke checks passed locally.
- Health now includes recent error records through the `last_errors` check.
- SQLite memory connections are closed explicitly, and memory deletion cascades to stored embeddings.
- Downloads cleanup parsing keeps delete-forbidden exceptions scoped to Downloads.
- Vision diagnostics now include short HTTP response bodies and try both Ollama `/api/generate` and `/api/chat` image formats.
- Safe file manager now operates only inside allowed folders by default and keeps risky operations behind broker confirmations.
- Unsupported modules remain unsupported: voice, full news/search workflows, Spotify playback, OBS control, full RAG, and screen reader.

## Next Recommended Phase

Phase 2.0 should focus on memory/RAG-lite and ergonomics: automatic safe embedding hooks for saved memories, a small settings screen for model/config visibility, clearer allowed-folder management, and clearer user-facing workflows around Android configuration. Full RAG, screen reading, voice, Spotify playback, and OBS control should stay deferred until their safety and integration contracts are explicit.

This checklist is a visible project tracking aid. It is not a substitute for tests, live health checks, or manual validation of configured integrations.
