from __future__ import annotations

import json
from dataclasses import dataclass
from typing import Any

from jarvis.ai.model_registry import ModelRegistry
from jarvis.ai.ollama_client import OllamaClient
from jarvis.backend.action_broker import ActionBroker
from jarvis.backend.connector_registry import ConnectorRegistry
from jarvis.backend.context_stack import ContextStack
from jarvis.backend.memory import MemoryStore
from jarvis.backend.plugin_manager import PluginManager
from jarvis.backend.action_queue import ActionQueue
from jarvis.backend.simulation_engine import SimulationEngine
from jarvis.backend.undo_manager import UndoManager
from jarvis.backend.aliases import AliasStore
from jarvis.backend.macros import MacroStore
from jarvis.backend.app_connector_builder import AppConnectorBuilder
from jarvis.backend.status import FeatureStatus, HealthCheck
from jarvis.backend.tool_registry import ToolRegistry
from jarvis.internet.web_search import WebSearchProvider
from jarvis.voice.voice_input import VoiceInputInterface
from jarvis.voice.voice_output import VoiceOutputInterface


@dataclass(frozen=True)
class HealthReport:
    checks: list[HealthCheck]

    @property
    def working_count(self) -> int:
        return sum(1 for check in self.checks if check.status == FeatureStatus.WORKING)

    @property
    def total_count(self) -> int:
        return len(self.checks)

    def to_dict(self) -> dict[str, Any]:
        return {
            "summary": f"{self.working_count}/{self.total_count} functions working",
            "working_count": self.working_count,
            "total_count": self.total_count,
            "checks": [check.to_dict() for check in self.checks],
        }


class HealthMonitor:
    def __init__(
        self,
        tool_registry: ToolRegistry,
        connector_registry: ConnectorRegistry,
        plugin_manager: PluginManager,
        memory: MemoryStore,
        broker: ActionBroker,
        aliases: AliasStore,
        macros: MacroStore,
        connector_builder: AppConnectorBuilder,
        app_discovery: Any,
        file_manager: Any,
        android_bridge: Any,
        mode_planner: Any,
        routines: Any,
        today_center: Any,
        trust_rules: Any,
        action_firewall: Any,
        autopilot: Any,
        goals: Any,
        task_planner: Any,
        quality_critic: Any,
        next_best_step: Any,
        setup_assistant: Any,
        smart_home: Any,
        context_stack: ContextStack,
        action_queue: ActionQueue,
        simulation_engine: SimulationEngine,
        undo_manager: UndoManager,
        ollama: OllamaClient,
        model_registry: ModelRegistry,
        model_runtime: Any | None,
        runtime_activity: Any | None,
        ai_workflows: Any | None,
        web_search: WebSearchProvider,
        voice_input: VoiceInputInterface,
        voice_output: VoiceOutputInterface,
        logger: Any,
    ) -> None:
        self.tool_registry = tool_registry
        self.connector_registry = connector_registry
        self.plugin_manager = plugin_manager
        self.memory = memory
        self.broker = broker
        self.aliases = aliases
        self.macros = macros
        self.connector_builder = connector_builder
        self.app_discovery = app_discovery
        self.file_manager = file_manager
        self.android_bridge = android_bridge
        self.mode_planner = mode_planner
        self.routines = routines
        self.today_center = today_center
        self.trust_rules = trust_rules
        self.action_firewall = action_firewall
        self.autopilot = autopilot
        self.goals = goals
        self.task_planner = task_planner
        self.quality_critic = quality_critic
        self.next_best_step = next_best_step
        self.setup_assistant = setup_assistant
        self.smart_home = smart_home
        self.context_stack = context_stack
        self.action_queue = action_queue
        self.simulation_engine = simulation_engine
        self.undo_manager = undo_manager
        self.ollama = ollama
        self.model_registry = model_registry
        self.model_runtime = model_runtime
        self.runtime_activity = runtime_activity
        self.ai_workflows = ai_workflows
        self.web_search = web_search
        self.voice_input = voice_input
        self.voice_output = voice_output
        self.logger = logger

    def run_checks(self) -> HealthReport:
        checks: list[HealthCheck] = [
            HealthCheck(
                name="permissions",
                status=FeatureStatus.WORKING,
                message="Permission modes and risk rules are loaded.",
            ),
            HealthCheck(
                name="action_broker",
                status=FeatureStatus.WORKING,
                message="Action Broker is loaded.",
                details={
                    "mode": self.broker.state.mode.value,
                    "emergency_stop_active": self.broker.state.emergency_stop_active,
                },
            ),
        ]

        try:
            self.memory.health_check()
            checks.append(
                HealthCheck(
                    name="database",
                    status=FeatureStatus.WORKING,
                    message="SQLite database is reachable.",
                )
            )
        except Exception as exc:
            checks.append(HealthCheck(name="database", status=FeatureStatus.ERROR, message=str(exc)))

        registered_tools = self.tool_registry.list_tools()
        checks.append(
            HealthCheck(
                name="tools",
                status=FeatureStatus.WORKING if registered_tools else FeatureStatus.ERROR,
                message=f"{len(registered_tools)} tools registered.",
                details={"tools": [tool.name for tool in registered_tools]},
            )
        )
        checks.extend(self.connector_registry.health_checks())
        checks.extend(self.plugin_manager.health_checks(self.tool_registry))
        checks.append(self.aliases.health_check())
        checks.append(self.macros.health_check())
        checks.append(self.connector_builder.health_check())
        if self.app_discovery is not None:
            checks.append(self.app_discovery.health_check())
        if self.file_manager is not None:
            checks.append(self.file_manager.health_check())
        if self.android_bridge is not None:
            checks.append(self.android_bridge.health_check(self.connector_registry))
        if self.mode_planner is not None:
            checks.append(self.mode_planner.health_check())
        if self.routines is not None:
            checks.append(self.routines.health_check())
        if self.today_center is not None:
            checks.append(self.today_center.health_check())
        for service in [
            self.trust_rules,
            self.action_firewall,
            self.autopilot,
            self.goals,
            self.task_planner,
            self.quality_critic,
            self.next_best_step,
            self.setup_assistant,
        ]:
            if service is not None:
                checks.append(service.health_check())
        checks.append(self.context_stack.health_check())
        checks.append(self.action_queue.health_check())
        checks.append(self.simulation_engine.health_check())
        checks.append(self.undo_manager.health_check())
        checks.append(self.ollama.health_check())
        checks.append(self.model_registry.health_check())
        if self.model_runtime is not None:
            checks.append(self.model_runtime.health_check())
        if self.runtime_activity is not None:
            checks.append(self.runtime_activity.health_check())
        if self.ai_workflows is not None:
            checks.append(self.ai_workflows.health_check())
        checks.append(self._last_errors_check())
        checks.append(self.web_search.health_check())
        checks.append(self.voice_input.health_check())
        checks.append(self.voice_output.health_check())
        checks.extend(
            [
                HealthCheck(
                    name="ncu",
                    status=FeatureStatus.WORKING,
                    message="Rule-based Phase 2 NCU is available for supported commands.",
                ),
                HealthCheck(
                    name="confirmation_popups",
                    status=FeatureStatus.WORKING,
                    message="GUI confirmation flow is wired for queued actions that need confirmation.",
                ),
                HealthCheck(
                    name="screen_reader",
                    status=FeatureStatus.PARTIAL,
                    message="Screen status and active-window inspection are available; screenshots and OCR/vision remain confirmation-gated and not configured.",
                ),
            ]
        )
        report = HealthReport(checks=checks)
        self.logger.health(report.to_dict())
        return report

    def _last_errors_check(self) -> HealthCheck:
        errors = self._recent_errors(limit=5)
        return HealthCheck(
            name="last_errors",
            status=FeatureStatus.WORKING,
            message=f"{len(errors)} recent error record(s) available.",
            details={"errors": errors},
        )

    def _recent_errors(self, limit: int = 5) -> list[dict[str, Any]]:
        results: list[dict[str, Any]] = []
        logs_dir = getattr(self.logger, "logs_dir", None)
        if logs_dir is None:
            return results
        for stream, path_name in [("errors", "errors.jsonl"), ("actions", "actions.jsonl")]:
            path = logs_dir / path_name
            if not path.exists():
                continue
            for line in reversed(path.read_text(encoding="utf-8").splitlines()[-120:]):
                try:
                    entry = json.loads(line)
                except json.JSONDecodeError:
                    continue
                if stream == "actions" and entry.get("execution_result") == "SUCCESS":
                    continue
                if stream == "actions" and entry.get("event") != "action_result":
                    continue
                results.append(
                    {
                        "stream": stream,
                        "timestamp": entry.get("timestamp"),
                        "event": entry.get("event"),
                        "tool_or_connector": entry.get("tool_or_connector"),
                        "execution_result": entry.get("execution_result"),
                        "message": entry.get("error_message") or entry.get("error") or entry.get("message"),
                    }
                )
                if len(results) >= limit:
                    return results
        return results
