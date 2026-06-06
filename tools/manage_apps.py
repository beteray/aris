from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from jarvis.backend.orchestrator import create_runtime


def main() -> int:
    parser = argparse.ArgumentParser(description="Manage Jarvis universal Windows application registry.")
    parser.add_argument("--root", default=".")
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("list")
    sub.add_parser("learned")
    sub.add_parser("rescan")
    show = sub.add_parser("show")
    show.add_argument("app")
    add = sub.add_parser("add-path")
    add.add_argument("path")
    add.add_argument("--name", default="")
    add.add_argument("--alias", action="append", default=[])
    alias = sub.add_parser("add-alias")
    alias.add_argument("app_id")
    alias.add_argument("alias")
    remove = sub.add_parser("remove")
    remove.add_argument("app_id")
    launch = sub.add_parser("test-launch")
    launch.add_argument("app")
    args = parser.parse_args()
    runtime = create_runtime(Path(args.root).resolve())

    if args.command == "list":
        payload = [entry.to_dict() for entry in runtime.app_discovery.list_apps()]
    elif args.command == "learned":
        payload = [entry.to_dict() for entry in runtime.app_discovery.list_apps() if entry.source == "taught"]
    elif args.command == "rescan":
        payload = runtime.app_discovery.scan()
    elif args.command == "show":
        payload = [entry.to_dict() for entry in runtime.app_discovery.resolve(args.app, rescan=False)]
    elif args.command == "add-path":
        payload = runtime.app_learning.teach_path(args.path, name=args.name, aliases=args.alias, user_approved=True).to_dict()
    elif args.command == "add-alias":
        payload = runtime.app_learning.add_alias(args.app_id, args.alias).to_dict()
    elif args.command == "remove":
        payload = {"removed": runtime.app_discovery.registry.remove(args.app_id), "app_id": args.app_id}
    else:
        runtime.set_mode("ASSIST")
        payload = runtime.broker.execute("app.launch", args={"app": args.app}, original_command="manage_apps test-launch").to_dict()
    print(json.dumps(payload, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
