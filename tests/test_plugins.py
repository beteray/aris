import json
from pathlib import Path

from jarvis.backend.action_types import ToolExecution
from jarvis.backend.permissions import PermissionMode, RiskLevel
from jarvis.backend.plugin_manager import PluginManager
from jarvis.backend.status import FeatureStatus
from jarvis.backend.tool_registry import ToolContext, ToolRegistry, ToolSpec


def _handler(args: dict[str, object], context: ToolContext) -> ToolExecution:
    return ToolExecution.success("ok")


def test_plugin_manager_validates_declared_tools(tmp_path: Path) -> None:
    plugin_dir = tmp_path / "plugins" / "test_plugin"
    plugin_dir.mkdir(parents=True)
    (plugin_dir / "plugin.json").write_text(
        json.dumps(
            {
                "name": "test_plugin",
                "version": "0.1.0",
                "description": "test",
                "enabled": True,
                "tools": ["test.tool"],
            }
        ),
        encoding="utf-8",
    )
    registry = ToolRegistry()
    registry.register(
        ToolSpec(
            name="test.tool",
            description="test",
            risk=RiskLevel.READ_ONLY,
            required_mode=PermissionMode.SAFE,
            handler=_handler,
        )
    )
    manager = PluginManager(tmp_path / "plugins")
    manager.load()
    checks = manager.health_checks(registry)
    assert checks[0].status == FeatureStatus.PARTIAL
    assert checks[0].details["code_loaded"] is False


def test_plugin_manager_reports_missing_tools(tmp_path: Path) -> None:
    plugin_dir = tmp_path / "plugins" / "broken_plugin"
    plugin_dir.mkdir(parents=True)
    (plugin_dir / "plugin.json").write_text(
        json.dumps(
            {
                "name": "broken_plugin",
                "version": "0.1.0",
                "description": "broken",
                "enabled": True,
                "tools": ["missing.tool"],
            }
        ),
        encoding="utf-8",
    )
    manager = PluginManager(tmp_path / "plugins")
    manager.load()
    checks = manager.health_checks(ToolRegistry())
    assert checks[0].status == FeatureStatus.ERROR
    assert checks[0].details["missing_tools"] == ["missing.tool"]
