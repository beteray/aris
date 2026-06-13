"""
jarvis.core.task_planner
~~~~~~~~~~~~~~~~~~~~~~~~
Deterministic rule-based planner that converts a user goal into a TaskPlan.

Design rules (CORE-4A):
  - Never generates fake steps that bypass ActionBroker.
  - Never marks a step READY if the capability is missing.
  - For unknown goals → always generates a safe "brain.plan" fallback step.
  - Multi-step decomposition is rule-based; LLM-assisted draft is future work.
  - Returns a complete TaskPlan; never raises.
"""
from __future__ import annotations

from typing import Any

from jarvis.core.universal_task import (
    StepStatus,
    TaskPlan,
    TaskStep,
    UniversalTask,
)


# ---------------------------------------------------------------------------
# Step templates per domain
# Tuple: (description, capability_id, params_factory, is_safe_readonly)
# ---------------------------------------------------------------------------

_StepTemplate = tuple[str, str | None, dict[str, Any], bool]

_DOMAIN_STEPS: dict[str, list[_StepTemplate]] = {
    "core": [
        ("Sprawdź status A.R.I.S.", "core.status", {}, True),
        ("Zaproponuj następny krok", "brain.plan", {}, True),
    ],
    "web": [
        ("Wyszukaj informacje w sieci", "web.search", {}, True),
        ("Zbadaj temat i podsumuj wyniki", "web.research", {}, True),
    ],
    "file": [
        ("Wykonaj bezpieczną operację na plikach", "file.safe_operations", {}, True),
    ],
    "app_control": [
        ("Sprawdź, czy aplikacja jest uruchomiona", "app.check_running", {}, True),
        ("Otwórz aplikację", "app.open", {}, False),
    ],
    "pc_diagnostics": [
        ("Uruchom health check systemu", "health.check", {}, True),
        ("Sprawdź status A.R.I.S.", "core.status", {}, True),
    ],
    "coding": [
        ("Otwórz folder projektu w edytorze", "app.open", {"app": "VS Code"}, False),
        ("Wykonaj bezpieczną operację na plikach", "file.safe_operations", {}, True),
    ],
    "memory": [
        ("Zapisz informację w pamięci", "memory.save", {}, False),
        ("Wyszukaj w pamięci", "memory.search", {}, True),
    ],
    "notes": [
        ("Utwórz notatkę", "notes.create", {}, False),
        ("Wylistuj notatki", "notes.list", {}, True),
    ],
    "routine": [
        ("Wylistuj dostępne rutyny", "routine.list", {}, True),
        ("Zaplanuj wykonanie rutyny", "brain.plan", {}, True),
    ],
    "android": [
        ("Sprawdź status Android", "android.status", {}, True),
        ("Wyślij wiadomość na telefon", "android.send", {}, False),
    ],
    "voice": [
        ("Sprawdź status głosowy", "voice.status", {}, True),
    ],
    "settings": [
        ("Sprawdź status konfiguracji", "core.status", {}, True),
        ("Zaproponuj zmianę ustawień", "brain.plan", {}, True),
    ],
    "plugin": [
        ("Sprawdź status pluginów", "plugin.status", {}, True),
        ("Zaplanuj integrację pluginu", "brain.plan", {}, True),
    ],
    "chat": [
        ("Wyślij zapytanie do modelu językowego", "llm.chat", {}, True),
    ],
    "runtime": [
        ("Sprawdź status runtime A.R.I.S.", "runtime.status", {}, True),
        ("Otwórz logi runtime", "runtime.open_logs", {}, True),
    ],
    "unknown": [
        ("Przeanalizuj cel i zaproponuj plan", "brain.plan", {}, True),
    ],
    "mixed": [
        ("Przeanalizuj złożony cel", "brain.plan", {}, True),
        ("Sprawdź dostępne zdolności", "core.status", {}, True),
    ],
}

# Fallback steps used when domain has no template or templates list is empty
_FALLBACK_STEPS: list[_StepTemplate] = [
    ("Przeanalizuj cel i zaproponuj plan", "brain.plan", {}, True),
]


def _build_summary(goal: str, domain: str, n_steps: int) -> str:
    return (
        f"Plan dla celu: \"{goal}\" (domena: {domain}). "
        f"Liczba krokow: {n_steps}."
    )


class TaskPlanner:
    """
    Converts a UniversalTask into a TaskPlan using deterministic rules.

    Never raises. Returns a usable TaskPlan even for unknown domains.
    CapabilityMatcher is responsible for assigning real step statuses;
    TaskPlanner sets all steps to MISSING by default (conservative).
    """

    def plan(self, task: UniversalTask) -> TaskPlan:
        """
        Create a TaskPlan for *task*.

        Steps are initially created with step_status=MISSING.
        CapabilityMatcher will resolve them to their real status.
        """
        templates = _DOMAIN_STEPS.get(task.domain) or _FALLBACK_STEPS

        steps: list[TaskStep] = []
        for description, capability_id, params, _readonly in templates:
            step = TaskStep(
                description=description,
                capability_id=capability_id,
                params=dict(params),
                step_status=StepStatus.MISSING,  # will be resolved by matcher
            )
            steps.append(step)

        plan = TaskPlan(
            steps=steps,
            summary=_build_summary(task.goal, task.domain, len(steps)),
        )
        return plan

    def plan_custom(
        self,
        task: UniversalTask,
        step_specs: list[dict],
    ) -> TaskPlan:
        """
        Build a TaskPlan from an explicit list of step specifications.

        Each spec dict: {"description": str, "capability_id": str|None, "params": dict}
        Used for future LLM-assisted planning or manual overrides.
        """
        steps: list[TaskStep] = []
        for spec in step_specs:
            step = TaskStep(
                description=str(spec.get("description", "Krok")),
                capability_id=spec.get("capability_id"),
                params=dict(spec.get("params", {})),
                step_status=StepStatus.MISSING,
            )
            steps.append(step)

        plan = TaskPlan(
            steps=steps,
            summary=_build_summary(task.goal, task.domain, len(steps)),
        )
        return plan
