from __future__ import annotations

import json
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from jarvis.backend.action_types import ToolExecution
from jarvis.backend.config import JarvisConfig
from jarvis.backend.logger import JsonlLogger
from jarvis.backend.status import FeatureStatus, HealthCheck
from jarvis.connectors.android_connector import (
    AndroidAdbConnector,
    AndroidNtfyConnector,
    AndroidSyncthingConnector,
)


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


ANDROID_BRIDGE_IDS = [
    "android_ntfy",
    "android_syncthing",
    "android_kde_connect",
    "android_adb",
    "android_scrcpy",
    "android_localsend",
]


@dataclass
class AndroidQueueItem:
    id: str
    kind: str
    title: str
    content_or_path: str
    created_at: str = field(default_factory=_now)
    status: str = "QUEUED"
    attempts: int = 0
    last_error: str | None = None
    provider: str | None = None

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "AndroidQueueItem":
        return cls(
            id=str(data.get("id") or uuid.uuid4()),
            kind=str(data.get("kind", "text")),
            title=str(data.get("title", "Jarvis")),
            content_or_path=str(data.get("content_or_path", "")),
            created_at=str(data.get("created_at") or _now()),
            status=str(data.get("status", "QUEUED")),
            attempts=int(data.get("attempts", 0)),
            last_error=data.get("last_error") if data.get("last_error") is not None else None,
            provider=data.get("provider") if data.get("provider") is not None else None,
        )

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "kind": self.kind,
            "title": self.title,
            "content_or_path": self.content_or_path,
            "created_at": self.created_at,
            "status": self.status,
            "attempts": self.attempts,
            "last_error": self.last_error,
            "provider": self.provider,
        }


class AndroidBridge:
    def __init__(self, config: JarvisConfig, logger: JsonlLogger | None = None) -> None:
        self.config = config
        self.logger = logger
        self.queue_path = config.data_dir / "android_queue.json"
        self.queue_path.parent.mkdir(parents=True, exist_ok=True)
        if not self.queue_path.exists():
            self._save([])

    def status(self, connectors: Any) -> dict[str, Any]:
        checks: list[HealthCheck] = []
        for connector_id in ANDROID_BRIDGE_IDS:
            connector = connectors.get(connector_id)
            if connector is None:
                continue
            checks.append(connector.health_check())
        working = sum(1 for check in checks if check.status == FeatureStatus.WORKING)
        return {
            "summary": f"{working}/{len(checks)} Android bridges working",
            "working_count": working,
            "total_count": len(checks),
            "checks": [check.to_dict() for check in checks],
            "queue": self.queue_summary(),
        }

    def health_check(self, connectors: Any) -> HealthCheck:
        report = self.status(connectors)
        statuses = [str(check.get("status", "")) for check in report["checks"]]
        if report["working_count"]:
            status = FeatureStatus.WORKING
        elif any(item == FeatureStatus.ERROR.value for item in statuses):
            status = FeatureStatus.ERROR
        elif any(item == FeatureStatus.PARTIAL.value for item in statuses):
            status = FeatureStatus.PARTIAL
        else:
            status = FeatureStatus.NOT_CONFIGURED
        return HealthCheck(
            name="android_bridge",
            status=status,
            message=f"Android bridge status is available. {report['summary']}.",
            details=report,
        )

    def queue_summary(self) -> dict[str, Any]:
        items = self.load_queue()
        queued = [
            item
            for item in items
            if item.status == "FAILED" or (item.status == "QUEUED" and not item.provider)
        ]
        return {
            "path": str(self.queue_path),
            "count": len(items),
            "pending_count": len(queued),
            "items": [item.to_dict() for item in items],
        }

    def load_queue(self) -> list[AndroidQueueItem]:
        try:
            data = json.loads(self.queue_path.read_text(encoding="utf-8") or "[]")
        except (OSError, json.JSONDecodeError):
            data = []
        if not isinstance(data, list):
            data = []
        return [AndroidQueueItem.from_dict(item) for item in data if isinstance(item, dict)]

    def enqueue(self, kind: str, title: str, content_or_path: str, provider: str | None = None, error: str | None = None) -> AndroidQueueItem:
        item = AndroidQueueItem(
            id=str(uuid.uuid4()),
            kind=kind,
            title=title.strip() or "Jarvis",
            content_or_path=content_or_path,
            provider=provider,
            last_error=error,
        )
        items = self.load_queue()
        items.append(item)
        self._save(items)
        if self.logger is not None:
            self.logger.action({"event": "android_queued", "item": item.to_dict()})
        return item

    def send_text(self, title: str, message: str, connectors: Any, enqueue_on_failure: bool = True) -> ToolExecution:
        attempts: list[dict[str, Any]] = []
        ntfy = connectors.get("android_ntfy")
        if isinstance(ntfy, AndroidNtfyConnector) and ntfy.health_check().status != FeatureStatus.NOT_CONFIGURED:
            try:
                result = ntfy.send_notification(title=title, message=message)
                return ToolExecution.success(
                    "Text sent to Android through ntfy.",
                    data={"provider": "ntfy", "delivery_status": "DELIVERED", **result},
                    verification={"verified": bool(result.get("verified"))},
                )
            except Exception as exc:
                attempts.append({"provider": "ntfy", "error": str(exc)})

        syncthing = connectors.get("android_syncthing")
        if isinstance(syncthing, AndroidSyncthingConnector) and syncthing.health_check().status == FeatureStatus.WORKING:
            try:
                result = syncthing.send_text(title=title, text=message)
                return ToolExecution.success(
                    "Text queued for Android through Syncthing.",
                    data={"delivery_status": "QUEUED", **result},
                    verification={
                        "verified": bool(result.get("verified")),
                        "path_exists": Path(str(result.get("path", ""))).exists(),
                    },
                )
            except Exception as exc:
                attempts.append({"provider": "syncthing", "error": str(exc)})

        if not enqueue_on_failure:
            data = {"delivery_status": "FAILED" if attempts else "NOT_CONFIGURED", "attempts": attempts}
            if attempts:
                return ToolExecution.error("Android delivery retry failed through configured bridge.", data=data)
            return ToolExecution.not_configured("No Android text delivery bridge is configured.", data=data)
        queued = self.enqueue("text", title, message, error=json.dumps(attempts, ensure_ascii=False) if attempts else None)
        data = {
            "delivery_status": "FAILED" if attempts else "NOT_CONFIGURED",
            "queue_status": queued.status,
            "queued_id": queued.id,
            "attempts": attempts,
        }
        if attempts:
            return ToolExecution.error(
                "Android delivery failed through configured bridge; item queued for retry.",
                data=data,
            )
        return ToolExecution.not_configured(
            "No Android text delivery bridge is configured. Item queued until a bridge is configured.",
            data=data,
        )

    def send_file(
        self,
        source: Path,
        connectors: Any,
        remote_path: str | None = None,
        enqueue_on_failure: bool = True,
    ) -> ToolExecution:
        attempts: list[dict[str, Any]] = []
        syncthing = connectors.get("android_syncthing")
        if isinstance(syncthing, AndroidSyncthingConnector) and syncthing.health_check().status == FeatureStatus.WORKING:
            try:
                result = syncthing.send_file(source=source)
                return ToolExecution.success(
                    "File queued for Android through Syncthing.",
                    data={"delivery_status": "QUEUED", **result},
                    verification={
                        "verified": bool(result.get("verified")),
                        "path_exists": Path(str(result.get("path", ""))).exists(),
                    },
                )
            except Exception as exc:
                attempts.append({"provider": "syncthing", "error": str(exc)})

        adb = connectors.get("android_adb")
        if isinstance(adb, AndroidAdbConnector) and adb.health_check().status == FeatureStatus.WORKING:
            try:
                result = adb.push_file(source=source, remote_path=remote_path)
                return ToolExecution.success(
                    "File pushed to Android through ADB.",
                    data={"provider": "adb", "delivery_status": "DELIVERED", **result},
                    verification={"verified": bool(result.get("verified"))},
                )
            except Exception as exc:
                attempts.append({"provider": "adb", "error": str(exc)})

        if not enqueue_on_failure:
            data = {"delivery_status": "FAILED" if attempts else "NOT_CONFIGURED", "attempts": attempts}
            if attempts:
                return ToolExecution.error("Android file delivery retry failed through configured bridge.", data=data)
            return ToolExecution.not_configured("No Android file delivery bridge is configured.", data=data)
        queued = self.enqueue("file", "Jarvis file", str(source), error=json.dumps(attempts, ensure_ascii=False) if attempts else None)
        data = {
            "delivery_status": "FAILED" if attempts else "NOT_CONFIGURED",
            "queue_status": queued.status,
            "queued_id": queued.id,
            "attempts": attempts,
        }
        if attempts:
            return ToolExecution.error(
                "Android file delivery failed through configured bridge; item queued for retry.",
                data=data,
            )
        return ToolExecution.not_configured(
            "No Android file delivery bridge is configured. Item queued until a bridge is configured.",
            data=data,
        )

    def retry_queue(self, connectors: Any) -> ToolExecution:
        items = self.load_queue()
        retried: list[dict[str, Any]] = []
        for item in items:
            if item.status not in {"QUEUED", "FAILED"} or (item.status == "QUEUED" and item.provider):
                continue
            item.attempts += 1
            try:
                if item.kind == "text":
                    result = self.send_text(item.title, item.content_or_path, connectors, enqueue_on_failure=False)
                elif item.kind == "file":
                    result = self.send_file(Path(item.content_or_path), connectors, enqueue_on_failure=False)
                else:
                    raise RuntimeError(f"Unknown Android queue item kind: {item.kind}")
                item.provider = str(result.data.get("provider") or item.provider or "")
                if result.status.value == "SUCCESS":
                    delivery_status = str(result.data.get("delivery_status", "DELIVERED"))
                    item.status = delivery_status
                    item.last_error = None
                else:
                    delivery_status = str(result.data.get("delivery_status", "FAILED"))
                    item.status = "QUEUED" if delivery_status == "NOT_CONFIGURED" else "FAILED"
                    item.last_error = result.message
                retried.append(
                    {
                        "item": item.to_dict(),
                        "result": {
                            "status": result.status.value,
                            "message": result.message,
                            "data": result.data,
                            "verification": result.verification,
                        },
                    }
                )
            except Exception as exc:
                item.status = "FAILED"
                item.last_error = str(exc)
                retried.append({"item": item.to_dict(), "error": str(exc)})
        self._save(items)
        if not retried:
            return ToolExecution.success("No Android queue items needed retry.", data=self.queue_summary())
        return ToolExecution.success(
            "Android queue retry completed.",
            data={"retried": retried, "queue": self.queue_summary()},
            verification={"verified": True, "retried": len(retried)},
        )

    def _save(self, items: list[AndroidQueueItem]) -> None:
        self.queue_path.write_text(
            json.dumps([item.to_dict() for item in items], indent=2, ensure_ascii=False),
            encoding="utf-8",
        )
