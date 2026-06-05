from __future__ import annotations

from dataclasses import replace

from jarvis.backend.action_types import ActionResult, ActionStatus


def build_action_feedback(result: ActionResult) -> dict[str, str]:
    module = result.tool_name.split(".", 1)[0] if result.tool_name else "unknown"
    technical = result.message
    suggested = "Review the action details and try again."
    human = result.message

    if result.status == ActionStatus.SUCCESS:
        human = "Action completed successfully."
        suggested = "No action needed."
    elif result.status == ActionStatus.NEEDS_CONFIRMATION:
        human = "This action needs confirmation before Jarvis continues."
        suggested = f"Confirm with {result.required_confirmation or 'the requested'} confirmation."
    elif result.status == ActionStatus.BLOCKED:
        human = "This action was blocked by the safety policy."
        suggested = "Check the target, permission mode, and safety reason before retrying."
    elif result.status == ActionStatus.NOT_CONFIGURED:
        if result.tool_name.startswith("android"):
            human = "Nie moge wyslac na telefon, bo zaden obslugiwany most Android nie jest skonfigurowany."
            suggested = "Configure ntfy topic or android.syncthing.shared_folder in data/config.json."
        else:
            human = "This module is not configured yet."
            suggested = "Configure the module before using this action."
    elif result.status == ActionStatus.NOT_FOUND:
        human = "Jarvis could not find that tool."
        suggested = "Check the tool name or plugin registration."
    elif result.status == ActionStatus.ERROR:
        human = "The action failed with an error."
        suggested = "Check the technical message and recent logs."
    elif result.status == ActionStatus.STOPPED:
        human = "Emergency stop is active."
        suggested = "Clear emergency stop before running non-read-only actions."

    return {
        "human_message": human,
        "technical_message": technical,
        "module_name": module,
        "suggested_next_step": suggested,
    }


def with_action_feedback(result: ActionResult) -> ActionResult:
    data = dict(result.data)
    data["feedback"] = build_action_feedback(result)
    return replace(result, data=data)
