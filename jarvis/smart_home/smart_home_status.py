from __future__ import annotations

from enum import Enum

from jarvis.backend.status import FeatureStatus


class SmartHomeStatus(str, Enum):
    WORKING = "WORKING"
    PARTIAL = "PARTIAL"
    NOT_CONFIGURED = "NOT_CONFIGURED"
    DISABLED = "DISABLED"
    ERROR = "ERROR"
    OFFLINE = "OFFLINE"
    AUTH_FAILED = "AUTH_FAILED"


def to_feature_status(status: SmartHomeStatus) -> FeatureStatus:
    if status == SmartHomeStatus.WORKING:
        return FeatureStatus.WORKING
    if status == SmartHomeStatus.PARTIAL:
        return FeatureStatus.PARTIAL
    if status == SmartHomeStatus.DISABLED:
        return FeatureStatus.DISABLED
    if status == SmartHomeStatus.NOT_CONFIGURED:
        return FeatureStatus.NOT_CONFIGURED
    return FeatureStatus.ERROR
