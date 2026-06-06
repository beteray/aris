from __future__ import annotations

from pathlib import Path
from typing import Any

from jarvis.backend.action_types import ToolExecution
from jarvis.backend.tool_registry import ToolContext
from jarvis.connectors.app_connector_base import ApplicationConnector
from jarvis.connectors.base_connector import BaseConnector
from jarvis.connectors.vscode_connector import VsCodeConnector


def _get_connector(context: ToolContext, connector_id: str) -> BaseConnector | None:
    return context.connectors.get(connector_id)


def _get_app_connector(context: ToolContext, connector_id: str) -> ApplicationConnector | None:
    connector = context.connectors.get(connector_id)
    if isinstance(connector, ApplicationConnector):
        return connector
    return None


def app_connector_list_tool(args: dict[str, Any], context: ToolContext) -> ToolExecution:
    connectors = [connector.status() for connector in context.connectors.list_connectors()]
    return ToolExecution.success(
        "Connectors loaded.",
        data={"connectors": connectors},
        verification={"verified": True, "count": len(connectors)},
    )


def app_connector_status_tool(args: dict[str, Any], context: ToolContext) -> ToolExecution:
    connector_id = str(args.get("connector_id", "")).strip()
    if not connector_id:
        return ToolExecution.error("Missing required argument: connector_id")
    connector = _get_connector(context, connector_id)
    if connector is None:
        return ToolExecution.not_configured(f"Connector is not available: {connector_id}")
    return ToolExecution.success(
        "Connector status checked.",
        data=connector.status(),
        verification={"verified": True},
    )


def app_connector_launch_tool(args: dict[str, Any], context: ToolContext) -> ToolExecution:
    connector_id = str(args.get("connector_id", "")).strip()
    if not connector_id:
        return ToolExecution.error("Missing required argument: connector_id")
    connector = _get_app_connector(context, connector_id)
    if connector is None:
        if context.app_discovery is not None:
            result = context.app_discovery.launch(connector_id)
            if result.get("status") in {"VERIFIED", "LAUNCHED_UNVERIFIED"}:
                return ToolExecution.success(str(result["message"]), data=result, verification={"verified": bool(result.get("verified")), "universal_app_discovery": True})
        return ToolExecution.not_configured(f"Launchable application connector is not available: {connector_id}")
    extra_args = args.get("extra_args", [])
    if not isinstance(extra_args, list):
        return ToolExecution.error("extra_args must be a list.")
    try:
        result = connector.launch(extra_args=[str(item) for item in extra_args])
    except RuntimeError as exc:
        if context.app_discovery is not None:
            result = context.app_discovery.launch(connector.display_name)
            if result.get("status") in {"VERIFIED", "LAUNCHED_UNVERIFIED"}:
                return ToolExecution.success(str(result["message"]), data=result, verification={"verified": bool(result.get("verified")), "universal_app_discovery": True})
        return ToolExecution.not_configured(
            str(exc),
            data={"connector_id": connector_id, "metadata": connector.metadata()},
        )
    return ToolExecution.success(
        f"Launch requested for {connector.display_name}.",
        data=result,
        verification={"verified": bool(result.get("verified")), "note": result.get("verification_note")},
    )


def app_connector_search_tool(args: dict[str, Any], context: ToolContext) -> ToolExecution:
    connector_id = str(args.get("connector_id", "")).strip()
    query = str(args.get("query", "")).strip()
    if not connector_id:
        return ToolExecution.error("Missing required argument: connector_id")
    if not query:
        return ToolExecution.error("Missing required argument: query")
    connector = _get_connector(context, connector_id)
    if connector is None:
        return ToolExecution.not_configured(f"Connector is not available: {connector_id}")
    search = getattr(connector, "search", None)
    if search is None or not callable(search):
        return ToolExecution.not_configured(
            f"Connector does not expose search: {connector_id}",
            data={"connector_id": connector_id, "metadata": connector.metadata()},
        )
    try:
        result = search(query)
    except RuntimeError as exc:
        return ToolExecution.not_configured(
            str(exc),
            data={"connector_id": connector_id, "metadata": connector.metadata()},
        )
    except ValueError as exc:
        return ToolExecution.error(str(exc), data={"connector_id": connector_id})
    return ToolExecution.success(
        f"Search fallback prepared for {connector.display_name}.",
        data=result,
        verification={
            "verified": bool(result.get("verified")),
            "playback_started": bool(result.get("playback_started")),
            "capability_status": result.get("capability_status"),
        },
    )


def app_connector_capabilities_tool(args: dict[str, Any], context: ToolContext) -> ToolExecution:
    connector_id = str(args.get("connector_id", "")).strip()
    if connector_id:
        connector = _get_connector(context, connector_id)
        if connector is None:
            return ToolExecution.not_configured(f"Connector is not available: {connector_id}")
        connectors = [connector.metadata()]
    else:
        connectors = [connector.metadata() for connector in context.connectors.list_connectors()]
    return ToolExecution.success(
        "Connector capabilities loaded.",
        data={"connectors": connectors},
        verification={"verified": True, "count": len(connectors)},
    )


def vscode_open_path_tool(args: dict[str, Any], context: ToolContext) -> ToolExecution:
    connector = context.connectors.get("vscode")
    if not isinstance(connector, VsCodeConnector):
        return ToolExecution.not_configured("VS Code connector is not available.")
    path_value = str(args.get("path", "")).strip()
    if not path_value:
        return ToolExecution.error("Missing required argument: path")
    result = connector.open_path(Path(path_value))
    return ToolExecution.success(
        "VS Code open path requested.",
        data=result,
        verification={"verified": bool(result.get("verified")), "note": result.get("verification_note")},
    )


def connector_builder_create_tool(args: dict[str, Any], context: ToolContext) -> ToolExecution:
    if context.connector_builder is None:
        return ToolExecution.not_configured("App Connector Builder is not available.")
    manifest = context.connector_builder.create_manifest(
        name=str(args.get("name", "")),
        executable=str(args.get("executable", "")),
        process_name=str(args.get("process_name", "")),
        fallback_command=str(args.get("fallback_command", "")),
    )
    if context.connectors.get(manifest.connector_id) is None:
        context.connectors.register(ApplicationConnector(manifest.to_definition(), context.config))
    return ToolExecution.success(
        "Experimental connector manifest created.",
        data={"manifest": manifest.to_dict()},
        verification={"verified": True, "connector_id": manifest.connector_id, "experimental": manifest.experimental},
    )


def connector_builder_list_tool(args: dict[str, Any], context: ToolContext) -> ToolExecution:
    if context.connector_builder is None:
        return ToolExecution.not_configured("App Connector Builder is not available.")
    manifests = [manifest.to_dict() for manifest in context.connector_builder.list_manifests()]
    return ToolExecution.success(
        "Custom connector manifests loaded.",
        data={"manifests": manifests},
        verification={"verified": True, "count": len(manifests)},
    )


def connector_builder_inspect_process_tool(args: dict[str, Any], context: ToolContext) -> ToolExecution:
    if context.connector_builder is None:
        return ToolExecution.not_configured("App Connector Builder is not available.")
    process_name = str(args.get("process_name", "")).strip()
    matches = context.connector_builder.inspect_process(process_name)
    return ToolExecution.success(
        "Process inspection completed.",
        data={"process_name": process_name, "matches": matches},
        verification={"verified": True, "count": len(matches)},
    )


def connector_builder_teach_macro_tool(args: dict[str, Any], context: ToolContext) -> ToolExecution:
    if context.connector_builder is None:
        return ToolExecution.not_configured("App Connector Builder is not available.")
    if context.macros is None:
        return ToolExecution.not_configured("Macro store is not available.")
    connector_id = str(args.get("connector_id", "")).strip()
    phrase = str(args.get("phrase", "")).strip()
    expansion = str(args.get("expansion", "")).strip()
    manifest = context.connector_builder.teach_action(connector_id, phrase, expansion)
    macro = context.macros.set_macro(phrase, expansion)
    return ToolExecution.success(
        "Connector action taught as a local macro.",
        data={"manifest": manifest.to_dict(), "macro": macro.to_dict()},
        verification={"verified": True, "connector_id": connector_id, "phrase": phrase},
    )
