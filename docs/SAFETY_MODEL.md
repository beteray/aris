# A.R.I.S. Safety Model

A.R.I.S. routes executable actions through ActionBroker. The broker checks tool existence, current mode, risk level, confirmation, emergency stop state, and logs every result.

## Modes

- SAFE: read-only actions.
- ASSIST: low-risk actions such as creating notes or opening configured apps.
- CONTROL: medium and high-risk actions with confirmation.
- ADMIN: critical actions with typed confirmation.

## Risk Levels

- READ_ONLY: no state change.
- LOW_RISK: limited local state changes.
- MEDIUM_RISK: file movement, Android file sends, phone screen launch, and similar actions.
- HIGH_RISK: overwrite or recoverable deletion actions.
- CRITICAL_RISK: permanent deletion and other irreversible operations.
- BLOCKED: never allowed by policy.

## Hard Blocks

A.R.I.S. must not disable security tools, steal secrets, silently screenshot, silently read private messages, fake tool results, or run unknown executables. File manager actions are limited to allowed folders by default.
## Phase 0 API And Network Boundaries

- The backend is localhost-first. Non-localhost startup through `jarvis.backend.run_server` requires `ARIS_API_TOKEN`.
- Requests arriving from non-loopback clients require `X-ARIS-API-Token`; without configured authentication they are blocked.
- Remote/public access is not considered fully configured by token support alone.
- Page reading accepts public HTTP(S) destinations only and validates redirects.
- `web.search` is read-only and never opens a browser. `browser.open_search` is a separate `LOW_RISK` action.
