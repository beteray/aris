# A.R.I.S. Feature Status

A.R.I.S. uses explicit feature statuses so unsupported modules are not presented as working. The architecture is designed to grow toward universal task-solving, but this document reports only current evidence.

| Status | Meaning |
| --- | --- |
| WORKING | Real implementation exists and is covered by tests or smoke checks. |
| PARTIAL | Some real behavior works, but scope, setup, or reliability limits remain. |
| NOT_CONFIGURED | Code exists, but external setup is missing. |
| COMING_SOON | Planned but not implemented in this build. |
| NOT_DONE | Not implemented. |
| ERROR | Implemented path is currently failing. |
| BLOCKED | Intentionally unavailable for safety or external restrictions. |
| UNKNOWN | No reliable runtime evidence is currently available. |
| NOT_CONNECTED | The required local backend connection is unavailable. |
| MOCK_PREVIEW | Explicitly labeled visual preview; not a working feature. |

Current overall status: PARTIAL / NOT READY.

## Universal Task-Solving Foundations

- A.R.I.S. Core accepts natural user requests and remains the central routing entrypoint.
- `CapabilityRegistry` is the source of truth for available, partial, unsupported, and not-configured capabilities.
- `ActionBroker` applies permission, risk, confirmation, execution, and evidence rules.
- CORE-4B Tool Builder is plan-only. It can describe a missing capability and proposed files/tests, but it does not auto-generate or execute code.
- CORE-4C provides an honest task execution foundation.
- CORE-5A provides an in-memory ordered state machine. It pauses at confirmation or capability gaps and counts only broker-backed completed steps.
- Advanced LLM planning, durable orchestration, mature memory/routines, and broad PC automation remain future work.

## Desktop UI-2B-A

- Backend-down guidance is real but manual: it shows `scripts\start_aris.cmd --backend`, supports copying the command, retries the connection, and opens Setup where available.
- Runtime process status remains `UNKNOWN` because the current backend API does not expose authoritative process-runtime state.
- Native host is `OK` only when the current session is detected inside Tauri; browser sessions report `UNKNOWN`.
- The shipped dashboard does not show a fake active task. TASK-1 replaces the former empty state with a real Job System feed.
- Feature pages remain labeled previews until their live backend contracts are connected.
- Real Start/Stop/Restart backend controls are intentionally deferred to UI-2B-B. No frontend process spawning exists in UI-2B-A.

## Desktop UI-2 Broker-Safe Backend Bridge

- `src/lib/arisApi.ts` is the single bounded localhost HTTP client for the premium frontend.
- Health, setup status, Capability Registry, and read-only runtime status are loaded from the real backend.
- User commands route through `POST /core/input`; components do not call tools or PC automation endpoints directly.
- Capability execution always starts with `confirmed: false`.
- Risky actions are approved or rejected only through the backend pending-action flow using a real `pending_action_id`.
- The Tools page displays real Capability Registry metadata when connected. Disconnected fallback is explicitly labeled `MOCK PREVIEW`.
- Runtime, Ollama, web research, autostart, and tray status remain honest: unavailable evidence resolves to `UNKNOWN`, `NOT_CONFIGURED`, `PARTIAL`, or `NOT_CONNECTED`.
- Start/Stop/Restart backend controls, notifications, and final packaging remain unfinished.

## TASK-1 / CORE-4A Job System

- Every `handle_user_input` request creates an in-memory job and returns its `job_id`.
- Jobs track real status, progress, Core step, parsed action steps, structured events, results, errors, timestamps, and pending action IDs.
- `GET /jobs`, detail, events, active jobs, and cooperative cancel endpoints are localhost-safe.
- Confirmation rejection marks the matching pending job `CANCELLED`; approval updates it from the real broker result.
- The premium dashboard and Tasks page display real jobs and clear them when the backend disconnects.
- Job history persistence, asynchronous scheduling, and force interruption are not implemented.
