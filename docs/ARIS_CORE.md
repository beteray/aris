# A.R.I.S. Core

A.R.I.S. is the primary user-facing identity. `Jarvis` remains the compatibility name for the existing Python package, imports, paths, and legacy entrypoints.

## Architecture

```text
User input
-> A.R.I.S. Core
-> Fast Router or visible Brain Planner
-> Capability Registry
-> Action Broker / existing tool
-> Structured CoreResult
```

The Core is a compatibility layer over the existing runtime. It does not bypass the Action Broker, risk model, confirmation gate, emergency stop, or Phase 0 network protections.

## Manual Use

```python
from jarvis.backend.orchestrator import create_runtime

runtime = create_runtime()
result = runtime.handle_user_input("co możesz zrobić?", source="cli")
print(result)
```

API entrypoints:

- `POST /core/input`
- `GET /core/capabilities`
- `POST /core/capabilities/{capability_id}/execute`

Core statuses are `OK`, `FAILED`, `PARTIAL`, `NOT_CONFIGURED`, `NEEDS_CONFIRMATION`, `UNSUPPORTED`, and `CANCELLED`. `OK` means the requested operation completed, while a capability may still be listed as `PARTIAL` when its broader feature area is incomplete.

## Example Natural Requests And Diagnostics

Users may ask A.R.I.S. for outcomes in natural language. The following requests are examples of routes and diagnostics available today, not a fixed command list:

- `pokaż status` returns a compact, grouped runtime status.
- `sprawdź co nie działa` separates failures, partial features, missing configuration, safe repairs, and user decisions.
- `co możesz zrobić?` inspects practical capabilities grouped by honest status; it is a diagnostic, not the main interaction model.
- `co działa?`, `co jest częściowe?`, and `co jest nieskonfigurowane?` filter the capability registry.
- `napraw co możesz` only refreshes local registries/cache, validates aliases, reloads plugin manifests, and ensures runtime folders. It does not install packages, alter configuration, or delete user files.
- `jak zacząć?` and `jak cię skonfigurować?` provide onboarding and the next setup step.
- `pokaż zadania` and `co teraz robisz?` expose real queue/job evidence. Durable background scheduling and restart recovery are not implemented.

The intended flow is request understanding, visible planning, capability matching, broker gating, execution, observation, and honest gap reporting. Current natural-language coverage remains partial and does not yet provide a general advanced LLM planner.

The execute-capability API cannot approve a risky action by sending `confirmed=true` inline. Confirmation must use the dedicated pending-action flow.

Run the focused acceptance checker:

```powershell
.\.venv\Scripts\python.exe tools\check_daily_ux.py
```

## Responsiveness And Model Runtime

GUI chat work runs outside the Qt UI thread. A cached runtime activity record exposes the active stage, last latency, fast-path usage, and whether an LLM was called. Ollama detection, local-only startup, installed-model discovery, and warmup are scheduled in the background and never pull models.

The GUI can cancel its waiting state and ignore a late result. True cancellation of an in-flight Ollama transport request remains `PARTIAL`.

```powershell
.\.venv\Scripts\python.exe tools\check_responsiveness.py
```
