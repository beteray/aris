from __future__ import annotations

import unicodedata
from typing import Any

from jarvis.backend.permissions import RiskLevel, confirmation_for_risk
from jarvis.backend.status import FeatureStatus
from jarvis.core.agent_brain import AgentBrain
from jarvis.core.brain import BrainPlanner
from jarvis.core.capability_registry import Capability, CapabilityRegistry
from jarvis.core.daily_ux import DailyUxService
from jarvis.core.result import CoreResult, CoreStatus, normalize_result
from jarvis.core.task_engine import TaskEngine
from jarvis.core.tool_builder import ToolBuilder


SUPPORTED_SOURCES = {"text", "cli", "gui", "api", "voice", "android"}


class ArisCore:
    def __init__(self, runtime: Any) -> None:
        self.runtime = runtime
        self.capabilities = CapabilityRegistry()
        self.brain = BrainPlanner(runtime)
        self._register_capabilities()
        self.agent_brain = AgentBrain(runtime, self.capabilities)
        self.daily = DailyUxService(runtime, self)
        self.task_engine = TaskEngine(
            registry=self.capabilities,
            job_store=runtime.jobs,
            broker=runtime.broker,
        )
        self.tool_builder = ToolBuilder()

    def refresh_capabilities(self) -> None:
        self.capabilities = CapabilityRegistry()
        self._register_capabilities()
        self.agent_brain.capability_registry = self.capabilities
        self.task_engine = TaskEngine(
            registry=self.capabilities,
            job_store=self.runtime.jobs,
            broker=self.runtime.broker,
        )

    def handle_user_input(
        self,
        text: str,
        source: str = "text",
        context: dict[str, Any] | None = None,
        include_debug: bool = False,
    ) -> dict[str, Any]:
        clean = _strip_identity_prefix(text.strip())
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
        broad_clarification = parsed.clarification_needed and any(
            marker in normalized
            for marker in ["nie wiem co", "co moge zrobic z", "co mozesz zrobic z", "najlepiej jak umiesz"]
        )
        if (parsed.actions or parsed.clarification_needed or parsed.goal == "emergency_stop") and not broad_clarification:
            raw = self.runtime.handle_natural_command(clean)
            return normalize_result(
                raw,
                source=clean_source,
                module="capability_router",
                capability_id=self._capability_for_parsed(parsed),
                include_debug=include_debug,
            ).to_dict()

        agent_result = self.agent_brain.handle_fallback(clean, source=clean_source, context=context)
        if agent_result is not None:
            return agent_result.to_dict()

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
            return self.daily.capability_help(source, arguments.get("status_filter")).to_dict()
        if capability_id == "core.status":
            return self.daily.status(source).to_dict()
        if capability_id == "health.check":
            return self.daily.diagnostics(source).to_dict()
        if capability_id == "repair.safe_fix":
            return self.daily.safe_repair(source).to_dict()
        if capability_id == "daily.onboarding":
            return self.daily.onboarding(source, bool(arguments.get("configuration_focus"))).to_dict()
        if capability_id == "daily.jobs":
            return self.daily.jobs(source).to_dict()
        if capability_id == "daily.current_activity":
            return self.daily.jobs(source, current_only=True).to_dict()
        if capability_id == "task.submit":
            goal = str(arguments.get("goal") or arguments.get("text") or "")
            domain = str(arguments.get("domain") or "unknown")
            if not goal:
                return CoreResult(
                    status=CoreStatus.FAILED,
                    message="task.submit wymaga parametru 'goal'.",
                    source=source,
                    capability_id=capability_id,
                ).to_dict()
            result = self.task_engine.submit(goal=goal, domain=domain)
            status = CoreStatus.OK if result.get("status") in ("READY", "PARTIAL", "EXECUTING") else CoreStatus.PARTIAL
            return CoreResult(
                status=status,
                message=f"Zadanie {'przesłane' if status == CoreStatus.OK else 'zablokowane'}: {result.get('status')}",
                details={"task": result},
                source=source,
                capability_id=capability_id,
            ).to_dict()
        if capability_id == "task.plan_only":
            goal = str(arguments.get("goal") or arguments.get("text") or "")
            domain = str(arguments.get("domain") or "unknown")
            if not goal:
                return CoreResult(
                    status=CoreStatus.FAILED,
                    message="task.plan_only wymaga parametru 'goal'.",
                    source=source,
                    capability_id=capability_id,
                ).to_dict()
            result = self.task_engine.plan_only(goal=goal, domain=domain)
            return CoreResult(
                status=CoreStatus.OK,
                message=f"Plan zadania ({result.get('status')})",
                details={"task": result},
                source=source,
                capability_id=capability_id,
            ).to_dict()
        if capability_id == "agent.understand_intent":
            return self.agent_brain.understand_result(
                str(arguments.get("text") or arguments.get("goal") or self.runtime.context_stack.get("last_user_command") or ""),
                source,
                arguments.get("context"),
            ).to_dict()
        if capability_id == "agent.plan_goal":
            return self.agent_brain.plan_result(
                str(arguments.get("text") or arguments.get("goal") or self.runtime.context_stack.get("last_user_command") or ""),
                source,
                arguments.get("context"),
            ).to_dict()
        if capability_id == "agent.match_capabilities":
            return self.agent_brain.match_result(
                str(arguments.get("text") or arguments.get("goal") or self.runtime.context_stack.get("last_user_command") or ""),
                source,
                arguments.get("context"),
            ).to_dict()
        if capability_id == "agent.explain_gap":
            return self.agent_brain.gap_result(source).to_dict()
        if capability_id == "agent.suggest_next_step":
            return self.agent_brain.suggestion_result(source).to_dict()
        if capability_id == "agent.context_status":
            return self.agent_brain.context_result(source).to_dict()
        if capability_id == "core.stop":
            raw = self.runtime.broker.trigger_emergency_stop(source=f"aris_core:{source}").to_dict()
        elif capability_id == "core.cancel":
            raw = self.runtime.action_queue.cancel_pending(arguments.get("pending_action_id"))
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

    def _direct_capability(self, normalized: str) -> tuple[str, dict[str, Any]] | None:
        routes: dict[str, tuple[str, dict[str, Any]]] = {
            "co mozesz zrobic": ("core.help", {}),
            "co potrafisz": ("core.help", {}),
            "help": ("core.help", {}),
            "pomoc": ("core.help", {}),
            "pokaz status": ("core.status", {}),
            "sprawdz co nie dziala": ("health.check", {}),
            "co nie dziala": ("health.check", {}),
            "co dziala": ("core.help", {"status_filter": "OK"}),
            "co jest nieskonfigurowane": ("core.help", {"status_filter": "NOT_CONFIGURED"}),
            "co jest czesciowe": ("core.help", {"status_filter": "PARTIAL"}),
            "co jest zepsute": ("core.help", {"status_filter": "FAILED"}),
            "napraw co mozesz": ("repair.safe_fix", {}),
            "pokaz pamiec": ("memory.list", {}),
            "pokaz rutyny": ("routine.list", {}),
            "pokaz zadania": ("daily.jobs", {}),
            "co teraz robisz": ("daily.current_activity", {}),
            "jak zaczac": ("daily.onboarding", {}),
            "jak cie skonfigurowac": ("daily.onboarding", {"configuration_focus": True}),
            "otworz folder projektu": ("file.open_folder", {"path": "project"}),
            "sprawdz modele": ("model.status", {}),
            "status modelu": ("model.status", {}),
            "uruchom ollama": ("model.start_ollama", {}),
            "rozgrzej model": ("model.warmup", {}),
            "status gui": ("gui.status", {}),
            "anuluj aktywne zadanie": ("gui.cancel_request", {}),
            "status kontekstu": ("agent.context_status", {}),
            "status internetu": ("web.provider_status", {}),
            "status researchu": ("web.provider_status", {}),
            "czy web research dziala": ("web.provider_status", {}),
            "skonfiguruj wyszukiwanie": ("web.setup_instructions", {}),
            "jak uruchomic searxng": ("web.setup_instructions", {}),
            "zrob live test researchu": ("web.live_smoke_test", {}),
            "sprawdz czy searxng dziala": ("web.searxng_status", {}),
            "jak skonfigurowac searxng": ("web.setup_searxng_help", {}),
            "skonfiguruj web research": ("web.setup_searxng_help", {}),
            "sprawdz searxng": ("web.check_searxng", {}),
            "czy internet dziala w a r i s": ("web.check_searxng", {}),
            "czy internet dziala w aris": ("web.check_searxng", {}),
            "czemu web research nie dziala": ("web.check_searxng", {}),
            "ustaw provider researchu": ("web.setup_searxng_help", {}),
            "wyjasnij brak zdolnosci": ("agent.explain_gap", {}),
            "co dalej": ("agent.suggest_next_step", {}),
            "pokaz status runtime": ("runtime.status", {}),
            "czy aris dziala w tle": ("runtime.status", {}),
            "czy aris startuje z windowsem": ("runtime.autostart_status", {}),
            "wlacz autostart": ("runtime.enable_autostart", {}),
            "wylacz autostart": ("runtime.disable_autostart", {}),
            "uruchom aris": ("runtime.start", {}),
            "zrestartuj aris": ("runtime.restart", {}),
            "zatrzymaj aris": ("runtime.stop", {}),
            "pokaz logi aris": ("runtime.logs", {}),
            "status exe": ("runtime.package_status", {}),
            "otworz tray": ("runtime.open_tray", {}),
            "uruchom backend": ("runtime.start", {}),
            "zatrzymaj backend": ("runtime.stop", {}),
            "zrestartuj backend": ("runtime.restart", {}),
            "otworz logi": ("runtime.open_logs", {}),
            "pokaz plan zadania": ("task.plan_only", {}),
            "planuj zadanie": ("task.submit", {}),
            "emergency stop": ("core.stop", {}),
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
        self._register("repair.safe_fix", "Bezpieczna naprawa", "Wykonuje wyłącznie lokalne, odwracalne sprawdzenia i odświeżenia.", "setup_assistant", ["napraw co możesz"], partial, RiskLevel.READ_ONLY, "self_repair.plan")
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
        self._register("web.research", "Web Research Agent", "Wyszukuje, bezpiecznie odczytuje publiczne strony i zwraca źródła bez ich wymyślania.", "web_research", ["zrób research o Pythonie"], self._web_status, RiskLevel.READ_ONLY, "web.research", requirements=["SearXNG"])
        self._register("web.search", "Wyszukiwanie internetowe", "Czyta wyniki wyłącznie przez skonfigurowany SearXNG.", "web_search", ["sprawdź w internecie Python"], self._web_status, RiskLevel.READ_ONLY, "web.search", requirements=["SearXNG"])
        self._register("web.read_page", "Bezpieczny odczyt strony", "Czyta wyłącznie publiczne strony http/https z ochroną SSRF.", "web_research", ["przeczytaj stronę: https://example.com"], ok, RiskLevel.READ_ONLY, "web.read_page")
        self._register("web.rank_sources", "Ranking źródeł", "Ocenia podane źródła bez pobierania i bez nadmiernych deklaracji zaufania.", "web_research", ["porównaj źródła"], ok, RiskLevel.READ_ONLY, "web.rank_sources")
        self._register("web.freshness_check", "Kontrola świeżości", "Wykrywa wymaganie aktualności i raportuje znane daty źródeł.", "web_research", ["czy to jest aktualne?"], ok, RiskLevel.READ_ONLY, "web.freshness_check")
        self._register("web.provider_status", "Status providera web", "Jawnie sprawdza konfigurację i dostępność providera researchu.", "web_search", ["status internetu"], self._web_status, RiskLevel.READ_ONLY, "web.provider_status", requirements=["SearXNG"])
        self._register("web.searxng_status", "Status SearXNG", "Wykonuje kontrolowany probe skonfigurowanego endpointu SearXNG.", "web_search", ["sprawdź czy SearXNG działa"], self._web_status, RiskLevel.READ_ONLY, "web.searxng_status", requirements=["SearXNG"])
        self._register("web.live_smoke_test", "Live test web research", "Weryfikuje realną odpowiedź SearXNG, źródła i cytowania.", "web_research", ["zrób live test researchu"], self._web_status, RiskLevel.READ_ONLY, "web.live_smoke_test", requirements=["SearXNG i dostęp do publicznych źródeł"])
        self._register("web.setup_instructions", "Konfiguracja SearXNG", "Pokazuje instrukcje konfiguracji bez instalowania i zmiany ustawień.", "web_search", ["jak uruchomić SearXNG"], ok, RiskLevel.READ_ONLY, "web.setup_instructions")
        self._register("web.setup_searxng_help", "Pomoc konfiguracji SearXNG", "Pokazuje bezpieczną lokalną ścieżkę konfiguracji bez trwałych zmian.", "web_search", ["jak skonfigurować SearXNG"], ok, RiskLevel.READ_ONLY, "web.setup_searxng_help")
        self._register("web.check_searxng", "Sprawdzenie SearXNG", "Wykonuje jawny probe skonfigurowanego endpointu SearXNG.", "web_search", ["sprawdź SearXNG"], self._web_status, RiskLevel.READ_ONLY, "web.check_searxng", requirements=["SearXNG"])
        self._register("web.live_research_verify", "Weryfikacja live researchu", "Weryfikuje realne publiczne źródła i cytowania bez ich wymyślania.", "web_research", ["zrób live test researchu"], self._web_status, RiskLevel.READ_ONLY, "web.live_research_verify", requirements=["SearXNG i dostęp do publicznych źródeł"])
        self._register("web.provider_config_status", "Status konfiguracji providera", "Pokazuje źródło konfiguracji bez wykonywania żądania sieciowego.", "web_search", ["pokaż konfigurację researchu"], self._web_status, RiskLevel.READ_ONLY, "web.provider_config_status", requirements=["SearXNG"])
        self._register("web.open_search_fallback", "Jawny fallback przeglądarkowy", "Otwiera widoczne wyszukiwanie bez udawania ukończonego researchu.", "web_search", ["otwórz wyszukiwanie"], ok, RiskLevel.LOW_RISK, "web.open_search_fallback")
        self._register("browser.open_search", "Otwarcie wyszukiwania", "Jawnie otwiera wyszukiwanie w przeglądarce.", "web_search", ["otwórz wyszukiwanie Python"], ok, RiskLevel.LOW_RISK, "browser.open_search")
        self._register("android.status", "Status Android", "Pokazuje realny stan mostów Android.", "android_bridge", ["sprawdź telefon"], self._android_status, RiskLevel.READ_ONLY, "android.status")
        self._register("android.send", "Wysyłanie do Androida", "Dostarcza lub uczciwie kolejkuje przez skonfigurowany most.", "android_bridge", ["wyślij to na telefon"], self._android_status, RiskLevel.LOW_RISK, "android.send_text", requirements=["ntfy, Syncthing, KDE Connect lub ADB"])
        self._register("android.send_file", "Wysyłanie pliku do Androida", "Wysyła plik wyłącznie przez broker i po wymaganym potwierdzeniu.", "android_bridge", ["wyślij plik na telefon"], self._android_status, RiskLevel.MEDIUM_RISK, "android.send_file", requirements=["Syncthing lub ADB"])
        self._register("plugin.status", "Status pluginów", "Pluginy są obecnie manifest-only.", "plugin_manager", ["pokaż pluginy"], partial, RiskLevel.READ_ONLY, "plugins.health")
        self._register("voice.status", "Status głosu", "Pokazuje konfigurację STT/TTS bez udawania działania.", "voice", ["sprawdź głos"], self._voice_status, RiskLevel.READ_ONLY, "voice.status", requirements=["STT/TTS"])
        self._register("llm.status", "Status LLM", "Pokazuje realny stan Ollama i modeli.", "model_registry", ["sprawdź modele"], self._llm_status, RiskLevel.READ_ONLY)
        self._register("llm.chat", "Rozmowa LLM", "Rozmowa przez skonfigurowany lokalny model.", "legacy_chat_adapter", ["wyjaśnij mi ..."], self._llm_status, RiskLevel.READ_ONLY, requirements=["Ollama i model chat"])
        self._register("model.status", "Status runtime modeli", "Pokazuje cache'owany stan serwera Ollama i warmup bez blokowania GUI.", "model_runtime", ["status modelu"], self._model_runtime_status, RiskLevel.READ_ONLY, "model.status")
        self._register("model.start_ollama", "Start lokalnego Ollama", "Planuje lokalny start ollama serve w tle, bez pobierania modeli.", "model_runtime", ["uruchom Ollama"], self._model_start_status, RiskLevel.LOW_RISK, "model.start_ollama")
        self._register("model.warmup", "Warmup modeli", "Planuje warmup zainstalowanych modeli FAST_COMMAND i MAIN_CHAT w tle.", "model_runtime", ["rozgrzej model"], self._model_runtime_status, RiskLevel.LOW_RISK, "model.warmup")
        self._register("gui.status", "Status responsywności GUI", "Pokazuje cache'owany stan responsywności i aktywnego żądania.", "gui_runtime", ["status GUI"], ok, RiskLevel.READ_ONLY, "gui.status")
        self._register("gui.active_request", "Aktywne żądanie GUI", "Pokazuje aktywne żądanie czatu bez oczekiwania na jego wynik.", "gui_runtime", ["co teraz robisz?"], ok, RiskLevel.READ_ONLY, "gui.active_request")
        self._register("gui.cancel_request", "Anulowanie oczekiwania GUI", "Anuluje oczekiwanie i ignoruje późny wynik; transport Ollama może zakończyć się w tle.", "gui_runtime", ["anuluj aktywne zadanie"], partial, RiskLevel.READ_ONLY, "gui.cancel_request")
        self._register("agent.understand_intent", "Rozumienie celu", "Buduje deterministyczny IntentFrame bez wykonywania akcji.", "agent_brain", ["zrozum mój cel"], ok, RiskLevel.READ_ONLY)
        self._register("agent.plan_goal", "Plan celu", "Tworzy widoczny AgentPlan oparty na realnych zdolnościach.", "agent_brain", ["zaplanuj ten cel"], partial, RiskLevel.READ_ONLY)
        self._register("agent.match_capabilities", "Dopasowanie zdolności", "Dopasowuje wyłącznie realne wpisy Capability Registry.", "agent_brain", ["co możesz zrobić z tym zadaniem?"], ok, RiskLevel.READ_ONLY)
        self._register("agent.explain_gap", "Wyjaśnienie braku zdolności", "Wyjaśnia brakujące zdolności i konfigurację bez fake success.", "agent_brain", ["wyjaśnij brak zdolności"], ok, RiskLevel.READ_ONLY)
        self._register("agent.suggest_next_step", "Następny krok", "Sugeruje najlepszy widoczny następny krok.", "agent_brain", ["co dalej?"], ok, RiskLevel.READ_ONLY)
        self._register("agent.context_status", "Kontekst adaptacyjny", "Pokazuje podstawowy, jawnie wywnioskowany kontekst.", "agent_brain", ["status kontekstu"], partial, RiskLevel.READ_ONLY)
        self._register("brain.plan", "Widoczny plan zadania", "Tworzy plan bez wykonywania jego kroków.", "brain_planner", ["wykonaj złożone zadanie"], partial, RiskLevel.READ_ONLY)
        self._register("daily.onboarding", "Pomoc na start", "Pokazuje jak zacząć i skonfigurować A.R.I.S.", "daily_onboarding", ["jak zacząć?"], partial, RiskLevel.READ_ONLY)
        self._register("daily.jobs", "Lista zadań", "Pokazuje uczciwy stan kolejki i brak pełnego Job System.", "daily_jobs", ["pokaż zadania"], partial, RiskLevel.READ_ONLY)
        self._register("daily.current_activity", "Bieżąca aktywność", "Pokazuje czy jakaś akcja oczekuje na potwierdzenie.", "daily_jobs", ["co teraz robisz?"], partial, RiskLevel.READ_ONLY)
        self._register("runtime.status", "Status runtime", "Pokazuje status działania GUI, backendu i autostartu.", "windows_runtime", ["status runtime", "pokaż status runtime"], ok, RiskLevel.READ_ONLY, "runtime.status")
        self._register("runtime.start", "Uruchomienie backendu", "Uruchamia serwer backendu A.R.I.S. w tle.", "windows_runtime", ["uruchom Aris", "start backend"], ok, RiskLevel.MEDIUM_RISK, "runtime.start")
        self._register("runtime.stop", "Zatrzymanie backendu", "Zatrzymuje serwer backendu A.R.I.S.", "windows_runtime", ["zatrzymaj Aris", "stop backend"], ok, RiskLevel.MEDIUM_RISK, "runtime.stop")
        self._register("runtime.restart", "Restart backendu", "Restartuje serwer backendu A.R.I.S.", "windows_runtime", ["zrestartuj Aris", "restart backend"], ok, RiskLevel.MEDIUM_RISK, "runtime.restart")
        self._register("runtime.logs", "Logi runtime", "Pokazuje ścieżkę do logów runtime A.R.I.S.", "windows_runtime", ["pokaż logi Aris"], ok, RiskLevel.READ_ONLY, "runtime.logs")
        self._register("runtime.autostart_status", "Status autostartu", "Sprawdza, czy skrót autostartu ARIS istnieje w systemie.", "windows_runtime", ["czy Aris startuje z Windowsem?"], ok, RiskLevel.READ_ONLY, "runtime.autostart_status")
        self._register("runtime.enable_autostart", "Włączenie autostartu", "Tworzy skrót w folderze Autostart Windows.", "windows_runtime", ["włącz autostart"], ok, RiskLevel.MEDIUM_RISK, "runtime.enable_autostart")
        self._register("runtime.disable_autostart", "Wyłączenie autostartu", "Usuwa skrót z folderu Autostart Windows.", "windows_runtime", ["wyłącz autostart"], ok, RiskLevel.MEDIUM_RISK, "runtime.disable_autostart")
        self._register("runtime.package_status", "Status pakietu", "Pokazuje status paczkowania aplikacji.", "windows_runtime", ["status exe"], partial, RiskLevel.READ_ONLY, "runtime.package_status")
        self._register("runtime.tray_status", "Status zasobnika", "Pokazuje wykrywalny status GUI; obecność ikony tray nie jest niezależnie weryfikowalna.", "windows_runtime", ["status tray"], partial, RiskLevel.READ_ONLY, "runtime.tray_status")
        self._register("runtime.open_logs", "Otwarcie logów", "Otwiera folder logów runtime w Eksploratorze Windows.", "windows_runtime", ["otwórz logi"], ok, RiskLevel.READ_ONLY, "runtime.open_logs")
        self._register("runtime.open_gui", "Status otwarcia GUI", "Raportuje stan GUI; przywracanie okna innego procesu pozostaje częściowe.", "windows_runtime", ["otwórz okno"], partial, RiskLevel.READ_ONLY, "runtime.open_gui")
        self._register("runtime.open_tray", "Otwarcie zasobnika", "Raportuje stan tray; Windows nie udostępnia bezpiecznego polecenia otwarcia zasobnika.", "windows_runtime", ["otwórz tray"], partial, RiskLevel.READ_ONLY, "runtime.open_tray")
        self._register("runtime.diagnostics", "Diagnostyka runtime", "Wykonuje diagnostykę stanu procesów runtime.", "windows_runtime", ["diagnostyka runtime"], ok, RiskLevel.READ_ONLY, "runtime.diagnostics")
        self._register("task.submit", "Wyślij zadanie do UTE", "Planuje i wysyła dowolny cel użytkownika do Universal Task Engine.", "task_engine", ["wykonaj zadanie: ..."], ok, RiskLevel.READ_ONLY)
        self._register("task.plan_only", "Podgląd planu UTE", "Planuje cel i sprawdza dostępne zdolności bez wykonywania.", "task_engine", ["zaplanuj zadanie: ..."], ok, RiskLevel.READ_ONLY)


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
        if state == "NOT_CONFIGURED":
            return CoreStatus.NOT_CONFIGURED
        return CoreStatus.PARTIAL

    def _model_runtime_status(self) -> CoreStatus:
        return self._llm_status()

    def _model_start_status(self) -> CoreStatus:
        status = self.runtime.model_runtime.status()
        if status["ollama_server"]["status"] == FeatureStatus.WORKING.value:
            return CoreStatus.OK
        if not status["ollama_server"]["executable_detected"]:
            return CoreStatus.NOT_CONFIGURED
        if status["state"] == "ERROR":
            return CoreStatus.FAILED
        return CoreStatus.PARTIAL


def _normalize(value: str) -> str:
    text = unicodedata.normalize("NFKD", value.casefold())
    text = "".join(char for char in text if not unicodedata.combining(char)).replace("ł", "l")
    for char in ".,!?:;":
        text = text.replace(char, " ")
    return " ".join(text.split())


def _strip_identity_prefix(value: str) -> str:
    normalized = _normalize(value)
    for prefix in ["aris", "a.r.i.s.", "jarvis"]:
        normalized_prefix = _normalize(prefix)
        if normalized == normalized_prefix or normalized.startswith(normalized_prefix + " "):
            return value.split(None, 1)[1].lstrip(" ,:") if len(value.split(None, 1)) > 1 else ""
    return value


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
    "web.research": "web.research",
    "web.read_page": "web.read_page",
    "web.rank_sources": "web.rank_sources",
    "web.freshness_check": "web.freshness_check",
    "web.provider_status": "web.provider_status",
    "web.searxng_status": "web.searxng_status",
    "web.live_smoke_test": "web.live_smoke_test",
    "web.setup_instructions": "web.setup_instructions",
    "web.setup_searxng_help": "web.setup_searxng_help",
    "web.check_searxng": "web.check_searxng",
    "web.live_research_verify": "web.live_research_verify",
    "web.provider_config_status": "web.provider_config_status",
    "web.open_search_fallback": "web.open_search_fallback",
    "browser.open_search": "browser.open_search",
    "android.status": "android.status",
    "android.send_text": "android.send",
    "plugins.health": "plugin.status",
    "voice.status": "voice.status",
    "model.status": "model.status",
    "model.start_ollama": "model.start_ollama",
    "model.warmup": "model.warmup",
    "gui.status": "gui.status",
    "gui.active_request": "gui.active_request",
    "gui.cancel_request": "gui.cancel_request",
    "runtime.status": "runtime.status",
    "runtime.start": "runtime.start",
    "runtime.stop": "runtime.stop",
    "runtime.restart": "runtime.restart",
    "runtime.logs": "runtime.logs",
    "runtime.autostart_status": "runtime.autostart_status",
    "runtime.enable_autostart": "runtime.enable_autostart",
    "runtime.disable_autostart": "runtime.disable_autostart",
    "runtime.package_status": "runtime.package_status",
    "runtime.tray_status": "runtime.tray_status",
    "runtime.open_logs": "runtime.open_logs",
    "runtime.open_gui": "runtime.open_gui",
    "runtime.open_tray": "runtime.open_tray",
    "runtime.diagnostics": "runtime.diagnostics",
}
