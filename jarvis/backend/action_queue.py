from __future__ import annotations

import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum
from typing import Any

from jarvis.ai.natural_command_understanding import NcuAction, ParsedCommand
from jarvis.backend.action_broker import ActionBroker
from jarvis.backend.action_feedback import with_action_feedback
from jarvis.backend.action_types import ActionResult, ActionStatus
from jarvis.backend.logger import JsonlLogger
from jarvis.backend.simulation_engine import SimulationEngine
from jarvis.backend.status import FeatureStatus, HealthCheck


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


class QueueItemStatus(str, Enum):
    PENDING = "PENDING"
    COMPLETED = "COMPLETED"
    NEEDS_CONFIRMATION = "NEEDS_CONFIRMATION"
    BLOCKED = "BLOCKED"
    ERROR = "ERROR"
    NOT_CONFIGURED = "NOT_CONFIGURED"
    SIMULATED = "SIMULATED"


@dataclass
class QueueItem:
    id: str
    action: NcuAction
    status: QueueItemStatus = QueueItemStatus.PENDING
    result: dict[str, Any] | None = None
    created_at: str = field(default_factory=_now)

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "action": self.action.to_dict(),
            "status": self.status.value,
            "result": self.result,
            "created_at": self.created_at,
        }


class ActionQueue:
    def __init__(self, broker: ActionBroker, simulation_engine: SimulationEngine, logger: JsonlLogger) -> None:
        self.broker = broker
        self.simulation_engine = simulation_engine
        self.logger = logger
        self._items: list[QueueItem] = []
        self._pending_confirmation: QueueItem | None = None

    def run_parsed_command(
        self,
        parsed: ParsedCommand,
        simulate: bool = False,
        confirmed: bool = False,
        confirmation_kind: str | None = None,
    ) -> dict[str, Any]:
        if parsed.clarification_needed:
            return {
                "status": "CLARIFICATION_NEEDED",
                "message": parsed.clarification_question,
                "parsed": parsed.to_dict(),
                "items": [],
            }
        if not parsed.actions:
            return {
                "status": "NO_ACTION",
                "message": parsed.spoken_response,
                "parsed": parsed.to_dict(),
                "items": [],
            }

        items = [QueueItem(id=str(uuid.uuid4()), action=action) for action in parsed.actions]
        self._items.extend(items)
        completed: list[QueueItem] = []
        for item in items:
            result = self._run_item(
                item,
                parsed.original_text,
                simulate=simulate,
                confirmed=confirmed,
                confirmation_kind=confirmation_kind,
            )
            completed.append(item)
            if result.status == ActionStatus.NEEDS_CONFIRMATION:
                self._pending_confirmation = item
                break
        status = self._summarize_status(completed)
        payload = {
            "status": status,
            "message": self._message_for_status(status, parsed, completed),
            "parsed": parsed.to_dict(),
            "items": [item.to_dict() for item in completed],
            "pending_confirmation": self._pending_confirmation.to_dict() if self._pending_confirmation else None,
        }
        self.logger.action({"event": "queue_run", "simulate": simulate, "result": payload})
        return payload

    def confirm_pending(self, confirmation_kind: str | None = None, pending_id: str | None = None) -> dict[str, Any]:
        item = self._pending_confirmation
        if item is None:
            return {"status": "NO_PENDING_CONFIRMATION", "message": "No action is waiting for confirmation."}
        if pending_id is None or pending_id != item.id:
            return {
                "status": "INVALID_PENDING_CONFIRMATION",
                "message": "A matching pending action id is required for approval.",
                "pending_confirmation": item.to_dict(),
            }
        self._pending_confirmation = None
        result = self._run_item(
            item,
            item.action.original_text or "",
            simulate=False,
            confirmed=True,
            confirmation_kind=confirmation_kind or item.action.required_confirmation,
        )
        return {
            "status": item.status.value,
            "message": result.message,
            "item": item.to_dict(),
        }

    def pending_confirmation(self) -> QueueItem | None:
        return self._pending_confirmation

    def cancel_pending(self, pending_id: str | None = None) -> dict[str, Any]:
        item = self._pending_confirmation
        if item is not None and pending_id is not None and pending_id != item.id:
            return {
                "status": "INVALID_PENDING_CONFIRMATION",
                "message": "Pending action id does not match the action waiting for confirmation.",
                "pending_confirmation": item.to_dict(),
            }
        self._pending_confirmation = None
        return {
            "status": "CANCELLED" if item is not None else "NOTHING_TO_CANCEL",
            "message": "Pending action cancelled." if item is not None else "No pending action to cancel.",
            "item": item.to_dict() if item is not None else None,
        }

    def recent(self, limit: int = 20) -> list[QueueItem]:
        return self._items[-max(1, min(limit, 100)) :]

    def health_check(self) -> HealthCheck:
        return HealthCheck(
            name="action_queue",
            status=FeatureStatus.WORKING,
            message=f"{len(self._items)} queued action records retained.",
            details={"pending_confirmation": self._pending_confirmation is not None},
        )

    def _run_item(
        self,
        item: QueueItem,
        original_command: str,
        simulate: bool,
        confirmed: bool,
        confirmation_kind: str | None,
    ) -> ActionResult:
        if not item.action.implemented or not item.action.tool_name:
            result = ActionResult(
                action_id=item.id,
                tool_name=item.action.tool_name or item.action.intent,
                status=ActionStatus.NOT_CONFIGURED,
                message=f"{item.action.intent} is recognized but not implemented in this phase.",
                data={"target": item.action.target},
                requires_confirmation=item.action.requires_confirmation,
                required_confirmation=item.action.required_confirmation,
            )
            result = with_action_feedback(result)
        elif not simulate and item.action.tool_name.startswith("smart_home."):
            result = self._smart_home_preflight(item)
            if result is None:
                result = self.broker.execute(
                    item.action.tool_name,
                    args={
                        **item.action.args,
                        "__parsed_intent": item.action.intent,
                        "__action_plan": item.action.to_dict(),
                    },
                    original_command=original_command,
                    confirmed=confirmed,
                    confirmation_kind=confirmation_kind,
                )
        elif simulate:
            result = self.simulation_engine.simulate_action(
                item.action.tool_name,
                {
                    **item.action.args,
                    "__parsed_intent": item.action.intent,
                    "__action_plan": item.action.to_dict(),
                },
                original_command=original_command,
            )
        else:
            result = self.broker.execute(
                item.action.tool_name,
                args={
                    **item.action.args,
                    "__parsed_intent": item.action.intent,
                    "__action_plan": item.action.to_dict(),
                },
                original_command=original_command,
                confirmed=confirmed,
                confirmation_kind=confirmation_kind,
            )
        item.result = result.to_dict()
        item.status = self._queue_status_for_result(result, simulate)
        return result

    def _queue_status_for_result(self, result: ActionResult, simulate: bool) -> QueueItemStatus:
        if simulate and result.status == ActionStatus.SUCCESS:
            return QueueItemStatus.SIMULATED
        if result.status == ActionStatus.SUCCESS:
            return QueueItemStatus.COMPLETED
        if result.status == ActionStatus.NEEDS_CONFIRMATION:
            return QueueItemStatus.NEEDS_CONFIRMATION
        if result.status == ActionStatus.NOT_CONFIGURED:
            return QueueItemStatus.NOT_CONFIGURED
        if result.status == ActionStatus.BLOCKED:
            return QueueItemStatus.BLOCKED
        return QueueItemStatus.ERROR

    def _summarize_status(self, items: list[QueueItem]) -> str:
        statuses = {item.status for item in items}
        if QueueItemStatus.NEEDS_CONFIRMATION in statuses:
            return "NEEDS_CONFIRMATION"
        if QueueItemStatus.ERROR in statuses:
            return "ERROR"
        if QueueItemStatus.BLOCKED in statuses:
            return "BLOCKED"
        if QueueItemStatus.NOT_CONFIGURED in statuses:
            return "PARTIAL"
        if statuses == {QueueItemStatus.SIMULATED}:
            return "SIMULATED"
        if statuses == {QueueItemStatus.COMPLETED}:
            return "SUCCESS"
        return "PARTIAL"

    def _message_for_status(self, status: str, parsed: ParsedCommand, items: list[QueueItem]) -> str:
        results = [item.result for item in items if isinstance(item.result, dict)]
        tool_names = {str(result.get("tool_name", "")) for result in results}
        if tool_names and all(name in {"app.launch", "app_connector.launch"} for name in tool_names):
            return self._app_launch_message(items)
        if any(name.startswith("smart_home.") for name in tool_names):
            return self._smart_home_message(results)
        if "setup.status" in tool_names:
            result = next(result for result in results if result.get("tool_name") == "setup.status")
            next_step = str(result.get("data", {}).get("next_step", "")).strip()
            return f"Sprawdziłem rzeczywisty stan konfiguracji. {next_step}".strip()
        if "setup.plan" in tool_names:
            return "Przygotowałem wyłącznie plan konfiguracji. Żadna instalacja ani zmiana nie została wykonana."
        if "self_repair.plan" in tool_names:
            result = next(result for result in results if result.get("tool_name") == "self_repair.plan")
            return self._self_repair_message(result)
        if "notes.list" in tool_names and len(results) == 1:
            return self._notes_message(results[0])
        if tool_names & {"web.search", "web.research", "news.summary", "fact_check", "research.summary"} and len(results) == 1:
            return str(results[0].get("message", "Web/Search nie zwrócił odpowiedzi."))
        if "system.status" in tool_names and len(results) == 1:
            return str(results[0].get("message", "Status systemu jest niedostępny."))
        messages = {
            "NEEDS_CONFIRMATION": "Action is waiting for confirmation.",
            "ERROR": "One or more actions failed.",
            "BLOCKED": "One or more actions were blocked by safety rules.",
            "PARTIAL": "Some actions completed or were recognized, but at least one is not configured.",
            "SIMULATED": "Simulation completed without executing actions.",
            "SUCCESS": parsed.spoken_response,
        }
        return messages.get(status, parsed.spoken_response)

    def _smart_home_preflight(self, item: QueueItem) -> ActionResult | None:
        service = self.broker.context.smart_home
        if service is None:
            message = "Smart Home jest wyłączony albo nieskonfigurowany. Nie mam żadnej podłączonej lampy do sterowania."
        else:
            status = service.status()
            raw_status = str(status.get("status", "NOT_CONFIGURED"))
            if raw_status in {"DISABLED", "NOT_CONFIGURED"}:
                message = "Smart Home jest wyłączony albo nieskonfigurowany. Nie mam żadnej podłączonej lampy do sterowania."
            elif item.action.tool_name in {
                "smart_home.turn_on_light",
                "smart_home.turn_off_light",
                "smart_home.toggle_light",
                "smart_home.set_brightness",
                "smart_home.set_color",
                "smart_home.set_color_temperature",
            } and int(status.get("entity_count", 0)) == 0:
                message = "Nie znalazłem skonfigurowanej lampy/pokoju. Dodaj urządzenie albo alias w Smart Home."
            else:
                return None
        return with_action_feedback(
            ActionResult(
                action_id=item.id,
                tool_name=item.action.tool_name or "smart_home",
                status=ActionStatus.NOT_CONFIGURED,
                message=message,
                data={"target": item.action.target},
                verification={"verified": False, "executed": False},
            )
        )

    def _app_launch_message(self, items: list[QueueItem]) -> str:
        verified: list[str] = []
        unverified: list[str] = []
        failures: list[str] = []
        for item in items:
            result = item.result or {}
            target = str(item.action.target or result.get("data", {}).get("display_name") or "aplikacji")
            if result.get("status") == ActionStatus.SUCCESS.value:
                if bool(result.get("verification", {}).get("verified")):
                    verified.append(target)
                else:
                    unverified.append(target)
            else:
                if result.get("status") == ActionStatus.NOT_CONFIGURED.value and result.get("data", {}).get("status") == "NOT_FOUND":
                    failures.append(self._missing_app_message(target))
                else:
                    failures.append(f"Nie udało się uruchomić {target}. Powód: {result.get('message', 'nieznany błąd')}")
        messages: list[str] = []
        if verified:
            messages.extend(self._verified_app_message(target) for target in verified)
        if unverified:
            messages.extend(self._unverified_app_message(target) for target in unverified)
        messages.extend(failures)
        return " ".join(messages) or "Nie wykonano żadnego polecenia otwarcia."

    def _notes_message(self, result: dict[str, Any]) -> str:
        notes = result.get("data", {}).get("notes", [])
        if not isinstance(notes, list) or not notes:
            return "Nie masz jeszcze zapisanych notatek."
        lines = []
        for index, note in enumerate(notes[:5], start=1):
            if isinstance(note, dict):
                lines.append(f"{index}) {str(note.get('content') or note.get('title') or '').strip()}")
        return "Najnowsze notatki: " + " ".join(lines)

    def _self_repair_message(self, result: dict[str, Any]) -> str:
        diagnosis = result.get("data", {}).get("diagnosis", {})
        components = diagnosis.get("components", {}) if isinstance(diagnosis, dict) else {}
        labels = {
            "ollama_server": "Ollama", "ollama_models": "modele", "app_connectors": "aplikacje",
            "android_bridge": "Android", "searxng": "Web/Search", "faster_whisper_cli": "STT",
            "piper_tts": "TTS", "microphone": "mikrofon", "output_audio": "audio", "smart_home": "Smart Home",
        }
        working = [label for name, label in labels.items() if components.get(name, {}).get("status") == "WORKING"]
        partial = [label for name, label in labels.items() if components.get(name, {}).get("status") == "PARTIAL"]
        missing = [label for name, label in labels.items() if components.get(name, {}).get("status") in {"NOT_CONFIGURED", "DISABLED", "ERROR"}]
        next_step = str(diagnosis.get("next_step", "")).replace("Najbliższy krok:", "").strip()
        parts = [f"Sprawdziłem Jarvisa. Działa: {', '.join(working) or 'rdzeń, notatki, NCU i status'}."]
        if partial:
            parts.append(f"Częściowo działa: {', '.join(partial)}.")
        if missing:
            parts.append(f"Nie skonfigurowano: {', '.join(missing)}.")
        if next_step:
            parts.append(f"Najlepszy następny krok: {next_step}")
        parts.append("Niczego nie zmieniono.")
        return " ".join(parts)

    def _app_name(self, target: str) -> str:
        return {"discord": "Discord", "spotify": "Spotify", "vscode": "VS Code"}.get(target.casefold(), target)

    def _verified_app_message(self, target: str) -> str:
        if target.casefold() in {"discord", "spotify", "vscode", "chrome", "edge"}:
            return f"{self._app_name(target)} jest otwarty."
        return f"Otworzyłem {target}."

    def _app_object_name(self, target: str) -> str:
        return {"discord": "Discorda", "spotify": "Spotify", "vscode": "VS Code"}.get(target.casefold(), target)

    def _unverified_app_message(self, target: str) -> str:
        if target.casefold() in {"discord", "spotify", "vscode", "chrome", "edge"}:
            return f"Wysłałem polecenie otwarcia {self._app_object_name(target)}, ale nie mogę jeszcze potwierdzić okna."
        return f"Wysłałem polecenie otwarcia {target}, ale nie mogę potwierdzić wyniku."

    def _missing_app_message(self, target: str) -> str:
        known = {"discord": "Discorda", "spotify": "Spotify", "vscode": "VS Code"}
        if target.casefold() in known:
            return f"Nie znalazłem {known[target.casefold()]}. Możesz dodać ścieżkę w ustawieniach aplikacji."
        return f"Nie znalazłem aplikacji {target}. Możesz dodać ścieżkę w ustawieniach aplikacji."

    def _smart_home_message(self, results: list[dict[str, Any]]) -> str:
        result = results[-1]
        if result.get("status") != ActionStatus.SUCCESS.value:
            return str(result.get("message", "Akcja Smart Home nie została wykonana."))
        if bool(result.get("verification", {}).get("verified")):
            return "Zgaszone." if result.get("tool_name") == "smart_home.turn_off_light" else str(result.get("message", ""))
        return str(result.get("message", "Home Assistant przyjął polecenie, ale wyniku nie potwierdzono."))

    def _join_targets(self, targets: list[str]) -> str:
        if len(targets) <= 1:
            return targets[0] if targets else ""
        return ", ".join(targets[:-1]) + f" i {targets[-1]}"
