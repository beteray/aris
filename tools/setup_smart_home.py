from __future__ import annotations

import getpass
import json
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from jarvis.backend.orchestrator import create_runtime


def _print(value: object) -> None:
    print(json.dumps(value, indent=2, ensure_ascii=False))


def run_menu(root: Path) -> int:
    runtime = create_runtime(root)
    options = {
        "1": "Check Home Assistant connection",
        "2": "Configure URL",
        "3": "Configure token securely",
        "4": "Discover entities",
        "5": "Edit aliases/room",
        "6": "Test light control",
        "7": "Test scene activation",
        "8": "Show safety rules",
        "9": "Disable smart home",
        "0": "Exit",
    }
    while True:
        print("\nJarvis Smart Home Setup")
        for key, label in options.items():
            print(f"{key}. {label}")
        choice = input("Select: ").strip()
        if choice == "0":
            return 0
        if choice == "1":
            _print(runtime.smart_home.status())
        elif choice == "2":
            url = input("Home Assistant URL (for example http://homeassistant.local:8123): ").strip()
            _print(runtime.smart_home.config_store.update(enabled=bool(url), home_assistant_url=url))
        elif choice == "3":
            token = getpass.getpass("Home Assistant long-lived token (input is hidden): ")
            try:
                runtime.smart_home.vault.set(token)
                print("Token stored using Windows DPAPI. It was not written to JSON.")
            except Exception as exc:
                print(f"Secure token storage failed: {exc}")
                print("Alternative for this process: set JARVIS_HOME_ASSISTANT_TOKEN.")
        elif choice == "4":
            _print(runtime.smart_home.discover_entities())
        elif choice == "5":
            entity_id = input("Entity id: ").strip()
            aliases = [item.strip() for item in input("Aliases, comma separated: ").split(",") if item.strip()]
            room = input("Room: ").strip()
            try:
                _print(runtime.smart_home.entities.set_aliases(entity_id, aliases, room).to_dict())
            except ValueError as exc:
                print(exc)
        elif choice == "6":
            entity_id = input("Light entity id: ").strip()
            action = input("Action [on/off]: ").strip().lower()
            if input("Execute real light action through Action Broker? Type YES: ").strip() != "YES":
                print("Cancelled.")
                continue
            runtime.set_mode("ASSIST")
            tool = "smart_home.turn_on_light" if action == "on" else "smart_home.turn_off_light"
            _print(runtime.broker.execute(tool, args={"entity_id": entity_id}, original_command="smart home setup test").to_dict())
        elif choice == "7":
            scene = input("Home Assistant scene alias or entity: ").strip()
            if input("Execute real scene activation through Action Broker? Type YES: ").strip() != "YES":
                print("Cancelled.")
                continue
            runtime.set_mode("ASSIST")
            _print(runtime.broker.execute("smart_home.activate_scene", args={"scene": scene}, original_command="smart home setup scene test").to_dict())
        elif choice == "8":
            _print(
                {
                    "config": runtime.smart_home.config_store.public_snapshot(),
                    "privacy_mode": runtime.trust_rules.snapshot().get("privacy_mode", True),
                    "rules": [
                        "Locks, alarms, and cameras are disabled by default.",
                        "High-power plugs are disabled by default.",
                        "All actions use Action Broker.",
                        "Privacy Mode protects presence-sensitive reads and blocks camera access.",
                    ],
                }
            )
        elif choice == "9":
            _print(runtime.smart_home.config_store.update(enabled=False))
        else:
            print("Unknown option.")


if __name__ == "__main__":
    raise SystemExit(run_menu(PROJECT_ROOT))
