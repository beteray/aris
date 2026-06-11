from __future__ import annotations

import argparse
import importlib
import json
import os
import sys
import tempfile
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any
from unittest.mock import patch

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from jarvis.backend.orchestrator import create_runtime
from jarvis.gui.chat_worker import ChatRequestWorker


os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")


@dataclass(frozen=True)
class Check:
    name: str
    passed: bool
    details: dict[str, Any]

    def to_dict(self) -> dict[str, Any]:
        return {"name": self.name, "status": "PASS" if self.passed else "FAIL", "details": self.details}


def run_responsiveness_checks(root: Path) -> list[Check]:
    with tempfile.TemporaryDirectory(prefix="aris-responsive-") as directory:
        runtime = create_runtime(Path(directory))

        def fail_llm(*_args: Any, **_kwargs: Any) -> Any:
            raise AssertionError("Heavy LLM called by fast path.")

        runtime.ollama.generate = fail_llm  # type: ignore[method-assign]
        fast_started = time.perf_counter()
        fast_results = [
            runtime.handle_user_input(command)
            for command in ["witam", "siema", "hej", "cześć", "stop", "anuluj", "dzięki"]
        ]
        fast_ms = round((time.perf_counter() - fast_started) * 1000, 3)
        runtime.broker.clear_emergency_stop()

        runtime.ollama.is_running = lambda: (_ for _ in ()).throw(AssertionError("status performed network work"))  # type: ignore[method-assign]
        cached_started = time.perf_counter()
        cached_status = runtime.model_runtime.status()
        cached_ms = round((time.perf_counter() - cached_started) * 1000, 3)

        runtime.model_runtime._ollama_executable = None
        runtime.ollama.is_running = lambda: False  # type: ignore[method-assign]
        start_started = time.perf_counter()
        scheduled = runtime.model_runtime.start_background(force=True)
        schedule_ms = round((time.perf_counter() - start_started) * 1000, 3)
        runtime.model_runtime.wait_for_idle(2)
        missing_status = runtime.model_runtime.status()

        startup_runtime = create_runtime(Path(directory) / "startup")
        startup_runtime.model_runtime._ollama_executable = "ollama"
        startup_runtime.ollama.is_running = lambda: False  # type: ignore[method-assign]
        with patch("jarvis.ai.model_runtime.subprocess.Popen") as popen, patch("jarvis.ai.model_runtime.time.sleep"):
            startup_started = time.perf_counter()
            startup_runtime.model_runtime.start_background(force=True)
            startup_schedule_ms = round((time.perf_counter() - startup_started) * 1000, 3)
            startup_runtime.model_runtime.wait_for_idle(2)
        startup_status = startup_runtime.model_runtime.status()

        worker_runtime = create_runtime(Path(directory) / "worker")
        request_id = worker_runtime.runtime_activity.begin("witam", "checker")
        worker = ChatRequestWorker(worker_runtime, request_id, "witam")
        worker_results: list[dict[str, Any]] = []
        worker.signals.result.connect(lambda _request_id, result: worker_results.append(result))
        worker.run()

        not_configured_runtime = create_runtime(Path(directory) / "not-configured-worker")
        not_configured_runtime.handle_user_input = lambda *_args, **_kwargs: {  # type: ignore[method-assign]
            "status": "NOT_CONFIGURED",
            "message": "Model is unavailable.",
            "details": {"fast_path": False, "llm_called": False},
        }
        not_configured_id = not_configured_runtime.runtime_activity.begin("chat", "checker")
        not_configured_worker = ChatRequestWorker(not_configured_runtime, not_configured_id, "chat")
        not_configured_results: list[dict[str, Any]] = []
        not_configured_worker.signals.result.connect(lambda _request_id, result: not_configured_results.append(result))
        not_configured_worker.run()

        failed_runtime = create_runtime(Path(directory) / "failed-worker")
        failed_runtime.handle_user_input = lambda *_args, **_kwargs: (_ for _ in ()).throw(RuntimeError("worker failure"))  # type: ignore[method-assign]
        failed_id = failed_runtime.runtime_activity.begin("chat", "checker")
        failed_worker = ChatRequestWorker(failed_runtime, failed_id, "chat")
        worker_errors: list[str] = []
        failed_worker.signals.error.connect(lambda _request_id, error: worker_errors.append(error))
        failed_worker.run()

        cancel_id = worker_runtime.runtime_activity.begin("długie pytanie", "checker")
        cancelled_worker = ChatRequestWorker(worker_runtime, cancel_id, "witam")
        cancelled_results: list[dict[str, Any]] = []
        cancelled_worker.signals.result.connect(lambda _request_id, result: cancelled_results.append(result))
        cancelled_worker.cancel()
        cancelled_worker.run()
        cancel_status = worker_runtime.runtime_activity.status()

        from PySide6.QtWidgets import QApplication

        from jarvis.gui.main_window import MainWindow

        application = QApplication.instance() or QApplication([])
        gui_runtime = create_runtime(Path(directory) / "gui-dispatch")
        gui_runtime.handle_user_input = lambda *_args, **_kwargs: (time.sleep(0.25) or {  # type: ignore[method-assign]
            "status": "OK",
            "message": "done",
            "details": {"fast_path": False, "llm_called": False},
        })
        window = MainWindow(gui_runtime)
        window.chat_input.setText("slow test")
        dispatch_started = time.perf_counter()
        window.send_chat()
        dispatch_ms = round((time.perf_counter() - dispatch_started) * 1000, 3)
        active_immediately = window.active_chat_request_id is not None
        deadline = time.time() + 3
        while window.active_chat_request_id is not None and time.time() < deadline:
            application.processEvents()
            time.sleep(0.01)
        gui_completed = window.active_chat_request_id is None
        send_enabled = window.chat_send_button.isEnabled()
        window.close()

        capabilities = {item.capability_id for item in runtime.aris_core().capabilities.list()}
        required_capabilities = {
            "model.status",
            "model.warmup",
            "model.start_ollama",
            "gui.status",
            "gui.active_request",
            "gui.cancel_request",
        }
        main_source = (root / "jarvis" / "gui" / "main_window.py").read_text(encoding="utf-8")
        app_source = (root / "jarvis" / "app" / "main.py").read_text(encoding="utf-8")
        server_source = (root / "jarvis" / "backend" / "server.py").read_text(encoding="utf-8")
        imports: list[str] = []
        import_error = ""
        for module in ["jarvis.backend.server", "jarvis.app.main"]:
            try:
                importlib.import_module(module)
                imports.append(module)
            except Exception as exc:
                import_error = f"{module}: {exc}"
                break

        return [
            Check(
                "gui_branding_and_thread_pool",
                "A.R.I.S. — Adaptive Reasoning & Integrated System" in main_source
                and "QThreadPool" in main_source
                and "thread_pool.start(worker)" in main_source
                and "A.R.I.S. — Adaptive Reasoning & Integrated System" in app_source,
                {},
            ),
            Check(
                "gui_send_dispatch_nonblocking",
                dispatch_ms < 100 and active_immediately and gui_completed and send_enabled,
                {
                    "dispatch_ms": dispatch_ms,
                    "active_immediately": active_immediately,
                    "completed": gui_completed,
                    "send_enabled_after_completion": send_enabled,
                },
            ),
            Check(
                "fast_path_no_llm",
                all(item["details"].get("llm_called") is False for item in fast_results) and fast_ms < 1000,
                {"elapsed_ms": fast_ms, "results": fast_results},
            ),
            Check(
                "model_status_cached_nonblocking",
                cached_ms < 100 and cached_status["blocks_gui"] is False,
                {"elapsed_ms": cached_ms, "status": cached_status},
            ),
            Check(
                "missing_ollama_honest_nonblocking",
                schedule_ms < 100
                and scheduled["background"] is True
                and scheduled["blocks_gui"] is False
                and missing_status["state"] == "NOT_CONFIGURED"
                and missing_status["ollama_server"]["status"] == "NOT_CONFIGURED",
                {"schedule_ms": schedule_ms, "status": missing_status},
            ),
            Check(
                "ollama_startup_timeout_bounded",
                startup_schedule_ms < 100
                and popen.called
                and startup_status["state"] == "ERROR"
                and "within 6 seconds" in startup_status["last_error"],
                {"schedule_ms": startup_schedule_ms, "status": startup_status},
            ),
            Check(
                "chat_worker_result_pipeline",
                bool(worker_results)
                and worker_results[0]["status"] == "OK"
                and bool(not_configured_results)
                and not_configured_results[0]["status"] == "NOT_CONFIGURED"
                and worker_errors == ["worker failure"]
                and worker_runtime.runtime_activity.status()["active_request"] is None,
                {
                    "ok_results": worker_results,
                    "not_configured_results": not_configured_results,
                    "errors": worker_errors,
                },
            ),
            Check(
                "cancel_ignores_late_result",
                not cancelled_results
                and cancel_status["last_request"]["state"] == "cancelled"
                and cancel_status["last_request"]["late_result_ignored"] is True,
                {"activity": cancel_status},
            ),
            Check("responsiveness_capabilities", required_capabilities <= capabilities, {"registered": sorted(required_capabilities & capabilities)}),
            Check(
                "api_confirmation_still_safe",
                "confirmed=False" in server_source and "confirmation_kind=None" in server_source,
                {},
            ),
            Check("backend_and_gui_imports", not import_error, {"imported": imports, "error": import_error}),
        ]


def main() -> int:
    parser = argparse.ArgumentParser(description="Check A.R.I.S. GUI responsiveness and Ollama background runtime.")
    parser.add_argument("--root", default=".")
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args()
    checks = run_responsiveness_checks(Path(args.root).resolve())
    failures = [check for check in checks if not check.passed]
    payload = {
        "overall_status": "PASS" if not failures else "FAIL",
        "passed": len(checks) - len(failures),
        "total": len(checks),
        "checks": [check.to_dict() for check in checks],
    }
    if args.json:
        print(json.dumps(payload, indent=2, ensure_ascii=False))
    else:
        print(f"A.R.I.S. responsiveness Phase 2.4: {payload['overall_status']} ({payload['passed']}/{payload['total']})")
        for check in checks:
            print(f"[{'PASS' if check.passed else 'FAIL'}] {check.name}")
    return 1 if failures else 0


if __name__ == "__main__":
    raise SystemExit(main())
