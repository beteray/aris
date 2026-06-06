from __future__ import annotations

import unicodedata
from collections import deque
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any

from jarvis.backend.logger import JsonlLogger
from jarvis.backend.status import FeatureStatus, HealthCheck


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _normalize(value: str) -> str:
    text = unicodedata.normalize("NFKD", value.lower())
    text = "".join(char for char in text if not unicodedata.combining(char))
    return " ".join(text.split())


@dataclass(frozen=True)
class ContextEntry:
    key: str
    value: Any
    source: str
    created_at: str = field(default_factory=_now)

    def to_dict(self) -> dict[str, Any]:
        return {
            "key": self.key,
            "value": self.value,
            "source": self.source,
            "created_at": self.created_at,
        }


@dataclass(frozen=True)
class ContextCandidate:
    id: str
    key: str
    label: str
    value: Any
    source: str = "context"

    def to_dict(self) -> dict[str, Any]:
        preview = str(self.value)
        return {
            "id": self.id,
            "key": self.key,
            "label": self.label,
            "source": self.source,
            "preview": preview[:160],
        }


@dataclass(frozen=True)
class ContextResolution:
    value: str | None
    clarification_needed: bool = False
    clarification_type: str | None = None
    question: str | None = None
    choices: list[ContextCandidate] = field(default_factory=list)
    voice_fallback: str | None = None

    def to_dict(self) -> dict[str, Any]:
        return {
            "value": self.value,
            "clarification_needed": self.clarification_needed,
            "type": self.clarification_type,
            "question": self.question,
            "choices": [choice.to_dict() for choice in self.choices],
            "voice_fallback": self.voice_fallback,
        }


class ContextStack:
    def __init__(self, logger: JsonlLogger | None = None, max_entries: int = 100) -> None:
        self.logger = logger
        self.max_entries = max_entries
        self._entries: deque[ContextEntry] = deque(maxlen=max_entries)
        self._latest: dict[str, ContextEntry] = {}

    def set(self, key: str, value: Any, source: str = "runtime") -> ContextEntry:
        entry = ContextEntry(key=key, value=value, source=source)
        self._entries.append(entry)
        self._latest[key] = entry
        if self.logger is not None:
            self.logger.log("memory", {"event": "context_set", "key": key, "source": source})
        return entry

    def clear(self, key: str) -> None:
        self._latest.pop(key, None)
        if self.logger is not None:
            self.logger.log("memory", {"event": "context_cleared", "key": key})

    def get(self, key: str, default: Any = None) -> Any:
        entry = self._latest.get(key)
        return default if entry is None else entry.value

    def recent(self, limit: int = 20) -> list[ContextEntry]:
        return list(self._entries)[-max(1, min(limit, self.max_entries)) :]

    def snapshot(self) -> dict[str, Any]:
        return {
            "latest": {key: entry.to_dict() for key, entry in sorted(self._latest.items())},
            "recent": [entry.to_dict() for entry in self.recent()],
            "reference_candidates": [candidate.to_dict() for candidate in self.reference_candidates()],
        }

    def reference_candidates(self) -> list[ContextCandidate]:
        candidates: list[ContextCandidate] = []
        scalar_sources = [
            ("selected_text", "selected_text", "Zaznaczony tekst"),
            ("last_assistant_answer", "last_answer", "Ostatnia odpowiedz"),
            ("clipboard", "clipboard", "Schowek"),
            ("active_browser_url", "active_url", "Aktualny link"),
            ("last_search_result", "last_search_result", "Ostatni wynik wyszukiwania"),
            ("last_note", "last_note", "Ostatnia notatka"),
            ("last_file_action", "last_file_action", "Ostatnia akcja na pliku"),
            ("current_project", "current_project", "Aktualny projekt"),
        ]
        for key, candidate_id, label in scalar_sources:
            value = self.get(key)
            self._append_candidate(candidates, candidate_id, key, label, value)

        search_results = self.get("last_search_results")
        if isinstance(search_results, list):
            for index, value in enumerate(search_results[:5], start=1):
                title = ""
                candidate_value: Any = value
                if isinstance(value, dict):
                    title = str(value.get("title") or value.get("label") or "").strip()
                    candidate_value = value.get("url") or value.get("content") or value
                label = f"{index}. wynik"
                if title:
                    label = f"{label}: {title}"
                self._append_candidate(candidates, f"search_result_{index}", "last_search_results", label, candidate_value)
        return candidates

    def resolve_reference(self, value: str) -> str | None:
        return self.resolve_reference_request(value).value

    def resolve_reference_request(self, value: str, action_label: str = "uzyc") -> ContextResolution:
        normalized = _normalize(value)
        forced = self.get("forced_reference_value")
        if forced is not None and normalized in self._generic_reference_words():
            return ContextResolution(value=str(forced))

        exact_id = self._explicit_reference_id(normalized)
        if exact_id is not None:
            chosen = self.resolve_choice(exact_id)
            if chosen is not None:
                return ContextResolution(value=chosen)

        if normalized not in self._generic_reference_words():
            return ContextResolution(value=None)

        candidates = self.reference_candidates()
        if len(candidates) == 1:
            return ContextResolution(value=str(candidates[0].value))
        if not candidates:
            question = self._missing_question_for_action(action_label)
            return ContextResolution(
                value=None,
                clarification_needed=True,
                clarification_type="context_missing",
                question=question,
                voice_fallback=question,
            )

        question = self._question_for_action(action_label)
        labels = ", ".join(choice.label for choice in candidates[:3])
        return ContextResolution(
            value=None,
            clarification_needed=True,
            clarification_type="context_choice",
            question=question,
            choices=candidates,
            voice_fallback=f"{question}: {labels}?",
        )

    def resolve_choice(self, choice_id: str) -> str | None:
        for candidate in self.reference_candidates():
            if candidate.id == choice_id:
                return str(candidate.value)
        return None

    def health_check(self) -> HealthCheck:
        return HealthCheck(
            name="context_stack",
            status=FeatureStatus.WORKING,
            message=f"{len(self._entries)} context entries retained.",
            details={
                "entries": len(self._entries),
                "keys": sorted(self._latest),
                "reference_candidates": len(self.reference_candidates()),
            },
        )

    def _append_candidate(
        self,
        candidates: list[ContextCandidate],
        candidate_id: str,
        key: str,
        label: str,
        value: Any,
    ) -> None:
        if isinstance(value, str):
            clean_value = value.strip()
            if clean_value:
                candidates.append(ContextCandidate(id=candidate_id, key=key, label=label, value=clean_value))
        elif value is not None:
            candidates.append(ContextCandidate(id=candidate_id, key=key, label=label, value=value))

    def _generic_reference_words(self) -> set[str]:
        return {
            "to",
            "this",
            "that",
            "ten tekst",
            "tamto",
            "kontynuuj",
            "zrob to samo",
            "zrob to samo co przed chwila",
            "to samo co przed chwila",
        }

    def _explicit_reference_id(self, normalized: str) -> str | None:
        mapping = {
            "ostatnia odpowiedz": "last_answer",
            "ostatnia odpowiedzia": "last_answer",
            "ostatnia odpowiedz na androida": "last_answer",
            "ostatni wynik": "last_search_result",
            "pierwszy wynik": "search_result_1",
            "ten pierwszy wynik": "search_result_1",
            "drugi wynik": "search_result_2",
            "ten drugi": "search_result_2",
            "ten drugi wynik": "search_result_2",
            "schowek": "clipboard",
            "clipboard": "clipboard",
            "aktualny link": "active_url",
            "ten link": "active_url",
            "link": "active_url",
            "current link": "active_url",
            "zrodla": "last_search_result",
            "źródła": "last_search_result",
            "sources": "last_search_result",
            "zaznaczony tekst": "selected_text",
            "ostatnia notatka": "last_note",
            "aktualny projekt": "current_project",
            "projekt jarvisa": "current_project",
        }
        return mapping.get(normalized)

    def _question_for_action(self, action_label: str) -> str:
        labels = {
            "send": "Co mam wyslac?",
            "save": "Co mam zapisac?",
            "open": "Co mam otworzyc?",
            "repeat": "Co mam powtorzyc?",
        }
        return labels.get(action_label, "Ktory kontekst mam wybrac?")

    def _missing_question_for_action(self, action_label: str) -> str:
        if action_label in {"send", "save", "open"}:
            return "Chodzi o ostatnia odpowiedz, zaznaczony tekst, schowek czy aktualny link?"
        return self._question_for_action(action_label)
