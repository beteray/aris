from __future__ import annotations

import base64
import ctypes
import os
import platform
from ctypes import wintypes
from pathlib import Path


class _DataBlob(ctypes.Structure):
    _fields_ = [("cbData", wintypes.DWORD), ("pbData", ctypes.POINTER(ctypes.c_byte))]


class PrivateVault:
    """Small Windows DPAPI-backed secret store with an environment fallback."""

    def __init__(self, encrypted_path: Path, env_name: str = "JARVIS_HOME_ASSISTANT_TOKEN") -> None:
        self.encrypted_path = encrypted_path
        self.env_name = env_name

    def status(self) -> dict[str, object]:
        source = self._source()
        return {
            "configured": source is not None,
            "source": source or "none",
            "plaintext_config": False,
            "storage_available": self._is_windows(),
        }

    def get(self) -> str | None:
        env_value = os.environ.get(self.env_name, "").strip()
        if env_value:
            return env_value
        if not self._is_windows() or not self.encrypted_path.exists():
            return None
        try:
            encrypted = base64.b64decode(self.encrypted_path.read_bytes())
            return self._unprotect(encrypted).decode("utf-8")
        except Exception:
            return None

    def set(self, secret: str) -> None:
        clean = secret.strip()
        if not clean:
            raise ValueError("Token cannot be empty.")
        if not self._is_windows():
            raise RuntimeError(
                f"Secure local storage is unavailable on this platform. Set {self.env_name} for this process."
            )
        encrypted = self._protect(clean.encode("utf-8"))
        self.encrypted_path.parent.mkdir(parents=True, exist_ok=True)
        self.encrypted_path.write_bytes(base64.b64encode(encrypted))

    def clear(self) -> None:
        if self.encrypted_path.exists():
            self.encrypted_path.unlink()

    def _source(self) -> str | None:
        if os.environ.get(self.env_name, "").strip():
            return "environment"
        if self._is_windows() and self.encrypted_path.exists() and self.get():
            return "windows_dpapi"
        return None

    def _is_windows(self) -> bool:
        return platform.system().lower() == "windows"

    def _blob(self, data: bytes) -> tuple[_DataBlob, ctypes.Array[ctypes.c_char]]:
        buffer = ctypes.create_string_buffer(data)
        blob = _DataBlob(len(data), ctypes.cast(buffer, ctypes.POINTER(ctypes.c_byte)))
        return blob, buffer

    def _protect(self, data: bytes) -> bytes:
        in_blob, _buffer = self._blob(data)
        out_blob = _DataBlob()
        crypt32 = ctypes.windll.crypt32  # type: ignore[attr-defined]
        kernel32 = ctypes.windll.kernel32  # type: ignore[attr-defined]
        if not crypt32.CryptProtectData(
            ctypes.byref(in_blob), "Jarvis Home Assistant token", None, None, None, 0, ctypes.byref(out_blob)
        ):
            raise OSError("Windows DPAPI could not protect the token.")
        try:
            return ctypes.string_at(out_blob.pbData, out_blob.cbData)
        finally:
            kernel32.LocalFree(out_blob.pbData)

    def _unprotect(self, data: bytes) -> bytes:
        in_blob, _buffer = self._blob(data)
        out_blob = _DataBlob()
        crypt32 = ctypes.windll.crypt32  # type: ignore[attr-defined]
        kernel32 = ctypes.windll.kernel32  # type: ignore[attr-defined]
        if not crypt32.CryptUnprotectData(
            ctypes.byref(in_blob), None, None, None, None, 0, ctypes.byref(out_blob)
        ):
            raise OSError("Windows DPAPI could not read the token.")
        try:
            return ctypes.string_at(out_blob.pbData, out_blob.cbData)
        finally:
            kernel32.LocalFree(out_blob.pbData)
