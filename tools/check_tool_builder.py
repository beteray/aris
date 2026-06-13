import os
import sys
from pathlib import Path

# Add project root to path
PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

def check_file_exists(path: str) -> bool:
    exists = os.path.exists(path)
    if exists:
        print(f"[OK] {path} exists.")
    else:
        print(f"[FAIL] {path} is missing.")
    return exists

def run_checks():
    print("=== Tool Builder Safety & Architecture Checks ===")

    files_to_check = [
        "docs/TOOL_BUILDER.md",
        "jarvis/core/tool_builder.py",
        "tests/test_tool_builder.py",
    ]

    all_ok = True
    for f in files_to_check:
        if not check_file_exists(f):
            all_ok = False

    try:
        from jarvis.core.tool_builder import ToolBuilder, ToolBuildPlan, ToolManifest, SafetyReview
        print("[OK] Models and ToolBuilder class found.")
    except ImportError as e:
        print(f"[FAIL] Failed to import ToolBuilder models: {e}")
        all_ok = False

    try:
        tb = ToolBuilder()
        from jarvis.core.universal_task import MissingCapabilityRequest
        req = MissingCapabilityRequest(
            step_id="test",
            capability_id_needed="sys.delete",
            description="delete system32"
        )
        plan = tb.build_plan_from_request(req)
        if plan.status.value == "BLOCKED":
            print("[OK] Unsafe request correctly blocked.")
        else:
            print("[FAIL] Unsafe request was NOT blocked.")
            all_ok = False
    except Exception as e:
        print(f"[FAIL] ToolBuilder blocking test failed: {e}")
        all_ok = False

    if all_ok:
        print("=== PASS: Tool Builder Architecture is Safe ===")
        sys.exit(0)
    else:
        print("=== FAIL: Tool Builder checks failed ===")
        sys.exit(1)

if __name__ == "__main__":
    run_checks()
