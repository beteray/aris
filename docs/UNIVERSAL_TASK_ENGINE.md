# A.R.I.S. — Universal Task Engine (CORE-4A)

## Overview

The Universal Task Engine (UTE) is the foundation for growing A.R.I.S. toward broad task-solving.
It accepts a user goal, decomposes supported goal patterns into a structured plan, matches plan steps
to available capabilities, detects gaps, and hands executable work to the existing safe execution stack.

It does not mean A.R.I.S. can already solve any arbitrary goal. The current planner is deterministic
and partial; unfamiliar goals may remain unsupported, require clarification, or return capability gaps.

It does **not** fake capabilities. Every step reports its real status:
`READY`, `PARTIAL`, `MISSING`, `BLOCKED`, or `SKIPPED`.

---

## Architecture

```
User Goal (natural language)
        │
        ▼
   AgentBrain / IntentFrame          (existing, unchanged)
        │  domain + intent
        ▼
  ┌─────────────────────────┐
  │     TaskPlanner         │  ← new CORE-4A
  │  (deterministic rules + │
  │   LLM-assisted draft)   │
  └────────────┬────────────┘
               │  UniversalTask + TaskPlan
               ▼
  ┌─────────────────────────┐
  │   CapabilityMatcher     │  ← new CORE-4A
  │  maps each TaskStep to  │
  │  a registered Capability│
  └────────────┬────────────┘
               │  matched / unmatched steps
               ▼
  ┌────────────────────────────────────────┐
  │  MissingCapabilityReport (if any gaps) │  ← new CORE-4A
  │  ToolBuildContract   (if buildable)    │  ← new CORE-4A
  └────────────┬───────────────────────────┘
               │
     ┌─────────┴──────────┐
     │                    │
  gaps present?        all READY?
     │                    │
     ▼                    ▼
  return report     JobSystem / ActionBroker
  to frontend            (existing TASK-1)
```

---

## Core Data Models

### `UniversalTask`
High-level task container created from a user goal. Tracks lifecycle status and the
associated `TaskPlan` produced by `TaskPlanner`.

| Field | Type | Description |
|---|---|---|
| `task_id` | str (UUID) | Unique identifier |
| `goal` | str | Raw user goal text |
| `domain` | str | Detected domain from `IntentFrame` |
| `status` | `TaskStatus` | PENDING → PLANNING → READY / PARTIAL / BLOCKED |
| `plan` | `TaskPlan \| None` | Set after planning |
| `job_id` | str \| None | Set after execution starts |
| `created_at` | datetime | Creation timestamp |
| `error` | str \| None | Set on planning failure |

### `TaskPlan`
Ordered list of `TaskStep` objects produced by `TaskPlanner`.

| Field | Type | Description |
|---|---|---|
| `plan_id` | str (UUID) | Unique identifier |
| `steps` | list[TaskStep] | Ordered execution steps |
| `requires_confirmation` | bool | True if any step has risk > LOW |
| `summary` | str | Human-readable plan description |

### `TaskStep`
One atomic action within a plan.

| Field | Type | Description |
|---|---|---|
| `step_id` | str (UUID) | Unique identifier |
| `description` | str | Human-readable action description |
| `capability_id` | str \| None | Target capability ID (if known) |
| `step_status` | `StepStatus` | READY / MISSING / PARTIAL / BLOCKED / SKIPPED |
| `params` | dict | Parameters for the capability handler |
| `risk` | RiskLevel | Inherited from matched Capability |
| `missing_reason` | str \| None | Why step cannot run (if MISSING) |

### `MissingCapabilityRequest`
Structured report for a capability gap detected during matching.

| Field | Type | Description |
|---|---|---|
| `request_id` | str (UUID) | Unique identifier |
| `step_id` | str | Refers to the `TaskStep` that is missing |
| `capability_id_needed` | str | ID of the missing capability |
| `description` | str | Human-readable explanation |
| `build_contract` | `ToolBuildContract \| None` | Optional contract if gap is auto-buildable |

### `ToolBuildContract`
Specification for a tool that A.R.I.S. could build or a plugin that could be installed.

| Field | Type | Description |
|---|---|---|
| `contract_id` | str (UUID) | Unique identifier |
| `capability_id` | str | Target capability to fulfill |
| `tool_name` | str | Proposed tool/plugin name |
| `description` | str | What the tool would do |
| `inputs` | list[str] | Required inputs |
| `outputs` | list[str] | Expected outputs |
| `build_type` | `BuildType` | PYTHON_TOOL / PLUGIN / EXTERNAL_APP / MANUAL |
| `estimated_effort` | str | e.g. "low", "medium", "high" |
| `auto_buildable` | bool | Whether a future reviewed Tool Builder workflow may be able to scaffold this; current CORE-4B remains plan-only |

---

## TaskPlanner Behaviour

1. Receives `UniversalTask` (goal + domain).
2. Looks up `DOMAIN_CAPABILITIES` from `AgentBrain` for the detected domain.
3. Decomposes recognized goal patterns into an ordered `TaskStep` list using a rule-based decomposition map.
4. For goals that do not match a rule, returns a limited planning route or an honest gap; this is not a general advanced planner.
5. Returns a complete `TaskPlan` — never raises, always returns a usable plan.

---

## CapabilityMatcher Behaviour

1. Receives a `TaskPlan`.
2. For each `TaskStep`, looks up the required `capability_id` in `CapabilityRegistry`.
3. Checks `Capability.status`:
   - `READY` → step status = READY
   - `PARTIAL` / `NOT_CONFIGURED` → step status = PARTIAL
   - Not registered at all → step status = MISSING, creates `MissingCapabilityRequest`
4. Returns the updated `TaskPlan` and a list of `MissingCapabilityRequest` objects.

---

## Execution Rules

- **All READY**: task is submitted to `JobSystem` as a new job.
- **Any MISSING**: task is returned to frontend as `BLOCKED` with `MissingCapabilityRequest` list.
- **Any PARTIAL / NOT_CONFIGURED**: current ordered execution pauses honestly at the capability gap; it does not silently skip the step or claim completion.
- **Requires confirmation**: task is sent through `ActionBroker` with `pending_action_id`; never `confirmed=True` inline.

---

## What CORE-4A Does NOT Do

- Does NOT implement voice input or Android integration.
- Does NOT implement full EXE packaging.
- Does NOT bypass ActionBroker or confirmation flows.
- Does NOT fake capabilities as available.
- Does NOT auto-build tools without user approval.
- Does NOT rewrite the existing Job System (TASK-1).

---

## CORE-5A Execution Addendum

`TaskPlan` matching remains the CORE-4A planning surface. Actual ordered execution is
now delegated to the authoritative CORE-5A state machine described in
`docs/TASK_STATE_MACHINE.md`.

- Safe/read-only available steps execute through ActionBroker in order.
- A later gap or confirmation pause preserves earlier broker-backed results.
- Missing, partial, configured-only, reasoning-only, and non-executable steps are not
  silently skipped or marked complete.
- Task progress counts only real `SUCCESS` results recorded for completed steps.
- Tool Builder remains plan-only.
