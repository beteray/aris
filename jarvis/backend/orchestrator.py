from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any
import unicodedata

from jarvis.ai.command_classifier import CommandClassifier
from jarvis.ai.embedding_client import EmbeddingClient
from jarvis.ai.model_registry import ModelRegistry
from jarvis.ai.model_router import ModelRouter
from jarvis.ai.natural_command_understanding import NaturalCommandUnderstanding
from jarvis.ai.ollama_client import OllamaClient
from jarvis.ai.vision_smoke import VisionSmokeClient
from jarvis.ai.workflow_status import AIWorkflowStatus
from jarvis.android.adb_bridge import AdbBridge
from jarvis.android.android_status import ANDROID_CONNECTOR_IDS, AndroidStatusReport
from jarvis.android.kde_connect_bridge import KdeConnectBridge
from jarvis.android.localsend_client import LocalSendClient
from jarvis.android.ntfy_client import NtfyClient
from jarvis.android.scrcpy_launcher import ScrcpyLauncher
from jarvis.android.syncthing_bridge import SyncthingBridge
from jarvis.backend.action_broker import ActionBroker
from jarvis.backend.action_queue import ActionQueue
from jarvis.backend.aliases import AliasStore
from jarvis.backend.app_connector_builder import AppConnectorBuilder
from jarvis.backend.config import JarvisConfig, load_config
from jarvis.backend.connector_registry import ConnectorRegistry
from jarvis.backend.context_stack import ContextStack
from jarvis.backend.file_manager import SafeFileManager
from jarvis.backend.health_monitor import HealthMonitor
from jarvis.backend.logger import JsonlLogger
from jarvis.backend.macros import MacroStore
from jarvis.backend.memory import MemoryStore
from jarvis.backend.permissions import PermissionMode
from jarvis.backend.plugin_manager import PluginManager
from jarvis.backend.simulation_engine import SimulationEngine
from jarvis.backend.tool_registry import ToolContext, ToolRegistry
from jarvis.backend.undo_manager import UndoManager
from jarvis.connectors.android_connector import (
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
from jarvis.connectors.game_launcher_connector import GameLauncherConnector
from jarvis.connectors.obs_connector import ObsConnector
from jarvis.connectors.spotify_connector import SpotifyConnector
from jarvis.connectors.vscode_connector import VsCodeConnector
from jarvis.connectors.windows_connector import WindowsConnector
from jarvis.internet.web_search import WebSearchProvider
from jarvis.tools.register import register_file_tools, register_phase1_tools, register_phase2_tools, register_phase3_tools, register_phase4_tools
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
    file_manager: SafeFileManager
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
    web_search: WebSearchProvider
    voice_input: VoiceInputInterface
    voice_output: VoiceOutputInterface
    voice_router: VoiceCommandRouter
    health_monitor: HealthMonitor

    def set_mode(self, mode: str) -> dict[str, Any]:
        self.broker.set_mode(PermissionMode.from_value(mode))
        return {"mode": self.broker.state.mode.value}

    def handle_chat(self, message: str) -> dict[str, Any]:
        text = message.strip()
        if not text:
            return {"status": "ERROR", "message": "Message cannot be empty.", "data": {}}
        if " ".join(text.lower().split()) in {"stop", "jarvis stop", "jarvis zatrzymaj", "zatrzymaj"}:
            return self.broker.trigger_emergency_stop(source="chat").to_dict()
        if text == "/status":
            return self.broker.execute("system.status", original_command=text).to_dict()
        if text == "/notes":
            return self.broker.execute("notes.list", original_command=text).to_dict()
        route = self.model_router.route("chat")
        if route.selected_model is None:
            return {
                "status": route.status.value,
                "message": route.message,
                "data": {"route": route.to_dict(), "ollama": self.model_registry.get_status()},
            }
        response = self.ollama.generate(
            text,
            model=route.selected_model,
            system=(
                "You are Jarvis, a local-first AI system assistant for Windows. "
                "Be short, practical, calm, and honest. Do not invent tool results."
            ),
            stream=False,
        )
        self.logger.action({"event": "chat", "message": text, "result": response.to_dict()})
        if response.message:
            self.context_stack.set("last_assistant_answer", response.message, source="chat")
        return response.to_dict()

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
        preview_command = self._extract_plan_preview_command(message)
        if preview_command is not None:
            return self.preview_natural_command(preview_command)

        parsed = self.ncu.parse(message)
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
        result = self.action_queue.run_parsed_command(parsed, simulate=simulate)
        self._update_context_from_queue_result(result)
        return result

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

    def confirm_pending_action(self, confirmation_kind: str | None = None) -> dict[str, Any]:
        result = self.action_queue.confirm_pending(confirmation_kind=confirmation_kind)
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
        return " ".join(text.split())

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
    memory = MemoryStore(config.db_path, logger=logger)
    aliases = AliasStore(config.data_dir / "aliases.json", logger=logger)
    macros = MacroStore(config.data_dir / "macros.json", logger=logger)
    connector_builder = AppConnectorBuilder(config.data_dir / "custom_connectors.json", logger=logger)
    file_manager = SafeFileManager(config=config, logger=logger)
    context_stack = ContextStack(logger=logger)
    undo_manager = UndoManager(memory=memory, logger=logger)

    connectors = ConnectorRegistry()
    connectors.register(WindowsConnector(config))
    connectors.register(BrowserConnector())
    connectors.register(SpotifyConnector(config))
    connectors.register(DiscordConnector(config))
    connectors.register(ObsConnector(config))
    connectors.register(VsCodeConnector(config))
    connectors.register(GameLauncherConnector(config))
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

    tools = ToolRegistry()
    context = ToolContext(
        config=config,
        logger=logger,
        connectors=connectors,
        memory=memory,
        aliases=aliases,
        macros=macros,
        connector_builder=connector_builder,
        file_manager=file_manager,
        undo_manager=undo_manager,
    )
    register_phase1_tools(tools)
    register_phase2_tools(tools)
    register_phase3_tools(tools)
    register_phase4_tools(tools)
    register_file_tools(tools)

    default_mode = PermissionMode.from_value(config.default_mode)
    broker = ActionBroker(
        registry=tools,
        context=context,
        logger=logger,
        default_mode=default_mode,
        undo_manager=undo_manager,
    )
    simulation_engine = SimulationEngine(broker=broker)
    action_queue = ActionQueue(broker=broker, simulation_engine=simulation_engine, logger=logger)
    ncu = NaturalCommandUnderstanding(aliases=aliases, macros=macros, context=context_stack)

    plugins = PluginManager(config.root_dir / "jarvis" / "plugins", logger=logger)
    plugins.load()

    ollama = OllamaClient(config, logger=logger)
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
    voice_input = VoiceInputInterface()
    voice_output = VoiceOutputInterface()
    voice_router = VoiceCommandRouter(broker)
    health_monitor = HealthMonitor(
        tool_registry=tools,
        connector_registry=connectors,
        plugin_manager=plugins,
        memory=memory,
        aliases=aliases,
        macros=macros,
        connector_builder=connector_builder,
        file_manager=file_manager,
        context_stack=context_stack,
        broker=broker,
        action_queue=action_queue,
        simulation_engine=simulation_engine,
        undo_manager=undo_manager,
        ollama=ollama,
        model_registry=model_registry,
        ai_workflows=ai_workflows,
        web_search=web_search,
        voice_input=voice_input,
        voice_output=voice_output,
        logger=logger,
    )

    return JarvisRuntime(
        config=config,
        logger=logger,
        memory=memory,
        aliases=aliases,
        macros=macros,
        connector_builder=connector_builder,
        file_manager=file_manager,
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
        web_search=web_search,
        voice_input=voice_input,
        voice_output=voice_output,
        voice_router=voice_router,
        health_monitor=health_monitor,
    )
