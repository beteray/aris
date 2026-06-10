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
