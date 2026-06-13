# A.R.I.S. Honest Task State Machine (CORE-5A)

## Purpose

CORE-5A is the authoritative state machine for executing an ordered task plan. It is
deliberately deterministic and local-first. It does not plan with an LLM, execute Tool
Builder output, bypass the Capability Registry, bypass ActionBroker, or approve risky
actions.

This is an execution-state foundation for the broader A.R.I.S. task-solving direction,
not proof that arbitrary multi-step goals can already be planned or completed.

The state machine records evidence. A step is never shown as executing or completed
unless a real `ActionResult` returned by ActionBroker (or by the existing dedicated
confirmation flow) has been attached to that step.

## Task States

| State | Meaning |
|---|---|
| `PENDING` | The task record exists but execution has not started. |
| `RUNNING` | The orchestrator is checking or executing the next ordered step. |
| `PAUSED_CONFIRMATION` | The next step is risky or ActionBroker returned `NEEDS_CONFIRMATION`. |
| `PAUSED_CAPABILITY_GAP` | The next capability is missing, unsupported, or not configured. |
| `COMPLETED` | Every ordered step has a broker-backed `COMPLETED` result. |
| `FAILED` | A real broker result or orchestration error stopped execution. |
| `CANCELLED` | Tracking was cancelled; no arbitrary process is killed. |

## Step States

| State | Meaning |
|---|---|
| `PENDING` | The ordered step has not been checked yet. |
| `READY` | Capability Registry says the step is available and the step may proceed. |
| `EXECUTING` | A broker invocation returned a real result which is being classified. |
| `WAITING_CONFIRMATION` | The step cannot proceed until the dedicated confirmation flow returns a broker result. |
| `BLOCKED_CAPABILITY_GAP` | The capability is missing, unsupported, or not configured. |
| `COMPLETED` | ActionBroker returned `SUCCESS` for this step. |
| `FAILED` | A real failure result stopped this step. |
| `CANCELLED` | The step was cancelled without claiming completion. |

## Legal Transitions

Task transitions:

```text
PENDING -> RUNNING | PAUSED_CAPABILITY_GAP | CANCELLED | FAILED
RUNNING -> PAUSED_CONFIRMATION | PAUSED_CAPABILITY_GAP | COMPLETED | FAILED | CANCELLED
PAUSED_CONFIRMATION -> RUNNING | FAILED | CANCELLED
PAUSED_CAPABILITY_GAP -> RUNNING | FAILED | CANCELLED
```

Step transitions:

```text
PENDING -> READY | BLOCKED_CAPABILITY_GAP | CANCELLED
READY -> EXECUTING | WAITING_CONFIRMATION | BLOCKED_CAPABILITY_GAP | CANCELLED
EXECUTING -> COMPLETED | WAITING_CONFIRMATION | BLOCKED_CAPABILITY_GAP | FAILED | CANCELLED
WAITING_CONFIRMATION -> EXECUTING | FAILED | CANCELLED
BLOCKED_CAPABILITY_GAP -> PENDING | CANCELLED
```

Terminal task and step states do not transition. All transitions not listed above are
illegal and must raise an error instead of silently changing state.

Additional guards:

- `EXECUTING` requires an attached broker result record.
- `COMPLETED` requires an attached broker result whose status is `SUCCESS`.
- A risky step enters `WAITING_CONFIRMATION`; it cannot enter `EXECUTING` or
  `COMPLETED` until a result and pending-action reference from the dedicated
  confirmation flow are supplied.
- Steps run strictly in order. Later steps remain `PENDING` while an earlier step is
  paused or failed.

## Pause And Resume

### Confirmation pause

The orchestrator never sends inline `confirmed=true` and never auto-confirms a risky
step. A risky step pauses as `WAITING_CONFIRMATION`, and the task pauses as
`PAUSED_CONFIRMATION`. Resume requires an `ActionResult` and a non-empty pending-action
reference produced by the existing dedicated confirmation flow. A
`NEEDS_CONFIRMATION` result keeps the task paused. A successful result completes that
step and ordered execution may continue.

### Capability-gap pause

An unregistered, `UNSUPPORTED`, or `NOT_CONFIGURED` capability pauses the current step
as `BLOCKED_CAPABILITY_GAP` and the task as `PAUSED_CAPABILITY_GAP`. Already completed
steps and their broker results are preserved. Resume rechecks the same capability
through Capability Registry; it never skips the blocked step.

## Broker-Result Requirement

`BrokerResultRecord` is an immutable snapshot of `ActionResult`, including its action
ID, tool name, status, message, data, and verification. It is the minimum evidence
needed for `EXECUTING` or `COMPLETED`.

Reasoning-only steps, configured-only capabilities, missing handlers, generated Tool
Builder code, and UI assumptions are not broker results and cannot complete a step.

## No-Fake-Progress Invariants

1. Completed progress is `completed_steps / total_steps`.
2. Only broker-backed `COMPLETED` steps count toward progress.
3. `READY`, `EXECUTING`, paused, failed, blocked, and pending steps count as incomplete.
4. A task is `COMPLETED` only when every ordered step is broker-backed `COMPLETED`.
5. Failure or a capability gap is visible and never silently skipped.
6. Tool Builder remains plan-only; generated code is never executed by this engine.
7. All executable steps are resolved through Capability Registry and invoked through
   ActionBroker.

## Persistence And Durability

CORE-5A stores task records in memory and exposes complete serializable snapshots.
This is honest but not process-durable: records do not survive a backend restart.

A future durable store must persist each validated transition and broker result
atomically before exposing it. On restart, an uncertain in-flight step must become an
honest paused or unknown state; it must never be inferred as completed.

## UI Rendering Contract

The UI should render the task and step states verbatim from the task record:

- Show progress only from `completed_steps` and `progress_percent`.
- Show the exact paused reason and current step.
- Show completed outputs only when a broker result reference exists.
- Keep future steps pending while an earlier step is paused or failed.
- Never animate or label a step as executing from a timer, guess, demo, or planned
  state. Any demonstration remains explicitly labeled `MOCK PREVIEW`.

## Not Implemented In CORE-5A

- Durable database persistence or restart recovery
- Advanced LLM planning
- Automatic execution of Tool Builder output
- Sandbox execution
- Automatic confirmation or confirmation UI
- Arbitrary process termination
- Advanced adaptive planning, durable memory, and learned routines
- Automatic recovery of uncertain in-flight work after restart
- Mature Android and voice task experiences
