# Jarvis Safety Model

Jarvis routes actions through the Action Broker. The broker checks tool existence, current mode, risk level, confirmation, emergency stop state, and logs every result.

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

Jarvis must not disable security tools, steal secrets, silently screenshot, silently read private messages, fake tool results, or run unknown executables. File manager actions are limited to allowed folders by default.

