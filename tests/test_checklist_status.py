from pathlib import Path


def test_checklist_file_and_status_script_exist() -> None:
    root = Path(__file__).resolve().parents[1]
    checklist = root / "docs" / "JARVIS_CAPABILITY_CHECKLIST.md"
    script = root / "tools" / "update_checklist_status.py"

    assert checklist.exists()
    assert script.exists()
    text = checklist.read_text(encoding="utf-8")
    assert "Status Legend" in text
    assert "Daily-drive readiness: NOT READY" in text
