from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any
import time
import unicodedata

from jarvis.ai.command_classifier import CommandClassifier
from jarvis.ai.embedding_client import EmbeddingClient
from jarvis.ai.model_registry import ModelRegistry
from jarvis.ai.model_router import ModelRouter
from jarvis.ai.model_runtime import ModelRuntimeService
from jarvis.ai.natural_command_understanding import NaturalCommandUnderstanding
from jarvis.ai.ollama_client import OllamaClient
from jarvis.ai.vision_smoke import VisionSmokeClient
from jarvis.ai.workflow_status import AIWorkflowStatus
from jarvis.android.adb_bridge import AdbBridge
from jarvis.android.android_bridge import AndroidBridge
from jarvis.android.android_status import ANDROID_CONNECTOR_IDS, AndroidStatusReport
from jarvis.android.kde_connect_bridge import KdeConnectBridge
from jarvis.android.localsend_client import LocalSendClient
from jarvis.android.ntfy_client import NtfyClient
from jarvis.android.scrcpy_launcher import ScrcpyLauncher
from jarvis.android.syncthing_bridge import SyncthingBridge
from jarvis.backend.action_broker import ActionBroker
from jarvis.backend.action_firewall import ActionFirewall
from jarvis.backend.action_queue import ActionQueue
from jarvis.backend.aliases import AliasStore
from jarvis.backend.app_connector_builder import AppConnectorBuilder
from jarvis.backend.app_discovery import AppDiscovery, AppRegistry
from jarvis.backend.app_learning import AppLearning
from jarvis.backend.autopilot import AutopilotService
from jarvis.backend.config import JarvisConfig, load_config
from jarvis.backend.connector_registry import ConnectorRegistry
from jarvis.backend.context_stack import ContextStack
from jarvis.backend.file_manager import SafeFileManager
from jarvis.backend.goals import GoalStore
from jarvis.backend.health_monitor import HealthMonitor
from jarvis.backend.intelligence import NextBestStepEngine, QualityCritic, TaskPlanner
from jarvis.backend.logger import JsonlLogger
from jarvis.backend.macros import MacroStore
from jarvis.backend.memory import MemoryStore
from jarvis.backend.mode_planner import ModePlanner
from jarvis.backend.permissions import PermissionMode
from jarvis.backend.plugin_manager import PluginManager
from jarvis.backend.routines import RoutineStore
from jarvis.backend.runtime_activity import RuntimeActivity
from jarvis.backend.setup_assistant import SetupAssistant
from jarvis.backend.simulation_engine import SimulationEngine
from jarvis.backend.tool_registry import ToolContext, ToolRegistry
from jarvis.backend.today_center import TodayCenter
from jarvis.backend.trust_rules import TrustRulesStore
from jarvis.backend.undo_manager import UndoManager
from jarvis.connectors.android_connector import (
    AndroidConnector,
    AndroidAdbConnector,
    AndroidKdeConnectConnector,
    AndroidLocalSendConnector,
    AndroidNtfyConnector,
    AndroidScrcpyConnector,
    AndroidSyncthingConnector,
)
from jarvis.connectors.app_connector_base import ApplicationConnector
from jarvis.connectors.browser_connector import BrowserConnector
from jarvis.connectors.discord_connector import DiscordConnector
from jarvis.connectors.file_explorer_connector import FileExplorerConnector
from jarvis.connectors.game_launcher_connector import GameLauncherConnector
from jarvis.connectors.home_assistant_connector import HomeAssistantConnector
from jarvis.connectors.media_connector import MediaConnector
from jarvis.connectors.obs_connector import ObsConnector
from jarvis.connectors.spotify_connector import SpotifyConnector
from jarvis.connectors.vscode_connector import VsCodeConnector
from jarvis.connectors.windows_connector import WindowsConnector
from jarvis.connectors.windows_settings_connector import WindowsSettingsConnector
from jarvis.internet.web_search import WebSearchProvider
from jarvis.internet.research_agent import WebResearchAgent
from jarvis.core.job_store import JobStore
from jarvis.smart_home.entity_registry import EntityRegistry
from jarvis.smart_home.home_assistant_client import HomeAssistantClient
from jarvis.smart_home.private_vault import PrivateVault
from jarvis.smart_home.room_resolver import RoomResolver
from jarvis.smart_home.scene_manager import SceneManager
from jarvis.smart_home.smart_home_config import SmartHomeConfigStore
from jarvis.smart_home.smart_home_connector import SmartHomeConnector
from jarvis.smart_home.smart_home_intents import SmartHomeIntentResolver
from jarvis.smart_home.smart_home_memory import SmartHomeMemory
from jarvis.smart_home.smart_home_safety import SmartHomeSafety
from jarvis.tools.register import (
    register_advanced_pack_tools,
    register_file_tools,
    register_phase1_tools,
    register_phase2_tools,
    register_phase3_tools,
    register_phase4_tools,
    register_phase5_tools,
    register_phase6_tools,
    register_phase7_tools,
    register_responsiveness_tools,
    register_smart_home_tools,
    register_windows_runtime_tools,
)
from jarvis.voice.voice_command_router import VoiceCommandRouter
from jarvis.voice.voice_input import VoiceInputInterface
from jarvis.voice.voice_output import VoiceOutputInterface


@dataclass
class JarvisRuntime:
    config: JarvisConfig
    logger: JsonlLogger
    memory: MemoryStore
    aliases: AliasStore
    macros: MacroStore
    connector_builder: AppConnectorBuilder
    app_discovery: AppDiscovery
    app_learning: AppLearning
    file_manager: SafeFileManager
    android_bridge: AndroidBridge
    mode_planner: ModePlanner
    routines: RoutineStore
    today_center: TodayCenter
    trust_rules: TrustRulesStore
    action_firewall: ActionFirewall
    autopilot: AutopilotService
    goals: GoalStore
    task_planner: TaskPlanner
    quality_critic: QualityCritic
    next_best_step: NextBestStepEngine
    setup_assistant: SetupAssistant
    smart_home: SmartHomeConnector
    context_stack: ContextStack
    connectors: ConnectorRegistry
    tools: ToolRegistry
    broker: ActionBroker
    simulation_engine: SimulationEngine
    action_queue: ActionQueue
    undo_manager: UndoManager
    ncu: NaturalCommandUnderstanding
    plugins: PluginManager
    ollama: OllamaClient
    model_registry: ModelRegistry
    model_router: ModelRouter
    command_classifier: CommandClassifier
    embedding_client: EmbeddingClient
    vision_smoke: VisionSmokeClient
    ai_workflows: AIWorkflowStatus
    model_runtime: ModelRuntimeService
    runtime_activity: RuntimeActivity
    web_search: WebSearchProvider
    web_research: WebResearchAgent
    voice_input: VoiceInputInterface
    voice_output: VoiceOutputInterface
    voice_router: VoiceCommandRouter
    health_monitor: HealthMonitor
    jobs: JobStore
    _fast_status_cache: dict[str, Any] | None = field(default=None, repr=False)
    _fast_status_cached_at: float = field(default=0.0, repr=False)
    _aris_core: Any | None = field(default=None, repr=False)

    def set_mode(self, mode: str) -> dict[str, Any]:
        self.broker.set_mode(PermissionMode.from_value(mode))
        return {"mode": self.broker.state.mode.value}

    def aris_core(self) -> Any:
        if self._aris_core is None:
            from jarvis.core.aris_core import ArisCore

            self._aris_core = ArisCore(self)
        return self._aris_core

    def handle_user_input(
        self,
        text: str,
        source: str = "text",
        context: dict[str, Any] | None = None,
        include_debug: bool = False,
    ) -> dict[str, Any]:
        title = " ".join(text.strip().split())[:100] or "A.R.I.S. Core request"
        job = self.jobs.create(title=title, command=text, source=source)
        self.jobs.start(job.id)
        try:
            result = self.aris_core().handle_user_input(text, source=source, context=context, include_debug=include_debug)
        except Exception as exc:
            self.jobs.fail(job.id, str(exc))
            raise
        self.jobs.complete_from_core(job.id, result)
        result["job_id"] = job.id
        return result

    def handle_chat(self, message: str) -> dict[str, Any]:
        started = time.perf_counter()
        text = message.strip()
        if not text:
            return {"status": "ERROR", "message": "Message cannot be empty.", "data": {}}
        fast = self.handle_fast_path(text, source="chat")
        if fast is not None:
            return fast
        if text == "/status":
            return self.broker.execute("system.status", original_command=text).to_dict()
        if text == "/notes":
            return self.broker.execute("notes.list", original_command=text).to_dict()
        parsed = self.ncu.parse(text)
        if parsed.actions or parsed.clarification_needed or parsed.goal == "emergency_stop":
            result = self.handle_natural_command(text)
            result["routed_by"] = "deterministic_ncu"
            result["llm_called"] = False
            result.setdefault("performance", {})["total_ms"] = round((time.perf_counter() - started) * 1000, 3)
            return result
        if self._looks_action_like(text):
            result = {
                "status": "NO_ACTION",
                "message": (
                    "Rozpoznaję to jako polecenie, ale nie znalazłem bezpiecznego, "
                    "skonfigurowanego narzędzia. Niczego nie wykonałem."
                ),
                "data": {"executed": False, "fake_success_guard": True},
                "parsed": parsed.to_dict(),
                "routed_by": "action_guard",
                "llm_called": False,
            }
            self.logger.action({"event": "action_guard", "command": text, "result": result})
            result["performance"] = {"total_ms": round((time.perf_counter() - started) * 1000, 3), "llm_ms": 0.0}
            return result
        route = self.model_router.route("chat")
        if route.selected_model is None:
            return {
                "status": route.status.value,
                "message": route.message,
                "data": {"route": route.to_dict(), "ollama": self.model_registry.get_status()},
            }
        llm_started = time.perf_counter()
        response = self.ollama.generate(
            text,
            model=route.selected_model,
            system=(
                "You are Jarvis, a local-first AI system assistant for Windows. "
                "Be short, practical, calm, and honest. Do not invent tool results."
            ),
            stream=False,
        )
        payload = response.to_dict()
        payload["performance"] = {
            "fast_path_hit": False,
            "llm_ms": round((time.perf_counter() - llm_started) * 1000, 3),
            "total_ms": round((time.perf_counter() - started) * 1000, 3),
        }
        self.logger.action({"event": "chat", "message": text, "result": payload})
        if response.message:
            self.context_stack.set("last_assistant_answer", response.message, source="chat")
        return payload

    def ai_chat(self, message: str) -> dict[str, Any]:
        text = message.strip()
        if not text:
            return {"status": "ERROR", "response": "Message cannot be empty.", "model": None}
        route = self.model_router.route("chat")
        if route.selected_model is None:
            return {"status": route.status.value, "response": route.message, "model": None}
        response = self.ollama.generate(
            text,
            model=route.selected_model,
            system=(
                "You are Jarvis, a local-first AI system assistant for Windows. "
                "Be short, practical, calm, and honest. Do not invent tool results."
            ),
            stream=False,
        )
        self.logger.action({"event": "ai_chat", "message": text, "result": response.to_dict()})
        if response.status.value == "WORKING":
            self.context_stack.set("last_assistant_answer", response.message, source="ai_chat")
            return {
                "status": "OK",
                "response": response.message,
                "model": str(response.data.get("model", route.selected_model)),
            }
        return {
            "status": response.status.value,
            "response": response.message,
            "model": str(response.data.get("model", route.selected_model)),
        }

    def classify_fast_command(self, message: str) -> dict[str, Any]:
        return self.command_classifier.classify(message).to_dict()

    def search_memory_embeddings(self, query: str, limit: int = 5) -> dict[str, Any]:
        return self.embedding_client.search_memory(query, limit=limit).to_dict()

    def store_memory_embedding(self, memory_id: int, text: str | None = None) -> dict[str, Any]:
        memory = self.memory.read_memory(memory_id)
        if memory is None:
            return {"status": "ERROR", "message": f"Memory not found: {memory_id}", "data": {}}
        return self.embedding_client.store_memory_embedding(memory_id, text or memory.content).to_dict()

    def vision_smoke_image(self, image_path: str, prompt: str | None = None) -> dict[str, Any]:
        return self.vision_smoke.describe_image(image_path, prompt=prompt).to_dict()

    def ai_workflow_status(self) -> dict[str, Any]:
        return self.ai_workflows.to_dict()

    def parse_command(self, message: str) -> dict[str, Any]:
        parsed = self.ncu.parse(message)
        self.context_stack.set("last_user_command", message, source="ncu")
        self.context_stack.set("last_ncu", parsed.to_dict(), source="ncu")
        self._store_pending_context_choice(message, parsed.to_dict(), simulate=False, preview=False)
        return parsed.to_dict()

    def handle_natural_command(self, message: str, simulate: bool = False) -> dict[str, Any]:
        started = time.perf_counter()
        if not simulate:
            fast = self.handle_fast_path(message, source="natural_command")
            if fast is not None:
                return fast
        preview_command = self._extract_plan_preview_command(message)
        if preview_command is not None:
            return self.preview_natural_command(preview_command)

        ncu_started = time.perf_counter()
        parsed = self.ncu.parse(message)
        ncu_ms = round((time.perf_counter() - ncu_started) * 1000, 3)
        self.context_stack.set("last_user_command", message, source="command")
        self.context_stack.set("last_ncu", parsed.to_dict(), source="command")
        self._store_pending_context_choice(message, parsed.to_dict(), simulate=simulate, preview=False)
        if parsed.goal == "emergency_stop":
            result = self.broker.trigger_emergency_stop(source="ncu").to_dict()
            self.context_stack.set("last_action_results", [result], source="command")
            return {
                "status": result["status"],
                "message": result["message"],
                "parsed": parsed.to_dict(),
                "items": [{"result": result}],
                "pending_confirmation": None,
            }
        if parsed.goal == "chat":
            return {
                "status": "NO_ACTION",
                "message": parsed.spoken_response,
                "parsed": parsed.to_dict(),
                "items": [],
                "pending_confirmation": None,
            }
        tool_started = time.perf_counter()
        result = self.action_queue.run_parsed_command(parsed, simulate=simulate)
        result["performance"] = {
            "fast_path_hit": False,
            "ncu_ms": ncu_ms,
            "llm_ms": 0.0,
            "tool_ms": round((time.perf_counter() - tool_started) * 1000, 3),
            "total_ms": round((time.perf_counter() - started) * 1000, 3),
        }
        self.logger.action({"event": "command_timing", "command": message, **result["performance"]})
        self._update_context_from_queue_result(result)
        return result

    def handle_fast_path(self, message: str, source: str = "runtime") -> dict[str, Any] | None:
        started = time.perf_counter()
        normalized = self._normalize_command_text(message).strip(" .,!?:;")
        normalized = self._strip_fast_wake_prefix(normalized)
        response: dict[str, Any] | None = None
        if normalized in {"witam", "siema", "hej", "czesc", "hello", "hi"}:
            response = {"status": "SUCCESS", "message": "Witam. A.R.I.S. jest gotowy.", "data": {"kind": "greeting", "legacy_alias": "Jarvis"}}
        elif normalized in {"dzieki", "dziekuje", "thanks", "thank you"}:
            response = {"status": "SUCCESS", "message": "Nie ma sprawy.", "data": {"kind": "thanks"}}
        elif normalized in {"ok", "okej", "okay"}:
            response = {"status": "SUCCESS", "message": "Jasne.", "data": {"kind": "acknowledgement"}}
        elif normalized in {"stop", "zatrzymaj"}:
            response = self.broker.trigger_emergency_stop(source=f"fast_path:{source}").to_dict()
            response.setdefault("data", {})["kind"] = "emergency_stop"
        elif normalized in {"anuluj", "cancel"}:
            response = self.action_queue.cancel_pending()
            response.setdefault("data", {})["kind"] = "cancel"
        elif normalized in {"status", "status systemu", "status pc"}:
            now = time.monotonic()
            cached = self._fast_status_cache is not None and now - self._fast_status_cached_at < 2.0
            if not cached:
                self._fast_status_cache = self.broker.execute(
                    "system.status",
                    original_command=f"fast path {message}",
                ).to_dict()
                self._fast_status_cached_at = time.monotonic()
            response = dict(self._fast_status_cache or {})
            response.setdefault("data", {})["cached"] = cached
            response["data"]["kind"] = "status"
        if response is None:
            return None
        latency_ms = round((time.perf_counter() - started) * 1000, 3)
        response["fast_path"] = True
        response["llm_called"] = False
        response["latency_ms"] = latency_ms
        self.logger.action(
            {
                "event": "fast_path",
                "source": source,
                "command": normalized,
                "latency_ms": latency_ms,
                "llm_called": False,
                "status": response.get("status"),
            }
        )
        return response

    def preview_natural_command(self, message: str) -> dict[str, Any]:
        parsed = self.ncu.parse(message)
        payload = parsed.to_dict()
        self.context_stack.set("last_ncu", payload, source="preview")
        self._store_pending_context_choice(message, payload, simulate=True, preview=True)
        if parsed.clarification_needed:
            return {
                "status": "CLARIFICATION_NEEDED",
                "message": parsed.clarification_question,
                "parsed": payload,
                "items": [],
                "pending_confirmation": None,
                "dry_run": True,
            }
        return {
            "status": "DRY_RUN",
            "message": "Plan preview only; no tools were executed.",
            "parsed": payload,
            "items": [
                {
                    "status": "PLANNED",
                    "action": action.to_dict(),
                    "risk": action.risk,
                    "requires_confirmation": action.requires_confirmation,
                    "required_confirmation": action.required_confirmation,
                }
                for action in parsed.actions
            ],
            "pending_confirmation": None,
            "dry_run": True,
        }

    def choose_context_candidate(self, choice_id: str) -> dict[str, Any]:
        pending = self.context_stack.get("pending_context_choice")
        if not isinstance(pending, dict):
            return {"status": "NO_PENDING_CONTEXT_CHOICE", "message": "No context choice is waiting."}
        value = self.context_stack.resolve_choice(choice_id)
        if value is None:
            return {
                "status": "INVALID_CONTEXT_CHOICE",
                "message": f"Unknown context choice: {choice_id}",
                "choices": pending.get("choices", []),
            }
        message = str(pending.get("message", ""))
        simulate = bool(pending.get("simulate", False))
        preview = bool(pending.get("preview", False))
        self.context_stack.set("forced_reference_value", value, source="context_choice")
        try:
            result = self.preview_natural_command(message) if preview else self.handle_natural_command(message, simulate=simulate)
        finally:
            self.context_stack.clear("forced_reference_value")
            self.context_stack.clear("pending_context_choice")
        result["selected_context"] = {"id": choice_id, "preview": value[:160]}
        return result

    def confirm_pending_action(
        self,
        confirmed: bool | None = None,
        confirmation_kind: str | None = None,
        pending_id: str | None = None,
    ) -> dict[str, Any]:
        requested_pending_id = pending_id
        if confirmed is not True:
            result = self.action_queue.cancel_pending(pending_id=pending_id)
            if confirmed is None and result["status"] == "CANCELLED":
                result["message"] = "Pending action cancelled because explicit confirmation was missing."
        else:
            result = self.action_queue.confirm_pending(confirmation_kind=confirmation_kind, pending_id=pending_id)
        job = self.jobs.complete_confirmation(requested_pending_id, result)
        if job is not None:
            result["job_id"] = job.id
        self._update_context_from_queue_result(result)
        return result

    def undo_last(self) -> dict[str, Any]:
        result = self.broker.execute("undo.last", args={}, original_command="undo")
        payload = result.to_dict()
        self.context_stack.set("last_action_results", [payload], source="undo")
        return payload

    def android_status(self) -> dict[str, Any]:
        checks = []
        for connector in self.connectors.list_connectors():
            if connector.connector_id in ANDROID_CONNECTOR_IDS:
                checks.append(connector.health_check())
        report = AndroidStatusReport(checks=checks)
        return report.to_dict()

    def app_connector_status(self) -> dict[str, Any]:
        result = self.broker.execute("app_connector.list", original_command="runtime app connector status")
        return result.to_dict()

    def _store_pending_context_choice(
        self,
        message: str,
        parsed: dict[str, Any],
        simulate: bool,
        preview: bool,
    ) -> None:
        if parsed.get("clarification_needed") and parsed.get("clarification_type") == "context_choice":
            self.context_stack.set(
                "pending_context_choice",
                {
                    "message": message,
                    "simulate": simulate,
                    "preview": preview,
                    "question": parsed.get("clarification_question"),
                    "choices": parsed.get("clarification_choices", []),
                },
                source="runtime",
            )

    def _extract_plan_preview_command(self, message: str) -> str | None:
        stripped = message.strip()
        normalized = self._normalize_command_text(stripped)
        prefixes = [
            "pokaz plan",
            "dry run",
            "symuluj",
            "najpierw pokaz co zrobisz",
        ]
        for prefix in prefixes:
            if normalized == prefix:
                return ""
            if normalized.startswith(prefix + ":"):
                return stripped.split(":", 1)[1].strip()
            if normalized.startswith(prefix + " "):
                return stripped[len(prefix) :].lstrip(" :")
        return None

    def _normalize_command_text(self, value: str) -> str:
        text = unicodedata.normalize("NFKD", value.lower())
        text = "".join(char for char in text if not unicodedata.combining(char))
        text = text.replace("ł", "l")
        return " ".join(text.replace("ł", "l").split())

    def _strip_fast_wake_prefix(self, value: str) -> str:
        result = value
        for prefix in ["hej jarvis ", "ej jarvis ", "dobra jarvis ", "jarvis "]:
            if result.startswith(prefix):
                return result[len(prefix) :].strip()
        return result

    def _looks_action_like(self, value: str) -> bool:
        normalized = self._normalize_command_text(value)
        first = normalized.split(" ", 1)[0] if normalized else ""
        return first in {
            "anuluj",
            "dodaj",
            "napraw",
            "odpal",
            "otworz",
            "pokaz",
            "przelacz",
            "skonfiguruj",
            "sprawdz",
            "uruchom",
            "ustaw",
            "wykonaj",
            "wlacz",
            "wylacz",
            "wyslij",
            "zapisz",
            "zgas",
            "zamknij",
        }

    def _update_context_from_queue_result(self, result: dict[str, Any]) -> None:
        items = result.get("items", [])
        if isinstance(items, list):
            self.context_stack.set("last_action_results", items, source="queue")
            for item in items:
                if not isinstance(item, dict):
                    continue
                action_result = item.get("result")
                if not isinstance(action_result, dict):
                    continue
                if action_result.get("tool_name") == "notes.create" and action_result.get("status") == "SUCCESS":
                    note = action_result.get("data", {}).get("note", {})
                    if isinstance(note, dict):
                        self.context_stack.set("last_note", note.get("content", ""), source="notes")


def create_runtime(root_dir: Path | None = None) -> JarvisRuntime:
    config = load_config(root_dir)
    logger = JsonlLogger(config.logs_dir)
    jobs = JobStore()
    memory = MemoryStore(config.db_path, logger=logger)
    trust_rules = TrustRulesStore(config.data_dir / "trust_rules.json", logger=logger)
    action_firewall = ActionFirewall(trust_rules)
    autopilot = AutopilotService(trust_rules, action_firewall)
    goals = GoalStore(config.data_dir / "goals.json", logger=logger)
    task_planner = TaskPlanner()
    quality_critic = QualityCritic(config.logs_dir)
    next_best_step = NextBestStepEngine(goals)
    smart_home_config = SmartHomeConfigStore(config.data_dir / "smart_home_config.json")
    smart_home_vault = PrivateVault(config.data_dir / "vault" / "home_assistant_token.dpapi")
    smart_home_entities = EntityRegistry(config.data_dir / "smart_home_entities.json")
    smart_home_rooms = RoomResolver(default_room=str(smart_home_config.snapshot().get("default_room", "")))
    smart_home_scenes = SceneManager(config.data_dir / "smart_home_scenes.json")
    smart_home_client = HomeAssistantClient(smart_home_config, smart_home_vault.get)
    smart_home = SmartHomeConnector(
        smart_home_config,
        smart_home_vault,
        smart_home_client,
        smart_home_entities,
        smart_home_rooms,
        smart_home_scenes,
        SmartHomeSafety(),
        SmartHomeMemory(config.logs_dir / "smart_home_actions.jsonl"),
        trust_rules=trust_rules,
    )
    aliases = AliasStore(config.data_dir / "aliases.json", logger=logger)
    macros = MacroStore(config.data_dir / "macros.json", logger=logger)
    connector_builder = AppConnectorBuilder(config.data_dir / "custom_connectors.json", logger=logger)
    app_registry = AppRegistry(config.data_dir / "app_registry.json", config.data_dir / "app_aliases.json", logger=logger)
    app_discovery = AppDiscovery(app_registry, logger=logger)
    app_learning = AppLearning(app_registry)
    file_manager = SafeFileManager(config=config, logger=logger)
    android_bridge = AndroidBridge(config=config, logger=logger)
    mode_planner = ModePlanner()
    routines = RoutineStore(config.data_dir / "routines.json", logger=logger)
    context_stack = ContextStack(logger=logger)
    undo_manager = UndoManager(memory=memory, logger=logger)

    connectors = ConnectorRegistry()
    connectors.register(WindowsConnector(config))
    connectors.register(BrowserConnector())
    connectors.register(AndroidConnector())
    connectors.register(FileExplorerConnector(config))
    connectors.register(MediaConnector(config))
    connectors.register(SpotifyConnector(config))
    connectors.register(DiscordConnector(config))
    connectors.register(ObsConnector(config))
    connectors.register(VsCodeConnector(config))
    connectors.register(GameLauncherConnector(config))
    connectors.register(WindowsSettingsConnector(config))
    connectors.register(HomeAssistantConnector(smart_home))
    for manifest in connector_builder.list_manifests():
        connectors.register(ApplicationConnector(manifest.to_definition(), config))
    ntfy_client = NtfyClient(config)
    connectors.register(AndroidNtfyConnector(ntfy_client))
    localsend_client = LocalSendClient(config)
    connectors.register(AndroidLocalSendConnector(localsend_client))
    syncthing_bridge = SyncthingBridge(config)
    connectors.register(AndroidSyncthingConnector(syncthing_bridge))
    kde_connect_bridge = KdeConnectBridge(config)
    connectors.register(AndroidKdeConnectConnector(kde_connect_bridge))
    adb_bridge = AdbBridge(config)
    connectors.register(AndroidAdbConnector(adb_bridge))
    scrcpy_launcher = ScrcpyLauncher(config, adb_bridge=adb_bridge)
    connectors.register(AndroidScrcpyConnector(scrcpy_launcher))
    windows_connector = connectors.get("windows")
    if isinstance(windows_connector, WindowsConnector):
        windows_connector.bind_app_discovery(app_discovery)
    today_center = TodayCenter(config=config, memory=memory, connectors=connectors, android_bridge=android_bridge)
    setup_assistant = SetupAssistant(config=config, connectors=connectors, app_discovery=app_discovery)
    runtime_activity = RuntimeActivity()

    plugins = PluginManager(config.root_dir / "jarvis" / "plugins", state_path=config.data_dir / "plugins.json", logger=logger)
    plugins.load()
    voice_input = VoiceInputInterface()
    voice_output = VoiceOutputInterface()

    tools = ToolRegistry()
    context = ToolContext(
        config=config,
        logger=logger,
        connectors=connectors,
        memory=memory,
        tool_registry=tools,
        aliases=aliases,
        macros=macros,
        connector_builder=connector_builder,
        app_discovery=app_discovery,
        app_learning=app_learning,
        file_manager=file_manager,
        android_bridge=android_bridge,
        mode_planner=mode_planner,
        routines=routines,
        today_center=today_center,
        plugin_manager=plugins,
        voice_input=voice_input,
        voice_output=voice_output,
        trust_rules=trust_rules,
        action_firewall=action_firewall,
        autopilot=autopilot,
        goals=goals,
        task_planner=task_planner,
        quality_critic=quality_critic,
        next_best_step=next_best_step,
        setup_assistant=setup_assistant,
        smart_home=smart_home,
        runtime_activity=runtime_activity,
        undo_manager=undo_manager,
    )
    register_phase1_tools(tools)
    register_phase2_tools(tools)
    register_phase3_tools(tools)
    register_phase4_tools(tools)
    register_phase5_tools(tools)
    register_phase6_tools(tools)
    register_phase7_tools(tools)
    register_advanced_pack_tools(tools)
    register_responsiveness_tools(tools)
    register_smart_home_tools(tools)
    register_file_tools(tools)
    register_windows_runtime_tools(tools)

    default_mode = PermissionMode.from_value(config.default_mode)
    broker = ActionBroker(
        registry=tools,
        context=context,
        logger=logger,
        default_mode=default_mode,
        undo_manager=undo_manager,
        action_firewall=action_firewall,
    )
    context.broker = broker
    autopilot.bind_broker(broker)
    simulation_engine = SimulationEngine(broker=broker)
    action_queue = ActionQueue(broker=broker, simulation_engine=simulation_engine, logger=logger)
    ncu = NaturalCommandUnderstanding(
        aliases=aliases,
        macros=macros,
        context=context_stack,
        smart_home_intents=SmartHomeIntentResolver(),
    )

    ollama = OllamaClient(config, logger=logger)
    model_runtime = ModelRuntimeService(config=config, ollama=ollama, logger=logger)
    context.model_runtime = model_runtime
    model_registry = ModelRegistry(config=config, ollama=ollama)
    model_router = ModelRouter(model_registry)
    command_classifier = CommandClassifier(router=model_router, ollama=ollama)
    embedding_client = EmbeddingClient(memory=memory, ollama=ollama)
    vision_smoke = VisionSmokeClient(router=model_router, ollama=ollama)
    ai_workflows = AIWorkflowStatus(
        registry=model_registry,
        router=model_router,
        command_classifier=command_classifier,
        embedding_client=embedding_client,
        vision_smoke=vision_smoke,
    )
    web_search = WebSearchProvider(config)
    context.web_search = web_search
    web_research = WebResearchAgent(web_search)
    context.web_research = web_research
    voice_router = VoiceCommandRouter(broker)
    health_monitor = HealthMonitor(
        tool_registry=tools,
        connector_registry=connectors,
        plugin_manager=plugins,
        memory=memory,
        aliases=aliases,
        macros=macros,
        connector_builder=connector_builder,
        app_discovery=app_discovery,
        file_manager=file_manager,
        android_bridge=android_bridge,
        mode_planner=mode_planner,
        routines=routines,
        today_center=today_center,
        trust_rules=trust_rules,
        action_firewall=action_firewall,
        autopilot=autopilot,
        goals=goals,
        task_planner=task_planner,
        quality_critic=quality_critic,
        next_best_step=next_best_step,
        setup_assistant=setup_assistant,
        smart_home=smart_home,
        context_stack=context_stack,
        broker=broker,
        action_queue=action_queue,
        simulation_engine=simulation_engine,
        undo_manager=undo_manager,
        ollama=ollama,
        model_registry=model_registry,
        model_runtime=model_runtime,
        runtime_activity=runtime_activity,
        ai_workflows=ai_workflows,
        web_search=web_search,
        voice_input=voice_input,
        voice_output=voice_output,
        logger=logger,
    )
    context.health_monitor = health_monitor

    return JarvisRuntime(
        config=config,
        logger=logger,
        memory=memory,
        aliases=aliases,
        macros=macros,
        connector_builder=connector_builder,
        app_discovery=app_discovery,
        app_learning=app_learning,
        file_manager=file_manager,
        android_bridge=android_bridge,
        mode_planner=mode_planner,
        routines=routines,
        today_center=today_center,
        trust_rules=trust_rules,
        action_firewall=action_firewall,
        autopilot=autopilot,
        goals=goals,
        task_planner=task_planner,
        quality_critic=quality_critic,
        next_best_step=next_best_step,
        setup_assistant=setup_assistant,
        smart_home=smart_home,
        context_stack=context_stack,
        connectors=connectors,
        tools=tools,
        broker=broker,
        simulation_engine=simulation_engine,
        action_queue=action_queue,
        undo_manager=undo_manager,
        ncu=ncu,
        plugins=plugins,
        ollama=ollama,
        model_registry=model_registry,
        model_router=model_router,
        command_classifier=command_classifier,
        embedding_client=embedding_client,
        vision_smoke=vision_smoke,
        ai_workflows=ai_workflows,
        model_runtime=model_runtime,
        runtime_activity=runtime_activity,
        web_search=web_search,
        web_research=web_research,
        voice_input=voice_input,
        voice_output=voice_output,
        voice_router=voice_router,
        health_monitor=health_monitor,
        jobs=jobs,
    )
