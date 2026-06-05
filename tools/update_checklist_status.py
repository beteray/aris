from __future__ import annotations

import json
import sys
from pathlib import Path


def main() -> int:
    project_root = Path(__file__).resolve().parents[1]
    if str(project_root) not in sys.path:
        sys.path.insert(0, str(project_root))

    from jarvis.backend.orchestrator import create_runtime

    runtime = create_runtime(project_root)
    report = runtime.health_monitor.run_checks().to_dict()
    print("Jarvis checklist status helper")
    print("This script prints known health statuses only; it does not auto-verify every checklist item.")
    print(f"Health summary: {report['summary']}")
    print(json.dumps(report["checks"], indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
