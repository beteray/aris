from __future__ import annotations

import unicodedata
import os
from typing import Any

from jarvis.backend.api_security import BIND_HOST_ENV, evaluate_bind_safety
from jarvis.backend.permissions import RiskLevel, confirmation_for_risk
from jarvis.backend.status import FeatureStatus
from jarvis.core.brain import BrainPlanner
from jarvis.core.capability_registry import Capability, CapabilityRegistry
from jarvis.core.result import CoreResult, CoreStatus, normalize_result


SUPPORTED_SOURCES = {"text", "cli", "gui", "api", "voice", "android"}


class ArisCore:
    def __init__(self, runtime: Any) -> None:
        self.runtime = runtime
        self.capabilities = CapabilityRegistry()
        self.brain = BrainPlanner(runtime)
        self._register_capabilities()

    def handle_user_input(
        self,
        text: str,
        source: str = "text",
        context: dict[str, Any] | None = None,
        include_debug: bool = False,
    ) -> dict[str, Any]:
        clean = text.strip()
        clean_source = source if source in SUPPORTED_SOURCES else "text"
        if not clean:
            return CoreResult(
                status=CoreStatus.FAILED,
                message="Polecenie nie może być puste.",
                source=clean_source,
                suggested_next_step="Wpisz polecenie lub zapytaj: „co możesz zrobić?”.",
            ).to_dict()

        normalized = _normalize(clean)
        direct = self._direct_capability(normalized)
        if direct is not None:
            return self.execute_capability(direct[0], direct[1], source=clean_source, include_debug=include_debug)

        fast = self.runtime.handle_fast_path(clean, source=f"aris_core:{clean_source}")
        if fast is not None:
            return normalize_result(
                fast,
                source=clean_source,
                module="fast_router",
                capability_id=_fast_capability_id(fast),
                include_debug=include_debug,
            ).to_dict()

        parsed = self.runtime.ncu.parse(clean)
        if parsed.actions or parsed.clarification_needed or parsed.goal == "emergency_stop":
            raw = self.runtime.handle_natural_command(clean)
            return normalize_result(
                raw,
                source=clean_source,
                module="capability_router",
                capability_id=self._capability_for_parsed(parsed),
                include_debug=include_debug,
            ).to_dict()

        if self.runtime._looks_action_like(clean):
            return self.brain.plan_request(clean, context, self.capabilities.to_dict()).to_dict()

        raw = self.runtime.handle_chat(clean)
        return normalize_result(
            raw,
            source=clean_source,
            module="legacy_chat_adapter",
            capability_id="llm.chat",
            include_debug=include_debug,
        ).to_dict()

    def execute_capability(
        self,
        capability_id: str,
        args: dict[str, Any] | None = None,
        *,
        source: str = "text",
        include_debug: bool = False,
        confirmed: bool = False,
        confirmation_kind: str | None = None,
    ) -> dict[str, Any]:
        capability = self.capabilities.get(capability_id)
        if capability is None:
            return CoreResult(
                status=CoreStatus.UNSUPPORTED,
                message=f"Nieznana zdolność: {capability_id}",
                source=source,
                capability_id=capability_id,
                suggested_next_step="Wyświetl dostępne zdolności przez core.help.",
            ).to_dict()
        arguments = dict(args or {})
        if capability_id == "core.help":
            return self._help(source).to_dict()
        if capability_id == "core.stop":
            raw = self.runtime.broker.trigger_emergency_stop(source=f"aris_core:{source}").to_dict()
        elif capability_id == "core.cancel":
            raw = self.runtime.action_queue.cancel_pending(arguments.get("pending_action_id"))
        elif capability_id == "health.check":
            return self._health(source).to_dict()
        elif capability.tool_name is None:
            return CoreResult(
                status=capability.status,
                message=f"{capability.name}: brak wykonywalnego handlera w tej fazie.",
                source=source,
                module=capability.owner,
                capability_id=capability_id,
                suggested_next_step="Sprawdź status konfiguracji lub wybierz inną zdolność.",
            ).to_dict()
        else:
            raw = self.runtime.broker.execute(
                capability.tool_name,
                args=arguments,
                original_command=f"aris core capability {capability_id}",
                confirmed=confirmed,
                confirmation_kind=confirmation_kind,
            ).to_dict()
        return normalize_result(
            raw,
            source=source,
            module=capability.owner,
            capability_id=capability_id,
            include_debug=include_debug,
        ).to_dict()

    def _help(self, source: str) -> CoreResult:
        groups = self.capabilities.grouped()
        labels = [
            ("OK", "OK"),
            ("PARTIAL", "PARTIAL"),
            ("NOT_CONFIGURED", "NOT_CONFIGURED"),
            ("UNSUPPORTED", "UNSUPPORTED"),
        ]
        lines = ["A.R.I.S. capabilities:"]
        for status, label in labels:
            items = groups.get(status, [])
            if items:
                lines.append(f"{label}: " + ", ".join(item["capability_id"] for item in items))
        return CoreResult(
            status=CoreStatus.OK,
            message="\n".join(lines),
            details={"groups": groups, "identity": {"primary": "A.R.I.S.", "legacy_alias": "Jarvis"}},
            source=source,
            module="capability_registry",
            capability_id="core.help",
        )

    def _health(self, source: str) -> CoreResult:
        report = self.runtime.health_monitor.run_checks().to_dict()
        checks = {item["name"]: item for item in report["checks"]}
        bind = evaluate_bind_safety(os.environ.get(BIND_HOST_ENV, "127.0.0.1"))
        selected = {
            "core": {"status": "OK", "message": "A.R.I.S. Core is active."},
            "command_router": checks.get("ncu"),
            "action_broker": checks.get("action_broker"),
            "memory": checks.get("database"),
            "notes": checks.get("database"),
            "apps": checks.get("app_discovery"),
            "web_search": checks.get("web_search"),
            "android": checks.get("android_bridge"),
            "voice_input": checks.get("voice_input"),
            "voice_output": checks.get("voice_output"),
            "plugins": {"status": "PARTIAL", "message": "Plugins are manifest-only.", "checks": [item for item in report["checks"] if item["name"].startswith("plugin:")]},
            "backend_security": {"status": bind.status, "message": bind.message},
            "recent_critical_errors": checks.get("last_errors"),
        }
        unhealthy = [name for name, item in selected.items() if isinstance(item, dict) and item.get("status") not in {"OK", "WORKING"}]
        return CoreResult(
            status=CoreStatus.PARTIAL if unhealthy else CoreStatus.OK,
            message=f"Sprawdzono centralne komponenty. Wymagają uwagi: {', '.join(unhealthy) if unhealthy else 'brak'}.",
            details={"components": selected, "health_summary": report["summary"]},
            source=source,
            module="health_monitor",
            capability_id="health.check",
            suggested_next_step="Uruchom „sprawdź czego brakuje”, aby zobaczyć zalecenia konfiguracji." if unhealthy else None,
        )

    def _direct_capability(self, normalized: str) -> tuple[str, dict[str, Any]] | None:
        routes: dict[str, tuple[str, dict[str, Any]]] = {
            "co mozesz zrobic": ("core.help", {}),
            "co potrafisz": ("core.help", {}),
            "help": ("core.help", {}),
            "pokaz status": ("core.status", {}),
            "sprawdz co nie dziala": ("health.check", {}),
            "pokaz pamiec": ("memory.list", {}),
            "pokaz rutyny": ("routine.list", {}),
            "otworz folder projektu": ("file.open_folder", {"path": "project"}),
        }
        return routes.get(normalized)

    def _capability_for_parsed(self, parsed: Any) -> str | None:
        if not parsed.actions:
            return None
        return _TOOL_CAPABILITIES.get(parsed.actions[0].tool_name)

    def _register_capabilities(self) -> None:
        ok = lambda: CoreStatus.OK
        partial = lambda: CoreStatus.PARTIAL
        unsupported = lambda: CoreStatus.UNSUPPORTED
        self._register("core.status", "Status A.R.I.S.", "Centralny status systemu.", "aris_core", ["pokaż status"], ok, RiskLevel.READ_ONLY, "system.status")
        self._register("core.help", "Pomoc A.R.I.S.", "Lista realnych zdolności według statusu.", "capability_registry", ["co możesz zrobić?"], ok, RiskLevel.READ_ONLY)
        self._register("core.stop", "Emergency stop", "Natychmiast zatrzymuje wykonywanie i wraca do SAFE.", "action_broker", ["stop"], ok, RiskLevel.READ_ONLY)
        self._register("core.cancel", "Anulowanie", "Anuluje oczekującą akcję.", "action_queue", ["anuluj"], ok, RiskLevel.READ_ONLY)
        self._register("health.check", "Centralna diagnostyka", "Sprawdza realny stan głównych komponentów.", "health_monitor", ["sprawdź co nie działa"], ok, RiskLevel.READ_ONLY)
        self._register("repair.safe_fix", "Plan bezpiecznej naprawy", "Tworzy plan naprawy bez wykonywania zmian.", "setup_assistant", ["napraw siebie"], partial, RiskLevel.READ_ONLY, "self_repair.plan")
        self._register("app.open", "Uruchamianie aplikacji", "Uruchamia skonfigurowaną aplikację z weryfikacją, jeśli możliwa.", "app_connectors", ["odpal Discorda", "odpal Spotify"], partial, RiskLevel.LOW_RISK, "app_connector.launch")
        self._register("app.close", "Zamykanie aplikacji", "Zamykanie aplikacji nie jest zaimplementowane.", "app_connectors", ["zamknij Discorda"], unsupported, RiskLevel.HIGH_RISK)
        self._register("app.check_running", "Status aplikacji", "Sprawdza status znanego konektora aplikacji.", "app_connectors", ["sprawdź status Discord"], partial, RiskLevel.READ_ONLY, "app_connector.status")
        self._register("file.open_folder", "Otwieranie folderu", "Otwiera jawnie wskazany dozwolony folder.", "safe_file_manager", ["otwórz folder projektu"], ok, RiskLevel.LOW_RISK, "files.open_folder")
        self._register("file.safe_operations", "Bezpieczne operacje plikowe", "Operacje ograniczone do dozwolonych folderów i brokera.", "safe_file_manager", ["pokaż pliki projektu"], ok, RiskLevel.READ_ONLY, "files.allowed_folders", undo=True)
        self._register("notes.create", "Tworzenie notatek", "Zapisuje lokalną notatkę SQLite.", "memory_store", ["zapisz notatkę: test"], ok, RiskLevel.LOW_RISK, "notes.create", undo=True)
        self._register("notes.list", "Lista notatek", "Odczytuje lokalne notatki.", "memory_store", ["pokaż notatki"], ok, RiskLevel.READ_ONLY, "notes.list")
        self._register("memory.save", "Zapis pamięci", "Zapisuje lokalną pamięć strukturalną przez Action Broker.", "memory_store", ["zapamiętaj ..."], ok, RiskLevel.LOW_RISK, "memory.save")
        self._register("memory.search", "Wyszukiwanie pamięci", "Wyszukiwanie embeddingowe wymaga modelu embedding.", "embedding_memory", ["wyszukaj w pamięci ..."], partial, RiskLevel.READ_ONLY)
        self._register("memory.list", "Lista pamięci", "Odczytuje lokalną pamięć strukturalną przez Action Broker.", "memory_store", ["pokaż pamięć"], ok, RiskLevel.READ_ONLY, "memory.list")
        self._register("routine.list", "Lista rutyn", "Rutyny można wyświetlić i podglądać.", "routines", ["pokaż rutyny"], partial, RiskLevel.READ_ONLY, "routines.list")
        self._register("routine.run", "Uruchamianie rutyn", "Scheduler i wykonywanie rutyn nie istnieją.", "routines", ["uruchom rutynę"], unsupported, RiskLevel.MEDIUM_RISK)
        self._register("web.search", "Wyszukiwanie internetowe", "Czyta wyniki wyłącznie przez skonfigurowany SearXNG.", "web_search", ["sprawdź w internecie Python"], self._web_status, RiskLevel.READ_ONLY, "web.search", requirements=["SearXNG"])
        self._register("browser.open_search", "Otwarcie wyszukiwania", "Jawnie otwiera wyszukiwanie w przeglądarce.", "web_search", ["otwórz wyszukiwanie Python"], ok, RiskLevel.LOW_RISK, "browser.open_search")
        self._register("android.status", "Status Android", "Pokazuje realny stan mostów Android.", "android_bridge", ["sprawdź telefon"], self._android_status, RiskLevel.READ_ONLY, "android.status")
        self._register("android.send", "Wysyłanie do Androida", "Dostarcza lub uczciwie kolejkuje przez skonfigurowany most.", "android_bridge", ["wyślij to na telefon"], self._android_status, RiskLevel.LOW_RISK, "android.send_text", requirements=["ntfy, Syncthing, KDE Connect lub ADB"])
        self._register("plugin.status", "Status pluginów", "Pluginy są obecnie manifest-only.", "plugin_manager", ["pokaż pluginy"], partial, RiskLevel.READ_ONLY, "plugins.health")
        self._register("voice.status", "Status głosu", "Pokazuje konfigurację STT/TTS bez udawania działania.", "voice", ["sprawdź głos"], self._voice_status, RiskLevel.READ_ONLY, "voice.status", requirements=["STT/TTS"])
        self._register("llm.status", "Status LLM", "Pokazuje realny stan Ollama i modeli.", "model_registry", ["sprawdź modele"], self._llm_status, RiskLevel.READ_ONLY)
        self._register("llm.chat", "Rozmowa LLM", "Rozmowa przez skonfigurowany lokalny model.", "legacy_chat_adapter", ["wyjaśnij mi ..."], self._llm_status, RiskLevel.READ_ONLY, requirements=["Ollama i model chat"])
        self._register("brain.plan", "Widoczny plan zadania", "Tworzy plan bez wykonywania jego kroków.", "brain_planner", ["wykonaj złożone zadanie"], partial, RiskLevel.READ_ONLY)

    def _register(
        self,
        capability_id: str,
        name: str,
        description: str,
        owner: str,
        examples: list[str],
        status_provider: Any,
        risk: RiskLevel,
        tool_name: str | None = None,
        undo: bool = False,
        requirements: list[str] | None = None,
    ) -> None:
        self.capabilities.register(
            Capability(
                capability_id=capability_id,
                name=name,
                description=description,
                owner=owner,
                command_examples=examples,
                status_provider=status_provider,
                risk=risk,
                requires_confirmation=confirmation_for_risk(risk) is not None,
                tool_name=tool_name,
                undo_supported=undo,
                configuration_requirements=requirements or [],
            )
        )

    def _web_status(self) -> CoreStatus:
        return _feature_to_core(self.runtime.web_search.health_check().status)

    def _android_status(self) -> CoreStatus:
        return _feature_to_core(self.runtime.android_bridge.health_check(self.runtime.connectors).status)

    def _voice_status(self) -> CoreStatus:
        statuses = [self.runtime.voice_input.health_check().status, self.runtime.voice_output.health_check().status]
        return CoreStatus.NOT_CONFIGURED if all(item == FeatureStatus.NOT_CONFIGURED for item in statuses) else CoreStatus.PARTIAL

    def _llm_status(self) -> CoreStatus:
        state = str(self.runtime.model_runtime.status().get("state", "COLD"))
        if state == "READY":
            return CoreStatus.OK
        if state == "ERROR":
            return CoreStatus.FAILED
        return CoreStatus.PARTIAL


def _normalize(value: str) -> str:
    text = unicodedata.normalize("NFKD", value.casefold())
    text = "".join(char for char in text if not unicodedata.combining(char)).replace("ł", "l")
    return " ".join(text.strip(" .,!?:;").split())


def _feature_to_core(status: FeatureStatus) -> CoreStatus:
    return {
        FeatureStatus.WORKING: CoreStatus.OK,
        FeatureStatus.PARTIAL: CoreStatus.PARTIAL,
        FeatureStatus.NOT_CONFIGURED: CoreStatus.NOT_CONFIGURED,
        FeatureStatus.DISABLED: CoreStatus.NOT_CONFIGURED,
        FeatureStatus.UNSUPPORTED: CoreStatus.UNSUPPORTED,
        FeatureStatus.COMING_SOON: CoreStatus.UNSUPPORTED,
        FeatureStatus.ERROR: CoreStatus.FAILED,
    }[status]


def _fast_capability_id(result: dict[str, Any]) -> str | None:
    kind = str(result.get("data", {}).get("kind", ""))
    return {"status": "core.status", "emergency_stop": "core.stop", "cancel": "core.cancel"}.get(kind)


_TOOL_CAPABILITIES = {
    "system.status": "core.status",
    "setup.status": "health.check",
    "self_repair.plan": "repair.safe_fix",
    "app.launch": "app.open",
    "app_connector.launch": "app.open",
    "app_connector.status": "app.check_running",
    "files.open_folder": "file.open_folder",
    "notes.create": "notes.create",
    "notes.list": "notes.list",
    "routines.list": "routine.list",
    "web.search": "web.search",
    "browser.open_search": "browser.open_search",
    "android.status": "android.status",
    "android.send_text": "android.send",
    "plugins.health": "plugin.status",
    "voice.status": "voice.status",
}
