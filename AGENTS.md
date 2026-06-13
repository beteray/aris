# A.R.I.S. Agent Instructions

`master` is the latest stable project state. New work should branch from `master` unless the user explicitly requests another base.

Read this file before changing the project.

## Safety And Truthfulness

- Do not present mock, configured-only, or unverified behavior as working.
- Missing evidence must resolve to an honest state such as `UNKNOWN`, `NOT_CONNECTED`, `NOT_CONFIGURED`, `PARTIAL`, `DISABLED`, or `COMING_SOON`.
- All real commands and actions must flow through A.R.I.S. Core, Capability Registry, and ActionBroker where applicable.
- Never bypass confirmation flow or send inline `confirmed=true`.
- Do not run destructive system actions directly from the frontend.
- Do not commit, merge, or push automatically unless the user explicitly asks.

## Current Desktop Scope

UI-2B-A provides honest desktop status, manual backend-down guidance, and a de-mocked shipped dashboard. Full Start/Stop/Restart backend controls are not implemented yet.

TASK-1 provides an in-memory Job System and a real live task feed for commands sent through A.R.I.S. Core. Job cancellation is cooperative tracking cancellation only; it must never kill an arbitrary process.

The default dashboard must not display a fake active task. Demonstration execution UI may only appear behind an explicit development flag and must remain visibly labeled `MOCK PREVIEW`.
