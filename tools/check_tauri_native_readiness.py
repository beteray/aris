from __future__ import annotations

import argparse
import json
import os
import shutil
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Any

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from jarvis.backend.process_utils import run_process


ARTIFACT_PATHS = [
    "frontend/aris-desktop/node_modules",
    "frontend/aris-desktop/dist",
    "frontend/aris-desktop/.vite",
    "frontend/aris-desktop/src-tauri/target",
]

NEXT_STEPS = {
    "rust": "Install Rust with official rustup from https://rustup.rs/, then open a new terminal.",
    "msvc": (
        "Install Microsoft Visual Studio Build Tools from "
        "https://visualstudio.microsoft.com/downloads/ with Desktop development with C++."
    ),
    "windows_sdk": "Include a Windows 10 or 11 SDK in the Visual Studio Build Tools installation.",
    "webview2": (
        "Install Microsoft Edge WebView2 Runtime from "
        "https://developer.microsoft.com/microsoft-edge/webview2/."
    ),
    "npm_dependencies": "Run npm install in frontend/aris-desktop.",
}


@dataclass(frozen=True)
class ReadinessCheck:
    name: str
    status: str
    message: str
    details: dict[str, Any]

    def to_dict(self) -> dict[str, Any]:
        return {
            "name": self.name,
            "status": self.status,
            "message": self.message,
            "details": self.details,
        }


def _command_version(name: str, *version_args: str) -> tuple[bool, str, str | None]:
    executable = shutil.which(name)
    if not executable and name in {"rustc", "cargo", "rustup"}:
        rustup_candidate = Path.home() / ".cargo" / "bin" / f"{name}.exe"
        if rustup_candidate.exists():
            executable = str(rustup_candidate)
    if not executable:
        return False, "", None
    result = run_process([executable, *version_args], timeout=15)
    output = (result.stdout or result.stderr).strip()
    return result.returncode == 0, output, executable


def _git_lines(root: Path, *args: str) -> tuple[int, list[str], str]:
    result = run_process(["git", *args], cwd=root, timeout=20)
    lines = [line.strip() for line in result.stdout.splitlines() if line.strip()]
    return result.returncode, lines, result.stderr.strip()


def _windows_sdk_versions() -> list[str]:
    roots: list[Path] = []
    for key in ("ProgramFiles(x86)", "ProgramFiles"):
        value = os.environ.get(key)
        if value:
            roots.append(Path(value) / "Windows Kits" / "10" / "Include")
    versions: list[str] = []
    for include_root in roots:
        if not include_root.exists():
            continue
        for candidate in include_root.iterdir():
            if candidate.is_dir() and (candidate / "um" / "Windows.h").exists():
                versions.append(candidate.name)
    return sorted(set(versions))


def _tauri_info(frontend: Path, npm_path: str | None) -> tuple[bool, str, str]:
    if not npm_path:
        return False, "", "npm is unavailable."
    result = run_process([npm_path, "run", "tauri", "--", "info"], cwd=frontend, timeout=90)
    combined = "\n".join(part for part in [result.stdout.strip(), result.stderr.strip()] if part)
    return result.returncode == 0, combined, result.stderr.strip()


def run_tauri_native_readiness_checks(root: Path) -> dict[str, Any]:
    frontend = root / "frontend" / "aris-desktop"
    package_path = frontend / "package.json"
    tauri_dir = frontend / "src-tauri"
    tauri_config = tauri_dir / "tauri.conf.json"
    cargo_toml = tauri_dir / "Cargo.toml"
    native_executable = tauri_dir / "target" / "release" / "aris-desktop.exe"

    checks: list[ReadinessCheck] = []
    failed_reasons: list[str] = []
    missing_native: list[str] = []
    next_steps: list[str] = []

    required_paths = [frontend, package_path, tauri_dir, tauri_config, cargo_toml]
    missing_paths = [str(path.relative_to(root)) for path in required_paths if not path.exists()]
    structure_ok = not missing_paths
    checks.append(
        ReadinessCheck(
            "native_project_structure",
            "OK" if structure_ok else "FAILED",
            "Tauri frontend structure is complete." if structure_ok else "Required Tauri frontend files are missing.",
            {"missing": missing_paths},
        )
    )
    if not structure_ok:
        failed_reasons.append("Required Tauri project files are missing.")

    tauri_config_data: dict[str, Any] = {}
    tauri_config_error = ""
    cargo_text = ""
    if tauri_config.exists():
        try:
            tauri_config_data = json.loads(tauri_config.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            tauri_config_error = str(exc)
    if cargo_toml.exists():
        cargo_text = cargo_toml.read_text(encoding="utf-8", errors="replace")
    tauri_build = tauri_config_data.get("build", {})
    tauri_config_ok = (
        bool(tauri_config_data)
        and tauri_build.get("frontendDist") == "../dist"
        and bool(tauri_build.get("beforeBuildCommand"))
        and bool(tauri_config_data.get("app", {}).get("windows"))
        and "[package]" in cargo_text
        and 'tauri = { version = "2"' in cargo_text
    )
    checks.append(
        ReadinessCheck(
            "tauri_configuration",
            "OK" if tauri_config_ok else "FAILED",
            "Tauri build configuration and Cargo manifest are valid for the current scaffold."
            if tauri_config_ok
            else "Tauri build configuration or Cargo manifest is incomplete.",
            {
                "error": tauri_config_error,
                "frontend_dist": tauri_build.get("frontendDist"),
                "before_build_command": tauri_build.get("beforeBuildCommand"),
                "bundle_active": tauri_config_data.get("bundle", {}).get("active"),
            },
        )
    )
    if not tauri_config_ok:
        failed_reasons.append("Tauri build configuration is incomplete.")

    package: dict[str, Any] = {}
    package_error = ""
    if package_path.exists():
        try:
            package = json.loads(package_path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            package_error = str(exc)
    package_ok = bool(package) and "build" in package.get("scripts", {}) and "tauri" in package.get("scripts", {})
    checks.append(
        ReadinessCheck(
            "frontend_package_scripts",
            "OK" if package_ok else "FAILED",
            "Frontend build and Tauri npm scripts are configured." if package_ok else "package.json is invalid or required scripts are missing.",
            {"error": package_error, "scripts": package.get("scripts", {})},
        )
    )
    if not package_ok:
        failed_reasons.append("Frontend package scripts are incomplete.")

    node_ok, node_version, node_path = _command_version("node", "--version")
    npm_ok, npm_version, npm_path = _command_version("npm", "--version")
    for name, ok, version, path in [
        ("node", node_ok, node_version, node_path),
        ("npm", npm_ok, npm_version, npm_path),
    ]:
        checks.append(
            ReadinessCheck(
                name,
                "OK" if ok else "FAILED",
                f"{name} is available." if ok else f"{name} is required for the frontend build.",
                {"version": version, "path": path},
            )
        )
        if not ok:
            failed_reasons.append(f"{name} is unavailable.")

    rust_ok, rust_version, rust_path = _command_version("rustc", "--version")
    cargo_ok, cargo_version, cargo_path = _command_version("cargo", "--version")
    for name, ok, version, path in [
        ("rustc", rust_ok, rust_version, rust_path),
        ("cargo", cargo_ok, cargo_version, cargo_path),
    ]:
        checks.append(
            ReadinessCheck(
                name,
                "OK" if ok else "PARTIAL",
                f"{name} is available." if ok else f"{name} is missing; native build cannot run.",
                {"version": version, "path": path},
            )
        )
        if not ok:
            missing_native.append(name)
    if not rust_ok or not cargo_ok:
        next_steps.append(NEXT_STEPS["rust"])

    tauri_cli_ok = False
    tauri_cli_version = ""
    if npm_ok and package_ok:
        cli_result = run_process([npm_path or "npm", "run", "tauri", "--", "--version"], cwd=frontend, timeout=45)
        tauri_cli_ok = cli_result.returncode == 0
        tauri_cli_version = (cli_result.stdout or cli_result.stderr).strip()
    checks.append(
        ReadinessCheck(
            "tauri_cli",
            "OK" if tauri_cli_ok else "PARTIAL",
            "Tauri CLI is available through the npm script." if tauri_cli_ok else "Tauri CLI is not currently runnable through npm.",
            {"version": tauri_cli_version},
        )
    )
    if not tauri_cli_ok:
        missing_native.append("tauri_cli")
        next_steps.append(NEXT_STEPS["npm_dependencies"])

    info_ok, info_text, info_error = _tauri_info(frontend, npm_path if npm_ok and package_ok else None)
    webview2_lines = [line.strip() for line in info_text.splitlines() if "WebView2:" in line]
    webview2_ok = info_ok and any(
        "not installed" not in line.lower() and "not detected" not in line.lower()
        for line in webview2_lines
    )
    msvc_ok = bool(shutil.which("cl")) or (
        info_ok
        and "Couldn't detect any Visual Studio or VS Build Tools instance with MSVC and SDK components" not in info_text
        and ("Visual Studio" in info_text or "MSVC" in info_text)
    )
    sdk_versions = _windows_sdk_versions()
    sdk_ok = bool(sdk_versions) or msvc_ok

    for name, ok, message, details, step_key in [
        (
            "webview2",
            webview2_ok,
            "WebView2 Runtime was detected by Tauri." if webview2_ok else "WebView2 Runtime was not detected by Tauri.",
            {"tauri_info_available": info_ok, "detected_lines": webview2_lines},
            "webview2",
        ),
        (
            "msvc_build_tools",
            msvc_ok,
            "MSVC Build Tools were detected." if msvc_ok else "MSVC Build Tools were not detected.",
            {"cl_path": shutil.which("cl"), "tauri_info_available": info_ok},
            "msvc",
        ),
        (
            "windows_sdk",
            sdk_ok,
            "Windows SDK was detected." if sdk_ok else "Windows SDK was not detected.",
            {"versions": sdk_versions, "tauri_info_available": info_ok},
            "windows_sdk",
        ),
    ]:
        checks.append(ReadinessCheck(name, "OK" if ok else "PARTIAL", message, details))
        if not ok:
            missing_native.append(name)
            next_steps.append(NEXT_STEPS[step_key])

    gitignore_path = root / ".gitignore"
    gitignore = gitignore_path.read_text(encoding="utf-8", errors="replace") if gitignore_path.exists() else ""
    ignored_ok = all(path + "/" in gitignore for path in ARTIFACT_PATHS)
    git_code, tracked_artifacts, git_error = _git_lines(root, "ls-files", "--", *ARTIFACT_PATHS)
    artifacts_ok = git_code == 0 and not tracked_artifacts
    checks.extend(
        [
            ReadinessCheck(
                "build_artifacts_ignored",
                "OK" if ignored_ok else "FAILED",
                "Native and web build artifacts are ignored." if ignored_ok else "Some build artifacts are not ignored.",
                {"paths": ARTIFACT_PATHS},
            ),
            ReadinessCheck(
                "build_artifacts_not_tracked",
                "OK" if artifacts_ok else "FAILED",
                "No build artifacts are tracked." if artifacts_ok else "Tracked build artifacts or Git inspection failure detected.",
                {"tracked": tracked_artifacts, "git_error": git_error},
            ),
        ]
    )
    if not ignored_ok or not artifacts_ok:
        failed_reasons.append("Build artifact protection is incomplete.")

    unique_next_steps = list(dict.fromkeys(next_steps))
    if failed_reasons:
        readiness_status = "FAILED"
    elif missing_native:
        readiness_status = "PARTIAL"
    else:
        readiness_status = "OK"

    native_build_status = "OK" if native_executable.exists() and native_executable.stat().st_size > 0 else "NOT_RUN"
    checks.append(
        ReadinessCheck(
            "native_executable",
            native_build_status,
            "A non-empty native release executable exists." if native_build_status == "OK" else "No native release executable was verified.",
            {
                "path": str(native_executable),
                "size_bytes": native_executable.stat().st_size if native_executable.exists() else 0,
            },
        )
    )

    return {
        "overall_status": readiness_status,
        "native_build_status": native_build_status,
        "native_build_attempted": False,
        "message": (
            "Native build readiness is complete; run npm run tauri build explicitly."
            if readiness_status == "OK"
            else "Frontend structure is usable, but the native Windows toolchain is incomplete."
            if readiness_status == "PARTIAL"
            else "Native readiness has project/configuration failures."
        ),
        "missing_native_requirements": sorted(set(missing_native)),
        "failed_reasons": failed_reasons,
        "next_steps": unique_next_steps,
        "tauri_info": {"available": info_ok, "error": info_error, "output": info_text},
        "checks": [check.to_dict() for check in checks],
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Check native Windows Tauri build readiness without installing or building.")
    parser.add_argument("--root", default=".", help="Project root.")
    parser.add_argument("--json", action="store_true", help="Print JSON output.")
    args = parser.parse_args()
    report = run_tauri_native_readiness_checks(Path(args.root).resolve())
    if args.json:
        print(json.dumps(report, indent=2, ensure_ascii=True))
    else:
        print(
            f"A.R.I.S. Tauri native readiness: {report['overall_status']} "
            f"(native build: {report['native_build_status']})"
        )
        for check in report["checks"]:
            print(f"[{check['status']}] {check['name']}: {check['message']}")
        if report["next_steps"]:
            print("Next steps:")
            for step in report["next_steps"]:
                print(f"- {step}")
    return 1 if report["overall_status"] == "FAILED" else 0


if __name__ == "__main__":
    raise SystemExit(main())
