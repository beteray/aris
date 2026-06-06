from __future__ import annotations

import sys

from jarvis.backend.process_utils import run_process, safe_decode


def test_safe_decode_replaces_undecodable_bytes() -> None:
    decoded = safe_decode(b"valid utf-8 \xe2\x9c\x93 and invalid \x88")
    assert "valid utf-8" in decoded
    assert isinstance(decoded, str)


def test_run_process_preserves_output_and_return_code_with_invalid_bytes() -> None:
    script = (
        "import sys; "
        "sys.stdout.buffer.write(b'out-\\x88'); "
        "sys.stderr.buffer.write(b'err-\\x81'); "
        "raise SystemExit(7)"
    )
    result = run_process([sys.executable, "-c", script], timeout=10)
    assert result.returncode == 7
    assert result.stdout.startswith("out-")
    assert result.stderr.startswith("err-")
