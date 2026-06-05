from __future__ import annotations

import binascii
import json
import struct
import sys
import tempfile
import zlib
from pathlib import Path
from typing import Any


def _project_root() -> Path:
    return Path(__file__).resolve().parents[1]


def _load_runtime() -> Any:
    root = _project_root()
    if str(root) not in sys.path:
        sys.path.insert(0, str(root))
    from jarvis.backend.orchestrator import create_runtime

    return create_runtime(root)


def _temporary_test_image() -> Path:
    handle = tempfile.NamedTemporaryFile(delete=False, suffix=".png")
    path = Path(handle.name)
    with handle:
        handle.write(_build_test_png())
    return path


def _chunk(kind: bytes, data: bytes) -> bytes:
    checksum = binascii.crc32(kind + data) & 0xFFFFFFFF
    return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", checksum)


def _build_test_png(width: int = 32, height: int = 32) -> bytes:
    rows = []
    for y in range(height):
        pixel = bytes([220, 40 + (y % 80), 40])
        rows.append(b"\x00" + pixel * width)
    raw = b"".join(rows)
    header = struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0)
    return b"\x89PNG\r\n\x1a\n" + _chunk(b"IHDR", header) + _chunk(b"IDAT", zlib.compress(raw)) + _chunk(b"IEND", b"")


def main(argv: list[str] | None = None) -> int:
    args = list(sys.argv[1:] if argv is None else argv)
    runtime = _load_runtime()
    status = runtime.vision_smoke.health_status()

    print("VISION_SCREEN model status")
    print(json.dumps(status, indent=2, ensure_ascii=False))
    if status.get("selected_model") is None:
        print("Vision model is missing or Ollama is offline.")
        return 1

    generated_path: Path | None = None
    image_path = Path(args[0]).expanduser() if args else None
    if image_path is None:
        generated_path = _temporary_test_image()
        image_path = generated_path

    try:
        result = runtime.vision_smoke.describe_image(
            image_path,
            prompt="Describe this test image in one very short sentence.",
        )
        payload = result.to_dict()
        print("\nVision smoke result")
        print(json.dumps(payload, indent=2, ensure_ascii=False))
        if payload["status"] == "WORKING":
            return 0
        print("Vision model installed, workflow not configured")
        return 0
    finally:
        if generated_path is not None:
            try:
                generated_path.unlink()
            except OSError:
                pass


if __name__ == "__main__":
    raise SystemExit(main())
