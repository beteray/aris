# A.R.I.S. Agent Instructions

`master` is the latest stable project state. New work should branch from `master` unless the user explicitly requests another base.

Read this file before changing the project.

## Product Identity And Direction

- The public product identity is **A.R.I.S. - Adaptive Reasoning & Integrated System**.
- `Jarvis` is an internal compatibility name for legacy packages, paths, environment variables, and technical entrypoints only.
- Describe A.R.I.S. as a local-first universal task-solving assistant designed to grow through a uniform capability system.
- Do not describe A.R.I.S. as a fixed-command assistant or imply users must memorize canned phrases.
- Do not claim A.R.I.S. already handles every task. Distinguish current verified capability from future architecture clearly.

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

## Current Universal Task Scope

- CORE-4B Tool Builder is plan-only and must never be described as generating or executing tools automatically.
- CORE-4C provides an honest task execution foundation through existing safe paths.
- CORE-5A provides an in-memory ordered state machine that pauses at confirmation and capability gaps.
- Advanced adaptive planning, durable task recovery, broad automation, and learned routines remain future work.
