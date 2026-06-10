from __future__ import annotations

import ipaddress
import os
from dataclasses import dataclass


API_TOKEN_ENV = "ARIS_API_TOKEN"
BIND_HOST_ENV = "ARIS_BIND_HOST"


def is_loopback_host(host: str) -> bool:
    clean = host.strip().casefold()
    if clean == "localhost":
        return True
    try:
        return ipaddress.ip_address(clean).is_loopback
    except ValueError:
        return False


@dataclass(frozen=True)
class BindSafety:
    allowed: bool
    status: str
    message: str
    token_required: bool


def evaluate_bind_safety(host: str, token: str | None = None) -> BindSafety:
    if is_loopback_host(host):
        return BindSafety(True, "OK", "Backend is bound to localhost only.", False)
    configured_token = (token if token is not None else os.environ.get(API_TOKEN_ENV, "")).strip()
    if not configured_token:
        return BindSafety(
            False,
            "UNSAFE_CONFIG",
            f"Public bind '{host}' is blocked because {API_TOKEN_ENV} is not configured.",
            True,
        )
    return BindSafety(
        True,
        "PARTIAL",
        "Non-localhost bind uses minimal API-token protection; a secure tunnel is still recommended.",
        True,
    )

