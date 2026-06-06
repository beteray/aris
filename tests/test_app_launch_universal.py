from __future__ import annotations

from pathlib import Path

from jarvis.backend.app_discovery import AppDiscovery, AppEntry, AppRegistry, LaunchMethod
from jarvis.backend.orchestrator import create_runtime


def _entry(name: str, path: Path, alias: str | None = None) -> AppEntry:
    return AppEntry(
        app_id=name.casefold(),
        display_name=name,
        aliases=[alias or name],
        launch_methods=[LaunchMethod(type="path", path=str(path), confidence=1.0)],
        process_names=[path.name],
        user_approved=True,
        source="taught",
    )


def test_launch_verified_unverified_not_found_and_failure_updates(tmp_path: Path) -> None:
    app = tmp_path / "Alpha.exe"
    app.write_bytes(b"fake")
    processes: list[dict[str, object]] = []
    registry = AppRegistry(tmp_path / "app_registry.json", tmp_path / "app_aliases.json")
    registry.upsert(_entry("Alpha", app))
    discovery = AppDiscovery(
        registry,
        source_roots={"start_menu": [], "desktop": [], "known_locations": []},
        registry_provider=lambda: [],
        uri_provider=lambda: [],
        process_provider=lambda: processes,
        launcher=lambda _method: processes.append({"pid": 1, "name": "Alpha.exe", "exe": str(app)}),
    )
    verified = discovery.launch("Alpha", verify_timeout=0)
    assert verified["status"] == "VERIFIED"
    assert registry.find("Alpha")[0].last_successful_launch_method is not None

    processes.clear()
    discovery.launcher = lambda _method: None
    unverified = discovery.launch("Alpha", verify_timeout=0)
    assert unverified["status"] == "LAUNCHED_UNVERIFIED"

    assert discovery.launch("Missing", verify_timeout=0)["status"] == "NOT_FOUND"
    discovery.launcher = lambda _method: (_ for _ in ()).throw(OSError("boom"))
    failed = discovery.launch("Alpha", verify_timeout=0)
    assert failed["status"] == "FAILED"
    assert registry.find("Alpha")[0].launch_fail_count == 1


def test_ambiguous_and_unapproved_taught_path_are_honest(tmp_path: Path) -> None:
    registry = AppRegistry(tmp_path / "app_registry.json", tmp_path / "app_aliases.json")
    one = tmp_path / "One.exe"
    two = tmp_path / "Two.exe"
    one.write_bytes(b"fake")
    two.write_bytes(b"fake")
    registry.upsert(_entry("Photo One", one, "photo"))
    registry.upsert(_entry("Photo Two", two, "photo"))
    blocked = AppEntry(
        app_id="blocked",
        display_name="Blocked",
        aliases=["blocked"],
        launch_methods=[LaunchMethod(type="path", path=str(one))],
        process_names=["One.exe"],
        user_approved=False,
        source="taught",
    )
    registry.upsert(blocked)
    discovery = AppDiscovery(registry, source_roots={"start_menu": [], "desktop": [], "known_locations": []}, registry_provider=lambda: [], uri_provider=lambda: [], process_provider=lambda: [])

    assert discovery.launch("photo", verify_timeout=0)["status"] == "AMBIGUOUS"
    assert discovery.launch("blocked", verify_timeout=0)["status"] == "BLOCKED"


def test_multi_app_command_reports_mixed_results_without_fake_success(tmp_path: Path) -> None:
    runtime = create_runtime(tmp_path)
    alpha = tmp_path / "Alpha.exe"
    beta = tmp_path / "Beta.exe"
    alpha.write_bytes(b"fake")
    beta.write_bytes(b"fake")
    processes: list[dict[str, object]] = []
    registry = AppRegistry(tmp_path / "data" / "app_registry.json", tmp_path / "data" / "app_aliases.json")
    registry.upsert(_entry("Alpha", alpha))
    registry.upsert(_entry("Beta", beta))

    def launch(method: LaunchMethod) -> None:
        if Path(method.path).name == "Alpha.exe":
            processes.append({"pid": 1, "name": "Alpha.exe", "exe": str(alpha)})

    discovery = AppDiscovery(registry, source_roots={"start_menu": [], "desktop": [], "known_locations": []}, registry_provider=lambda: [], uri_provider=lambda: [], process_provider=lambda: processes, launcher=launch)
    runtime.app_discovery = discovery
    runtime.broker.context.app_discovery = discovery
    runtime.set_mode("ASSIST")

    result = runtime.handle_chat("odpal Alpha i Beta")

    assert len(result["items"]) == 2
    assert "Otworzyłem Alpha" in result["message"]
    assert "Beta" in result["message"] and "nie mogę potwierdzić" in result["message"]
