from __future__ import annotations

import unicodedata
from dataclasses import dataclass


def normalize_name(value: str) -> str:
    text = unicodedata.normalize("NFKD", value.casefold())
    return " ".join("".join(char for char in text if not unicodedata.combining(char)).split())


@dataclass(frozen=True)
class RoomResolution:
    room: str | None
    confidence: float
    ambiguous: bool
    candidates: list[str]


class RoomResolver:
    DEFAULT_ALIASES = {
        "pokoj": ["pokoj", "moj pokoj", "biurko", "lozko", "setup", "stream room"],
        "salon": ["salon", "living room"],
        "kuchnia": ["kuchnia", "kitchen"],
        "lazienka": ["lazienka", "bathroom"],
    }

    def __init__(self, aliases: dict[str, list[str]] | None = None, default_room: str = "") -> None:
        self.aliases = aliases or self.DEFAULT_ALIASES
        self.default_room = default_room

    def resolve(self, text: str, available_rooms: list[str] | None = None) -> RoomResolution:
        normalized = normalize_name(text)
        rooms = available_rooms or list(self.aliases)
        matches: list[str] = []
        for room in rooms:
            aliases = [room, *self.aliases.get(room, [])]
            if any(normalize_name(alias) in normalized for alias in aliases if alias):
                matches.append(room)
        unique = sorted(set(matches))
        if len(unique) == 1:
            return RoomResolution(unique[0], 0.95, False, unique)
        if len(unique) > 1:
            return RoomResolution(None, 0.5, True, unique)
        if self.default_room:
            return RoomResolution(self.default_room, 0.7, False, [self.default_room])
        return RoomResolution(None, 0.0, False, [])
