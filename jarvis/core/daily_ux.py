from __future__ import annotations

import json
import os
from typing import Any

from jarvis.backend.api_security import BIND_HOST_ENV, evaluate_bind_safety
from jarvis.core.result import CoreResult, CoreStatus


class DailyUxService:
    def __init__(self, runtime: Any, core: Any) -> None:
        self.runtime = runtime
        self.core = core

    def status(self, source: str) -> CoreResult:
        components = self._components()
        groups = _group_components(components)
        message = _grouped_message("A.R.I.S. Status", groups)
        overall = CoreStatus.PARTIAL if any(groups[key] for key in ["PARTIAL", "NOT_CONFIGURED", "FAILED"]) else CoreStatus.OK
        return CoreResult(
            status=overall,
            message=message,
            details={"components": components, "groups": groups},
            source=source,
            module="daily_status",
            capability_id="core.status",
            suggested_next_step=self._next_step(components),
        )

    def diagnostics(self, source: str) -> CoreResult:
        components = self._components()
        critical = [item for item in components if item["status"] == "FAILED"]
        partial = [item for item in components if item["status"] == "PARTIAL"]
        missing = [item for item in components if item["status"] == "NOT_CONFIGURED"]
        safe_repairs = [
            "odświeżenie Capability Registry",
            "ponowne wczytanie manifestów pluginów",
            "odtworzenie brakujących lokalnych folderów runtime",
            "walidacja lokalnych aliasów aplikacji",
            "wyczyszczenie niekrytycznego cache statusu",
        ]
        user_decisions = [
            item["name"]
            for item in missing
            if item["id"] in {"web_search", "android", "voice", "llm"}
        ]
        next_step = self._next_step(components)
        message = (
            "Diagnostyka A.R.I.S.:\n"
            f"1. Krytyczne problemy: {_names(critical)}\n"
            f"2. Częściowe funkcje: {_names(partial)}\n"
            f"3. Nieskonfigurowane integracje: {_names(missing)}\n"
            f"4. Bezpieczne naprawy możliwe teraz: {', '.join(safe_repairs)}\n"
            f"5. Wymagają decyzji użytkownika: {', '.join(user_decisions) or 'brak'}\n"
            f"6. Następny najlepszy krok: {next_step or 'brak'}"
        )
        return CoreResult(
            status=CoreStatus.FAILED if critical else CoreStatus.PARTIAL if partial or missing else CoreStatus.OK,
            message=message,
            details={
                "components": components,
                "critical_problems": critical,
                "partial_features": partial,
                "not_configured": missing,
                "safe_repairs_available": safe_repairs,
                "requires_user_decision": user_decisions,
                "do_not_touch_yet": ["remote access", "full voice pipeline", "Android app UI", "automatic installs"],
            },
            source=source,
            module="daily_diagnostics",
            capability_id="health.check",
            suggested_next_step=next_step,
        )

    def capability_help(self, source: str, status_filter: str | None = None) -> CoreResult:
        groups = self.core.capabilities.grouped()
        selected = groups
        if status_filter:
            selected = {status_filter: groups.get(status_filter, [])}
        lines = ["A.R.I.S. — praktyczne możliwości:"]
        for status in ["OK", "PARTIAL", "NOT_CONFIGURED", "UNSUPPORTED", "FAILED"]:
            items = selected.get(status, [])
            if not items:
                continue
            lines.append(f"{status}:")
            lines.extend(
                f"- {item['name']}: „{item['command_examples'][0]}”"
                for item in items
                if item.get("command_examples")
            )
        return CoreResult(
            status=CoreStatus.OK,
            message="\n".join(lines),
            details={"groups": selected, "status_filter": status_filter},
            source=source,
            module="capability_registry",
            capability_id="core.help",
        )

    def onboarding(self, source: str, configuration_focus: bool = False) -> CoreResult:
        setup = self.runtime.setup_assistant.status()
        next_step = str(setup.get("next_step", "Uruchom „pokaż status”."))
        message = (
            "A.R.I.S. działa lokalnie. Zacznij od: „pokaż status”, „co możesz zrobić?”, "
            "„pokaż pamięć” lub „odpal Discorda”. "
            "Częściowe są rutyny, pluginy i planner. "
            "Voice, Android i web search wymagają konfiguracji. Remote access nie jest gotowy."
        )
        if configuration_focus:
            message += f" Najbliższy krok konfiguracji: {next_step}"
        return CoreResult(
            status=CoreStatus.PARTIAL,
            message=message,
            details={
                "start_commands": ["pokaż status", "co możesz zrobić?", "sprawdź co nie działa"],
                "configuration": {
                    "ollama": "docs/OLLAMA_SETUP.md",
                    "web_search": "Skonfiguruj SearXNG, potem uruchom tools/check_live_web_research.py.",
                    "android": "docs/ANDROID_SETUP.md",
                    "voice": "NOT_CONFIGURED",
                    "remote_access": "NOT_READY",
                },
                "next_setup_step": next_step,
            },
            source=source,
            module="daily_onboarding",
            capability_id="daily.onboarding",
            suggested_next_step=next_step,
        )

    def jobs(self, source: str, current_only: bool = False) -> CoreResult:
        pending = self.runtime.action_queue.pending_confirmation()
        recent = [item.to_dict() for item in self.runtime.action_queue.recent(limit=5)]
        active = [item for item in recent if item["status"] in {"PENDING", "NEEDS_CONFIRMATION"}]
        gui_request = self.runtime.runtime_activity.status()["active_request"]
        if gui_request is not None:
            message = f"A.R.I.S. obsługuje żądanie GUI. Etap: {gui_request['state']}."
        elif pending is not None:
            message = f"Aktywne zadania: {len(active)}. Jedna akcja czeka na potwierdzenie."
        else:
            message = "Brak aktywnych zadań. Pełny system zadań jest PARTIAL i nie wykonuje pracy w tle."
        return CoreResult(
            status=CoreStatus.PARTIAL,
            message=message,
            details={
                "active": active,
                "gui_active_request": gui_request,
                "pending_confirmation": pending.to_dict() if pending else None,
                "recent": [] if current_only else recent,
                "background_job_system": "NOT_CONFIGURED",
                "fake_background_execution": False,
            },
            source=source,
            module="daily_jobs",
            capability_id="daily.current_activity" if current_only else "daily.jobs",
        )

    def safe_repair(self, source: str) -> CoreResult:
        repaired: list[dict[str, Any]] = []
        failed: list[dict[str, Any]] = []
        for path in [self.runtime.config.data_dir, self.runtime.config.logs_dir]:
            try:
                existed = path.exists()
                path.mkdir(parents=True, exist_ok=True)
                repaired.append({"action": "ensure_runtime_folder", "path": str(path), "changed": not existed})
            except OSError as exc:
                failed.append({"action": "ensure_runtime_folder", "path": str(path), "error": str(exc)})

        try:
            aliases_path = self.runtime.config.data_dir / "app_aliases.json"
            aliases = json.loads(aliases_path.read_text(encoding="utf-8") or "{}") if aliases_path.exists() else {}
            if not isinstance(aliases, dict):
                raise ValueError("app_aliases.json must contain an object.")
            repaired.append({"action": "validate_app_aliases", "valid": True, "changed": False, "count": len(aliases)})
        except (OSError, ValueError, json.JSONDecodeError) as exc:
            failed.append({"action": "validate_app_aliases", "error": str(exc), "changed": False})

        plugins = self.runtime.plugins.load()
        repaired.append({"action": "reload_plugin_manifests", "changed": False, "count": len(plugins)})
        self.core.refresh_capabilities()
        repaired.append({"action": "refresh_capability_registry", "changed": True, "count": len(self.core.capabilities.list())})
        self.runtime._fast_status_cache = None
        self.runtime._fast_status_cached_at = 0.0
        repaired.append({"action": "clear_status_cache", "changed": True})
        model_runtime = self.runtime.model_runtime.status()
        repaired.append(
            {
                "action": "inspect_cached_model_runtime",
                "changed": False,
                "state": model_runtime["state"],
                "downloads_models": False,
            }
        )

        status = CoreStatus.PARTIAL if failed else CoreStatus.OK
        return CoreResult(
            status=status,
            message=f"Bezpieczny repair pass zakończony. Naprawy/sprawdzenia: {len(repaired)}; błędy: {len(failed)}. Nie instalowano pakietów i nie zmieniano konfiguracji.",
            details={
                "repairs": repaired,
                "failed": failed,
                "forbidden_actions_performed": [],
                "installed_packages": False,
                "modified_config": False,
                "deleted_user_files": False,
            },
            source=source,
            module="safe_repair",
            capability_id="repair.safe_fix",
            suggested_next_step="Uruchom „sprawdź co nie działa”, aby zobaczyć aktualny stan.",
        )

    def _components(self) -> list[dict[str, Any]]:
        from jarvis.backend import windows_runtime
        runtime_data = windows_runtime.runtime_status()
        autostart_enabled = runtime_data["autostart_enabled"]
        backend_running = runtime_data["backend_running"]
        gui_running = runtime_data["gui_running"]

        capabilities = {item.capability_id: item for item in self.core.capabilities.list()}
        bind = evaluate_bind_safety(os.environ.get(BIND_HOST_ENV, "127.0.0.1"))
        recent_errors = self.runtime.health_monitor._recent_errors(limit=5)
        model_runtime = self.runtime.model_runtime.status()
        gui_runtime = self.runtime.runtime_activity.status()
        agent_runtime = self.core.agent_brain.status()
        web_provider = self.runtime.web_search.provider_status(probe=False)
        definitions = [
            ("core", "A.R.I.S. Core", CoreStatus.OK, "Centralny entrypoint działa."),
            ("backend_security", "Bezpieczeństwo backendu", _bind_core_status(bind.status), bind.message),
            ("command_router", "Command Router", CoreStatus.OK, "Fast Router i NCU są dostępne."),
            ("action_broker", "Action Broker", CoreStatus.OK, f"Tryb: {self.runtime.broker.state.mode.value}."),
            ("windows_runtime", "Windows Runtime", CoreStatus.OK, f"Backend: {'aktywny' if backend_running else 'nieaktywny'} (PID: {runtime_data['backend_pid']}), GUI: {'aktywne' if gui_running else 'nieaktywne'} (PID: {runtime_data['gui_pid']})."),
            ("autostart", "Autostart", CoreStatus.OK if autostart_enabled else CoreStatus.NOT_CONFIGURED, "Włączony (skrót w folderze startowym)." if autostart_enabled else "Wyłączony (brak skrótu)."),
            ("package_status", "EXE/MSI Paczkowanie", CoreStatus.PARTIAL, "Instalator MSI i paczkowanie EXE nie są zaimplementowane w tej fazie."),
            ("memory", "Pamięć", capabilities["memory.list"].status, "Lokalna pamięć SQLite."),
            ("notes", "Notatki", capabilities["notes.list"].status, "Lokalne notatki SQLite."),
            ("apps", "Automatyzacja aplikacji", capabilities["app.open"].status, "Uruchamianie zależy od konfiguracji i weryfikacji aplikacji."),
            (
                "web_search",
                "Web Research/Search",
                capabilities["web.research"].status,
                (
                    f"SearXNG: {web_provider['status']}; endpoint: "
                    f"{web_provider['url'] or 'NOT_CONFIGURED'}; live probe uruchamia jawne polecenie."
                ),
            ),
            ("android", "Android", capabilities["android.status"].status, "Brak dostawcy oznacza brak dostarczenia."),
            ("voice", "Voice", capabilities["voice.status"].status, "STT/TTS nie są udawane."),
            ("llm", "LLM/Ollama", capabilities["llm.status"].status, "Stan runtime modelu."),
            ("ollama_runtime", "Ollama startup/warmup", capabilities["model.status"].status, model_runtime["message"]),
            ("gui_responsiveness", "Responsywność GUI", capabilities["gui.status"].status, f"Aktywne żądanie: {gui_runtime['active_request_state']}."),
            ("agent_brain", "Universal Agent Brain", capabilities["agent.understand_intent"].status, "IntentFrame i dopasowanie Capability Registry są dostępne."),
            ("context_adaptation", "Adaptacja kontekstu", capabilities["agent.context_status"].status, f"Kontekst: {agent_runtime['current_inferred_context']['inferred_context']}."),
            ("routines", "Rutyny", capabilities["routine.list"].status, "Lista i preview bez wykonawcy."),
            ("plugins", "Pluginy", capabilities["plugin.status"].status, "Manifesty bez wykonywalnego kodu pluginów."),
            (
                "recent_errors",
                "Ostatnie błędy runtime",
                CoreStatus.PARTIAL if recent_errors else CoreStatus.OK,
                f"Liczba ostatnich błędów: {len(recent_errors)}.",
            ),
        ]
        details = {
            "recent_errors": recent_errors,
            "ollama_runtime": model_runtime,
            "gui_responsiveness": gui_runtime,
            "agent_brain": agent_runtime,
            "context_adaptation": agent_runtime["current_inferred_context"],
            "web_search": web_provider,
            "windows_runtime": runtime_data,
        }
        return [
            {"id": item_id, "name": name, "status": status.value, "message": message, "details": details.get(item_id)}
            for item_id, name, status, message in definitions
        ]

    def _next_step(self, components: list[dict[str, Any]]) -> str | None:
        failed = next((item for item in components if item["status"] == "FAILED"), None)
        if failed:
            return f"Sprawdź komponent: {failed['name']}."
        priorities = ["ollama_runtime", "llm", "web_search", "android", "voice"]
        by_id = {item["id"]: item for item in components}
        for item_id in priorities:
            item = by_id.get(item_id)
            if item and item["status"] == "NOT_CONFIGURED":
                return f"Skonfiguruj komponent: {item['name']}."
        partial = next((item for item in components if item["status"] == "PARTIAL"), None)
        return f"Sprawdź ograniczenia komponentu: {partial['name']}." if partial else None


def _group_components(components: list[dict[str, Any]]) -> dict[str, list[dict[str, Any]]]:
    groups = {status.value: [] for status in CoreStatus}
    for item in components:
        groups.setdefault(str(item["status"]), []).append(item)
    return groups


def _grouped_message(title: str, groups: dict[str, list[dict[str, Any]]]) -> str:
    lines = [f"{title}:"]
    for status in ["OK", "PARTIAL", "NOT_CONFIGURED", "FAILED"]:
        items = groups.get(status, [])
        lines.append(f"{status}: {', '.join(item['name'] for item in items) if items else 'brak'}")
    return "\n".join(lines)


def _names(items: list[dict[str, Any]]) -> str:
    return ", ".join(item["name"] for item in items) if items else "brak"


def _bind_core_status(status: str) -> CoreStatus:
    if status == "OK":
        return CoreStatus.OK
    if status == "PARTIAL":
        return CoreStatus.PARTIAL
    return CoreStatus.FAILED
