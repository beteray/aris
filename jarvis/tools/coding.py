from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path
from typing import Any

from jarvis.backend.action_types import ToolExecution
from jarvis.backend.tool_registry import ToolContext


def _run_command(command: list[str], cwd: Path, timeout: int = 60) -> dict[str, Any]:
    completed = subprocess.run(
        command,
        cwd=cwd,
        capture_output=True,
        text=True,
        timeout=timeout,
    )
    return {
        "command": command,
        "returncode": completed.returncode,
        "stdout": completed.stdout[-20_000:],
        "stderr": completed.stderr[-20_000:],
    }


def _git_value(root: Path, args: list[str]) -> str | None:
    try:
        completed = subprocess.run(["git", *args], cwd=root, capture_output=True, text=True, timeout=10)
    except Exception:
        return None
    if completed.returncode != 0:
        return None
    return completed.stdout.strip()


def _resolve_project_path(root: Path, value: str) -> Path:
    target = (root / value).resolve(strict=False)
    try:
        target.relative_to(root.resolve(strict=False))
    except ValueError as exc:
        raise ValueError(f"Path is outside the current project: {target}") from exc
    return target


def coding_project_info_tool(args: dict[str, Any], context: ToolContext) -> ToolExecution:
    root = context.config.root_dir.resolve(strict=False)
    branch = _git_value(root, ["branch", "--show-current"])
    status = _git_value(root, ["status", "--short"])
    py_files = list(root.glob("jarvis/**/*.py")) + list(root.glob("tests/**/*.py")) + list(root.glob("tools/**/*.py"))
    data = {
        "root": str(root),
        "git_branch": branch,
        "git_status_short": status,
        "python_file_count": len(py_files),
        "requirements_file": str(root / "requirements.txt"),
        "requirements_exists": (root / "requirements.txt").exists(),
    }
    return ToolExecution.success(
        "Project info loaded.",
        data=data,
        verification={"verified": True, "root_exists": root.exists()},
    )


def coding_read_logs_tool(args: dict[str, Any], context: ToolContext) -> ToolExecution:
    stream = str(args.get("stream", "actions")).strip().lower()
    allowed = {"actions": "actions.jsonl", "errors": "errors.jsonl", "health": "health.jsonl", "memory": "memory.jsonl"}
    if stream not in allowed:
        return ToolExecution.error(f"Unsupported log stream: {stream}")
    path = context.config.logs_dir / allowed[stream]
    limit = max(1, min(int(args.get("limit", 20)), 200))
    if not path.exists():
        return ToolExecution.success(
            "Log stream is empty.",
            data={"stream": stream, "path": str(path), "entries": [], "count": 0},
            verification={"verified": True, "exists": False},
        )
    entries: list[dict[str, Any]] = []
    for line in path.read_text(encoding="utf-8").splitlines()[-limit:]:
        try:
            entries.append(json.loads(line))
        except json.JSONDecodeError:
            entries.append({"raw": line})
    return ToolExecution.success(
        "Log stream read.",
        data={"stream": stream, "path": str(path), "entries": entries, "count": len(entries)},
        verification={"verified": True, "exists": True, "count": len(entries)},
    )


def coding_check_requirements_tool(args: dict[str, Any], context: ToolContext) -> ToolExecution:
    root = context.config.root_dir.resolve(strict=False)
    result = _run_command([sys.executable, "-m", "pip", "check"], cwd=root, timeout=60)
    if result["returncode"] != 0:
        return ToolExecution.error("pip check reported broken requirements.", data=result)
    return ToolExecution.success(
        "pip check passed.",
        data=result,
        verification={"verified": True, "returncode": result["returncode"]},
    )


def coding_run_tests_tool(args: dict[str, Any], context: ToolContext) -> ToolExecution:
    root = context.config.root_dir.resolve(strict=False)
    target_value = str(args.get("target", "tests")).strip() or "tests"
    target = _resolve_project_path(root, target_value)
    if not target.exists():
        return ToolExecution.error(f"Test target does not exist: {target}")
    timeout = max(5, min(int(args.get("timeout_seconds", 120)), 600))
    result = _run_command([sys.executable, "-m", "pytest", str(target)], cwd=root, timeout=timeout)
    if result["returncode"] != 0:
        return ToolExecution.error("pytest reported failures.", data=result)
    return ToolExecution.success(
        "pytest completed successfully.",
        data=result,
        verification={
            "verified": True,
            "returncode": result["returncode"],
            "confirmed": bool(args.get("__confirmed")),
            "confirmation_kind": args.get("__confirmation_kind"),
        },
    )
