from __future__ import annotations

import json
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any

from jarvis.smart_home.room_resolver import normalize_name


@dataclass(frozen=True)
class SmartHomeEntity:
    entity_id: str
    friendly_name: str
    aliases: list[str] = field(default_factory=list)
    room: str = ""
    domain: str = ""
    risk_level: str = "LOW_RISK"
    autopilot_allowed: bool = True
    requires_confirmation: bool = False
    high_power: bool = False

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class EntityResolution:
    entity: SmartHomeEntity | None
    confidence: float
    ambiguous: bool
    candidates: list[SmartHomeEntity]


class EntityRegistry:
    def __init__(self, path: Path) -> None:
        self.path = path
        self.path.parent.mkdir(parents=True, exist_ok=True)
        if not self.path.exists():
            self._write([])

    def list_entities(self, domain: str | None = None, room: str | None = None) -> list[SmartHomeEntity]:
        entities = self._load()
        if domain:
            entities = [entity for entity in entities if entity.domain == domain]
        if room:
            entities = [entity for entity in entities if normalize_name(entity.room) == normalize_name(room)]
        return entities

    def rooms(self) -> list[str]:
        return sorted({entity.room for entity in self._load() if entity.room})

    def upsert(self, value: SmartHomeEntity | dict[str, Any]) -> SmartHomeEntity:
        entity = value if isinstance(value, SmartHomeEntity) else self._from_dict(value)
        entities = [item for item in self._load() if item.entity_id != entity.entity_id]
        entities.append(entity)
        self._write(entities)
        return entity

    def set_aliases(self, entity_id: str, aliases: list[str], room: str | None = None) -> SmartHomeEntity:
        entity = next((item for item in self._load() if item.entity_id == entity_id), None)
        if entity is None:
            raise ValueError(f"Entity not found: {entity_id}")
        return self.upsert(
            {
                **entity.to_dict(),
                "aliases": sorted({alias.strip() for alias in aliases if alias.strip()}),
                "room": entity.room if room is None else room.strip(),
            }
        )

    def discover(self, states: list[dict[str, Any]]) -> list[SmartHomeEntity]:
        discovered: list[SmartHomeEntity] = []
        existing = {entity.entity_id: entity for entity in self._load()}
        for state in states:
            entity_id = str(state.get("entity_id", "")).strip()
            if "." not in entity_id:
                continue
            domain = entity_id.split(".", 1)[0]
            attributes = state.get("attributes", {})
            friendly = str(attributes.get("friendly_name", entity_id)) if isinstance(attributes, dict) else entity_id
            previous = existing.get(entity_id)
            entity = SmartHomeEntity(
                entity_id=entity_id,
                friendly_name=friendly,
                aliases=previous.aliases if previous else [friendly],
                room=previous.room if previous else "",
                domain=domain,
                risk_level=previous.risk_level if previous else self._default_risk(domain),
                autopilot_allowed=previous.autopilot_allowed if previous else domain in {"light", "scene", "sensor", "binary_sensor"},
                requires_confirmation=previous.requires_confirmation if previous else domain in {"switch", "fan", "cover", "climate"},
                high_power=previous.high_power if previous else False,
            )
            self.upsert(entity)
            discovered.append(entity)
        return discovered

    def resolve(self, text: str, *, domain: str | None = None, room: str | None = None) -> EntityResolution:
        normalized = normalize_name(text)
        candidates = self.list_entities(domain=domain, room=room)
        scored: list[tuple[float, SmartHomeEntity]] = []
        for entity in candidates:
            names = [entity.entity_id, entity.friendly_name, *entity.aliases]
            best = 0.0
            for name in names:
                clean = normalize_name(name)
                if not clean:
                    continue
                if clean == normalized:
                    best = max(best, 1.0)
                elif clean in normalized:
                    best = max(best, 0.9)
                elif normalized in clean:
                    best = max(best, 0.7)
            if best:
                if room and normalize_name(entity.room) == normalize_name(room):
                    best += 0.05
                scored.append((min(best, 1.0), entity))
        scored.sort(key=lambda item: (-item[0], item[1].entity_id))
        if not scored:
            return EntityResolution(None, 0.0, False, [])
        top_score = scored[0][0]
        top = [entity for score, entity in scored if score == top_score]
        return EntityResolution(top[0] if len(top) == 1 else None, top_score, len(top) > 1, top)

    def _load(self) -> list[SmartHomeEntity]:
        try:
            data = json.loads(self.path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            return []
        if not isinstance(data, list):
            return []
        return [self._from_dict(item) for item in data if isinstance(item, dict) and item.get("entity_id")]

    def _write(self, entities: list[SmartHomeEntity]) -> None:
        self.path.write_text(
            json.dumps([entity.to_dict() for entity in entities], indent=2, ensure_ascii=True),
            encoding="utf-8",
        )

    def _from_dict(self, data: dict[str, Any]) -> SmartHomeEntity:
        entity_id = str(data.get("entity_id", "")).strip()
        domain = str(data.get("domain", "")).strip() or entity_id.split(".", 1)[0]
        return SmartHomeEntity(
            entity_id=entity_id,
            friendly_name=str(data.get("friendly_name", entity_id)),
            aliases=[str(item) for item in data.get("aliases", []) if str(item).strip()],
            room=str(data.get("room", "")),
            domain=domain,
            risk_level=str(data.get("risk_level", self._default_risk(domain))),
            autopilot_allowed=bool(data.get("autopilot_allowed", domain in {"light", "scene", "sensor", "binary_sensor"})),
            requires_confirmation=bool(data.get("requires_confirmation", False)),
            high_power=bool(data.get("high_power", False)),
        )

    def _default_risk(self, domain: str) -> str:
        if domain in {"sensor", "binary_sensor"}:
            return "READ_ONLY"
        if domain in {"light", "scene", "media_player"}:
            return "LOW_RISK"
        if domain in {"switch", "fan", "cover", "climate", "automation"}:
            return "MEDIUM_RISK"
        return "HIGH_RISK"
