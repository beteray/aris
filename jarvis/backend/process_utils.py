from __future__ import annotations

import locale
import shutil
import subprocess
from dataclasses import dataclass
from os import PathLike
from pathlib import Path
from typing import Mapping, Sequence


@dataclass(frozen=True)
class ProcessResult:
    args: Sequence[str | PathLike[str]]
    returncode: int
    stdout: str
    stderr: str


def resolve_executable(configured: str, fallback_name: str) -> str | None:
    candidate = configured.strip()
    if candidate:
        candidate_path = Path(candidate).expanduser()
        if candidate_path.exists():
            return str(candidate_path)
        return shutil.which(candidate)
    return shutil.which(fallback_name)


def safe_decode(value: bytes | str | None) -> str:
    """Decode external-tool output without allowing Windows reader threads to fail."""
    if value is None:
        return ""
    if isinstance(value, str):
        return value
    try:
        return value.decode("utf-8")
    except UnicodeDecodeError:
        preferred = locale.getpreferredencoding(False) or "utf-8"
        return value.decode(preferred, errors="replace")


def run_process(
    args: Sequence[str | PathLike[str]],
    *,
    cwd: str | PathLike[str] | None = None,
    timeout: float | None = None,
    env: Mapping[str, str] | None = None,
    check: bool = False,
) -> ProcessResult:
    """Run a captured subprocess as bytes, then decode output safely."""
    completed = subprocess.run(
        list(args),
        cwd=cwd,
        capture_output=True,
        text=False,
        timeout=timeout,
        env=env,
        check=False,
    )
    result = ProcessResult(
        args=args,
        returncode=completed.returncode,
        stdout=safe_decode(completed.stdout),
        stderr=safe_decode(completed.stderr),
    )
    if check and result.returncode != 0:
        raise subprocess.CalledProcessError(
            result.returncode,
            list(args),
            output=result.stdout,
            stderr=result.stderr,
        )
    return result


def run_command(args: Sequence[str | PathLike[str]], timeout_seconds: int = 10) -> ProcessResult:
    result = run_process(args, timeout=timeout_seconds)
    return ProcessResult(
        args=result.args,
        returncode=result.returncode,
        stdout=result.stdout.strip(),
        stderr=result.stderr.strip(),
    )
