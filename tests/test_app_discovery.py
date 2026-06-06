from __future__ import annotations

from pathlib import Path
from concurrent.futures import ThreadPoolExecutor

from jarvis.backend.app_discovery import AppDiscovery, AppRegistry


def test_registry_load_save_alias_and_env_expansion(tmp_path: Path, monkeypatch) -> None:
    app = tmp_path / "Bin" / "Example.exe"
    app.parent.mkdir()
    app.write_bytes(b"fake")
    monkeypatch.setenv("APP_TEST_ROOT", str(tmp_path))
    registry = AppRegistry(tmp_path / "app_registry.json", tmp_path / "app_aliases.json")
    discovery = AppDiscovery(
        registry,
        source_roots={"start_menu": [], "desktop": [], "known_locations": []},
        registry_provider=lambda: [{"name": "Example", "path": r"%APP_TEST_ROOT%\Bin\Example.exe"}],
        uri_provider=lambda: ["example:"],
        process_provider=lambda: [],
    )

    result = discovery.scan()
    registry.set_alias("example", "demo")
    reloaded = AppRegistry(tmp_path / "app_registry.json", tmp_path / "app_aliases.json")

    assert result["after"] >= 1
    assert reloaded.find("demo")[0].display_name == "Example"
    assert reloaded.find("example")[0].launch_methods[0].path == str(app)


def test_start_menu_desktop_registry_and_uri_discovery(tmp_path: Path) -> None:
    start = tmp_path / "Start"
    desktop = tmp_path / "Desktop"
    start.mkdir()
    desktop.mkdir()
    (start / "Alpha.lnk").write_bytes(b"shortcut")
    (desktop / "Beta.url").write_text("[InternetShortcut]", encoding="utf-8")
    gamma = tmp_path / "Gamma.exe"
    gamma.write_bytes(b"fake")
    registry = AppRegistry(tmp_path / "app_registry.json", tmp_path / "app_aliases.json")
    discovery = AppDiscovery(
        registry,
        source_roots={"start_menu": [start], "desktop": [desktop], "known_locations": []},
        registry_provider=lambda: [{"name": "Gamma", "path": str(gamma)}],
        uri_provider=lambda: ["spotify:", "custom-protocol:"],
        process_provider=lambda: [],
    )

    discovery.scan()

    assert registry.find("Alpha")[0].launch_methods[0].type == "start_menu"
    assert registry.find("Beta")[0].launch_methods[0].type == "desktop"
    assert registry.find("Gamma")[0].process_names == ["Gamma.exe"]
    assert registry.find("spotify")[0].launch_methods[0].value == "spotify:"
    assert registry.find("custom protocol")[0].launch_methods[0].value == "custom-protocol:"


def test_discovery_never_scans_outside_supplied_safe_roots(tmp_path: Path) -> None:
    safe = tmp_path / "safe"
    outside = tmp_path / "outside"
    safe.mkdir()
    outside.mkdir()
    (safe / "Safe.exe").write_bytes(b"fake")
    (outside / "Outside.exe").write_bytes(b"fake")
    registry = AppRegistry(tmp_path / "app_registry.json", tmp_path / "app_aliases.json")
    discovery = AppDiscovery(
        registry,
        source_roots={"start_menu": [], "desktop": [], "known_locations": [safe]},
        registry_provider=lambda: [],
        uri_provider=lambda: [],
        process_provider=lambda: [],
    )

    discovery.scan()

    assert registry.find("Safe")
    assert registry.find("Outside") == []


def test_parallel_scans_do_not_corrupt_registry_cache(tmp_path: Path) -> None:
    start = tmp_path / "Start"
    start.mkdir()
    (start / "Concurrent.lnk").write_bytes(b"shortcut")
    registry = AppRegistry(tmp_path / "app_registry.json", tmp_path / "app_aliases.json")
    discovery = AppDiscovery(
        registry,
        source_roots={"start_menu": [start], "desktop": [], "known_locations": []},
        registry_provider=lambda: [],
        uri_provider=lambda: [],
        process_provider=lambda: [],
    )

    with ThreadPoolExecutor(max_workers=2) as executor:
        results = list(executor.map(lambda _: discovery.scan(), range(2)))

    assert all(result["after"] == 1 for result in results)
    assert AppRegistry(tmp_path / "app_registry.json", tmp_path / "app_aliases.json").find("Concurrent")
