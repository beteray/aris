from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from jarvis.backend.aliases import AliasStore
from jarvis.backend.context_stack import ContextStack
from jarvis.backend.macros import MacroStore
from jarvis.backend.permissions import RiskLevel, confirmation_for_risk
from jarvis.smart_home.smart_home_intents import SmartHomeIntentResolver


def _clean(value: str) -> str:
    return " ".join(value.strip().strip("\"'`").strip(" .,:;!?").split())


def _normalize(value: str) -> str:
    text = unicodedata.normalize("NFKD", value.lower())
    text = "".join(char for char in text if not unicodedata.combining(char))
    text = text.replace("ł", "l").replace("Ł", "l")
    replacements = {
        "ł": "l",
        "Ł": "l",
        "Ä…": "a",
        "Ä‡": "c",
        "Ä™": "e",
        "Ĺ‚": "l",
        "Ĺ„": "n",
        "Ăł": "o",
        "Ĺ›": "s",
        "ĹĽ": "z",
        "Ĺş": "z",
    }
    for source, target in replacements.items():
        text = text.replace(source.lower(), target)
    return " ".join(text.strip(" .,:;!?").split())


def _strip_polish_case_suffix(value: str) -> str:
    clean = _clean(value)
    known = {
        "discorda": "Discord",
        "disc": "Discord",
        "dc": "Discord",
        "spotka": "Spotify",
        "spotek": "Spotify",
        "spotifaja": "Spotify",
        "spotifya": "Spotify",
        "fortnite": "Fortnite",
        "fortnitea": "Fortnite",
        "obs-a": "OBS",
        "obsa": "OBS",
        "chromea": "Chrome",
        "youtubea": "YouTube",
    }
    return known.get(_normalize(clean), clean)


@dataclass(frozen=True)
class NcuAction:
    intent: str
    target: str | None
    risk: str
    requires_confirmation: bool
    tool_name: str | None = None
    args: dict[str, Any] = field(default_factory=dict)
    implemented: bool = True
    required_confirmation: str | None = None
    original_text: str | None = None

    def to_dict(self) -> dict[str, Any]:
        return {
            "intent": self.intent,
            "target": self.target,
            "risk": self.risk,
            "requires_confirmation": self.requires_confirmation,
            "tool_name": self.tool_name,
            "args": self.args,
            "implemented": self.implemented,
            "required_confirmation": self.required_confirmation,
        }


@dataclass(frozen=True)
class ParsedCommand:
    original_text: str
    language: str
    confidence: float
    goal: str
    actions: list[NcuAction]
    clarification_needed: bool = False
    clarification_question: str | None = None
    clarification_type: str | None = None
    clarification_choices: list[dict[str, Any]] = field(default_factory=list)
    voice_fallback: str | None = None
    spoken_response: str = ""
    macro_expanded_from: str | None = None

    def to_dict(self) -> dict[str, Any]:
        return {
            "original_text": self.original_text,
            "language": self.language,
            "confidence": self.confidence,
            "goal": self.goal,
            "actions": [action.to_dict() for action in self.actions],
            "clarification_needed": self.clarification_needed,
            "clarification_question": self.clarification_question,
            "clarification_type": self.clarification_type,
            "clarification_choices": self.clarification_choices,
            "voice_fallback": self.voice_fallback,
            "spoken_response": self.spoken_response,
            "macro_expanded_from": self.macro_expanded_from,
        }


class NaturalCommandUnderstanding:
    def __init__(
        self,
        aliases: AliasStore,
        macros: MacroStore,
        context: ContextStack,
        smart_home_intents: SmartHomeIntentResolver | None = None,
    ) -> None:
        self.aliases = aliases
        self.macros = macros
        self.context = context
        self.smart_home_intents = smart_home_intents

    def parse(self, text: str, _macro_depth: int = 0) -> ParsedCommand:
        original = text.strip()
        if not original:
            return ParsedCommand(
                original_text=text,
                language="unknown",
                confidence=0.0,
                goal="empty",
                actions=[],
                clarification_needed=True,
                clarification_question="Co mam zrobic?",
                clarification_type="missing_command",
                spoken_response="Co mam zrobic?",
            )

        command_text = self._strip_wake_prefix(original)
        language = self._detect_language(command_text)
        macro = self.macros.resolve(command_text) if _macro_depth == 0 else None
        if macro is not None:
            expanded = self.parse(macro.expansion, _macro_depth=_macro_depth + 1)
            return ParsedCommand(
                original_text=original,
                language=language,
                confidence=max(0.7, expanded.confidence),
                goal=f"macro:{macro.name}",
                actions=[self._with_original(action, original) for action in expanded.actions],
                clarification_needed=expanded.clarification_needed,
                clarification_question=expanded.clarification_question,
                clarification_type=expanded.clarification_type,
                clarification_choices=expanded.clarification_choices,
                voice_fallback=expanded.voice_fallback,
                spoken_response=f"Wykonuje skrot: {macro.name}.",
                macro_expanded_from=macro.name,
            )

        correction = self._parse_correction_command(command_text, language, original)
        if correction is not None:
            return correction

        learning = self._parse_learning_command(command_text, language, original_text=original)
        if learning is not None:
            return learning

        normalized = _normalize(command_text)
        if normalized in {"stop", "jarvis stop", "jarvis zatrzymaj", "zatrzymaj"}:
            return ParsedCommand(
                original_text=original,
                language=language,
                confidence=0.99,
                goal="emergency_stop",
                actions=[
                    NcuAction(
                        intent="emergency_stop",
                        target=None,
                        risk=RiskLevel.READ_ONLY.value,
                        requires_confirmation=False,
                        tool_name="emergency.stop",
                        implemented=True,
                        original_text=original,
                    )
                ],
                spoken_response="Zatrzymuje.",
            )

        actions = self._parse_actions(command_text, macro_expansion=_macro_depth > 0)
        if actions:
            clarification_action = next(
                (action for action in actions if action.args.get("clarification_question")),
                None,
            )
            if clarification_action is not None:
                args = clarification_action.args
                question = str(args.get("clarification_question"))
                return ParsedCommand(
                    original_text=original,
                    language=language,
                    confidence=0.66,
                    goal="clarification",
                    actions=[],
                    clarification_needed=True,
                    clarification_question=question,
                    clarification_type=args.get("clarification_type"),
                    clarification_choices=args.get("clarification_choices", []),
                    voice_fallback=args.get("voice_fallback"),
                    spoken_response=question,
                )
            confidence = 0.88 if all(action.implemented for action in actions) else 0.74
            return ParsedCommand(
                original_text=original,
                language=language,
                confidence=confidence,
                goal=self._goal_from_actions(actions),
                actions=[self._with_original(action, original) for action in actions],
                spoken_response=self._spoken_response(actions),
            )

        return ParsedCommand(
            original_text=original,
            language=language,
            confidence=0.25,
            goal="chat",
            actions=[],
            spoken_response="Nie widze bezpiecznej akcji do wykonania. Przekazuje to do czatu.",
        )

    def _parse_learning_command(self, text: str, language: str, original_text: str | None = None) -> ParsedCommand | None:
        patterns = [
            r"^alias\s+(?P<name>.+?)\s*=\s*(?P<target>.+)$",
            r"^when i say\s+(?P<name>.+?),?\s+i mean\s+(?P<target>.+)$",
            r"^jak (?:mowie|m\u00f3wi\u0119)\s+(?P<name>.+?),?\s+(?:chodzi mi o|mam na mysli|mam na my\u015bli)\s+(?P<target>.+)$",
        ]
        for pattern in patterns:
            match = re.match(pattern, text.strip(), flags=re.IGNORECASE)
            if not match:
                continue
            name = _clean(match.group("name"))
            target = _clean(match.group("target"))
            if self._looks_like_macro(target):
                action = self._action(
                    intent="set_macro",
                    target=name,
                    risk=RiskLevel.LOW_RISK,
                    tool_name="macros.set",
                    args={"name": name, "expansion": target},
                )
                return ParsedCommand(
                    original_text=original_text or text,
                    language=language,
                    confidence=0.93,
                    goal="set_macro",
                    actions=[self._with_original(action, original_text or text)],
                    spoken_response=f"Zapisuje skrot: {name}.",
                )
            action = self._action(
                intent="set_alias",
                target=name,
                risk=RiskLevel.LOW_RISK,
                tool_name="aliases.set",
                args={"alias": name, "target": target},
            )
            return ParsedCommand(
                original_text=original_text or text,
                language=language,
                confidence=0.95,
                goal="set_alias",
                actions=[self._with_original(action, original_text or text)],
                spoken_response=f"Zapamietuje alias: {name}.",
            )
        return None

    def _parse_correction_command(self, text: str, language: str, original_text: str) -> ParsedCommand | None:
        normalized = _normalize(text)
        if not normalized.startswith("nie"):
            return None
        if normalized.startswith(("nie zamykaj", "nie zamknij", "nie wylacz")):
            return None

        last_command = self.context.get("last_user_command") or ""
        if not last_command:
            return ParsedCommand(
                original_text=original_text,
                language=language,
                confidence=0.7,
                goal="clarification",
                actions=[],
                clarification_needed=True,
                clarification_question="Co mam poprawic?",
                clarification_type="missing_correction_context",
                spoken_response="Co mam poprawic?",
            )

        patterns = [
            r"^nie(?: no)?,?\s+chodzi(?:lo|\u0142o)\s+mi\s+o\s+(?P<to>.+?)(?:\s+a\s+nie\s+(?P<from>.+))?$",
            r"^nie\s+(?P<from>.+?),?\s+tylko\s+(?P<to>.+)$",
            r"^nie\s+(?P<from>[^,]+),\s*(?P<to>.+)$",
        ]
        for pattern in patterns:
            match = re.match(pattern, text, flags=re.IGNORECASE)
            if not match:
                continue
            from_value = _clean(match.groupdict().get("from") or "")
            to_value = _strip_polish_case_suffix(_clean(match.group("to")))
            action = self._action(
                intent="correction",
                target=to_value,
                risk=RiskLevel.LOW_RISK,
                tool_name="memory.correction",
                args={"from": from_value, "to": to_value, "last_command": last_command},
            )
            return ParsedCommand(
                original_text=original_text,
                language=language,
                confidence=0.82,
                goal="correction",
                actions=[self._with_original(action, original_text)],
                spoken_response=f"Poprawiam na: {to_value}.",
            )
        return None

    def _parse_actions(self, text: str, macro_expansion: bool) -> list[NcuAction]:
        main_text, exceptions = self._split_exception_clause(text)
        segments = self._split_segments(main_text)
        actions: list[NcuAction] = []
        chain_content: str | None = None
        for segment in segments:
            action = self._parse_segment(segment, macro_expansion=macro_expansion, chain_content=chain_content)
            if (
                action is None
                and actions
                and actions[-1].intent in {"open_app", "launch_app_connector"}
                and segment
            ):
                action = self._parse_segment(f"odpal {segment}", macro_expansion=macro_expansion, chain_content=chain_content)
            if action is None:
                continue
            if exceptions:
                action = self._with_exceptions(action, exceptions)
            actions.append(action)
            if action.intent == "create_note":
                content = action.args.get("content")
                if content:
                    chain_content = str(content)
        for exception in exceptions:
            actions.append(self._exception_action(exception))
        return actions

    def _parse_segment(self, segment: str, macro_expansion: bool, chain_content: str | None = None) -> NcuAction | None:
        segment = self._strip_filler_prefix(_clean(segment))
        if not segment:
            return None
        normalized = _normalize(segment)

        if self.smart_home_intents is not None:
            smart_home = self.smart_home_intents.parse(segment)
            if smart_home is not None:
                risk = RiskLevel.READ_ONLY
                if smart_home.tool_name in {
                    "smart_home.turn_on_light",
                    "smart_home.turn_off_light",
                    "smart_home.toggle_light",
                    "smart_home.set_brightness",
                    "smart_home.set_color",
                    "smart_home.set_color_temperature",
                    "smart_home.activate_scene",
                }:
                    risk = RiskLevel.LOW_RISK
                elif smart_home.tool_name in {
                    "smart_home.turn_on_switch",
                    "smart_home.turn_off_switch",
                    "smart_home.toggle_switch",
                    "smart_home.set_temperature",
                    "smart_home.set_hvac_mode",
                    "smart_home.open_cover",
                    "smart_home.close_cover",
                    "smart_home.stop_cover",
                }:
                    risk = RiskLevel.MEDIUM_RISK
                elif smart_home.tool_name in {"smart_home.unlock_lock", "smart_home.disarm_alarm"}:
                    risk = RiskLevel.HIGH_RISK
                return self._action(
                    "smart_home",
                    str(smart_home.args.get("target") or smart_home.args.get("scene") or "smart_home"),
                    risk,
                    smart_home.tool_name,
                    smart_home.args,
                )

        if normalized in {"cofnij", "undo", "jarvis cofnij", "jarvis undo"}:
            return self._action("undo_last", None, RiskLevel.LOW_RISK, "undo.last", {})

        if normalized in {"anuluj reszte", "cancel rest", "cancel remaining"}:
            return self._action(
                "cancel_remaining",
                "queue",
                RiskLevel.LOW_RISK,
                None,
                {},
                implemented=False,
            )

        if normalized in {"napraw siebie", "self repair", "napraw jarvisa"}:
            return self._action(
                "self_repair_plan",
                "Jarvis setup",
                RiskLevel.READ_ONLY,
                "self_repair.plan",
                {},
            )

        if normalized in {"sprawdz aplikacje", "pokaz aplikacje", "lista aplikacji", "list apps"}:
            return self._action("app_discovery_list", "applications", RiskLevel.READ_ONLY, "app.discovery.list", {})

        if normalized in {"przeskanuj aplikacje", "skanuj aplikacje", "rescan apps", "scan apps"}:
            return self._action("app_discovery_scan", "applications", RiskLevel.READ_ONLY, "app.discovery.scan", {})

        if normalized in {"naucz sie tej aplikacji", "zapamietaj te aplikacje", "dodaj aplikacje", "learn this app"}:
            return self._action("app_learn_active", "active_window", RiskLevel.LOW_RISK, "app.learn.active", {})

        teach_active = re.match(
            r"^(?:zapamietaj te aplikacje jako|to jest|naucz sie tej aplikacji jako)\s+(?P<name>.+)$",
            normalized,
            flags=re.IGNORECASE,
        )
        if teach_active:
            name = _clean(teach_active.group("name"))
            return self._action("app_learn_active", name, RiskLevel.LOW_RISK, "app.learn.active", {"name": name})

        teach_phrase = re.match(
            r"^jak mowie (?P<name>.+?),?\s+odpal te aplikacje$",
            normalized,
            flags=re.IGNORECASE,
        )
        if teach_phrase:
            name = _clean(teach_phrase.group("name"))
            return self._action(
                "app_learn_active",
                name,
                RiskLevel.LOW_RISK,
                "app.learn.active",
                {"name": name, "aliases": [name]},
            )

        configure_app = re.match(r"^(?:skonfiguruj aplikacje|configure app)\s+(?P<name>.+)$", normalized, flags=re.IGNORECASE)
        if configure_app:
            name = _clean(configure_app.group("name"))
            return self._action("app_discovery_details", name, RiskLevel.READ_ONLY, "app.discovery.details", {"app": name})

        setup_categories = {
            "skonfiguruj glos": "voice",
            "configure voice": "voice",
            "ogarnij modele": "models",
            "setup models": "models",
            "ogarnij telefon": "android",
            "setup phone": "android",
            "skonfiguruj wyszukiwanie": "search",
            "setup search": "search",
        }
        if normalized in setup_categories:
            return self._action(
                "setup_plan",
                setup_categories[normalized],
                RiskLevel.READ_ONLY,
                "setup.plan",
                {"category": setup_categories[normalized]},
            )

        if normalized in {"sprawdz czego brakuje", "check missing setup", "setup status"}:
            return self._action(
                "setup_status",
                "Jarvis setup",
                RiskLevel.READ_ONLY,
                "setup.status",
                {},
            )

        if normalized in {"sprawdz co nie dziala", "co nie dziala", "check what is broken"}:
            return self._action("self_repair_plan", "Jarvis setup", RiskLevel.READ_ONLY, "self_repair.plan", {})

        if normalized in {"sprawdz system", "sprawdz komputer", "system check"}:
            return self._action("system_status", "system", RiskLevel.READ_ONLY, "system.status", {})

        if normalized in {"pokaz plan", "co dalej", "show plan"}:
            return self._action("today_next_step", "today", RiskLevel.READ_ONLY, "today.next_step", {})

        if normalized in {"co dzisiaj nowego", "co nowego dzisiaj", "sprawdz najnowsze wiadomosci", "co nowego w swiecie", "today news"}:
            return self._action(
                "news_summary",
                "co dzisiaj nowego",
                RiskLevel.READ_ONLY,
                "news.summary",
                {"query": "najnowsze wiadomości dzisiaj", "limit": 5},
            )

        if normalized in {"sprawdz gpu ai", "status gpu ai", "gpu ai status"}:
            return self._action(
                "system_status",
                "GPU AI",
                RiskLevel.READ_ONLY,
                "system.status",
                {"section": "ai_gpu"},
            )

        if normalized in {"brain dashboard", "panel mozgu", "status mozgu"}:
            return self._action(
                "brain_dashboard",
                "Jarvis brain",
                RiskLevel.READ_ONLY,
                "brain.dashboard",
                {},
            )

        if normalized in {"zrob to samo co przed chwila", "to samo co przed chwila", "repeat last"}:
            return self._action(
                "repeat_last_action",
                "last_action",
                RiskLevel.LOW_RISK,
                None,
                {},
                implemented=False,
            )

        negated_close = self._extract_negated_close_with_only(segment, normalized)
        if negated_close is not None:
            keep_target, close_target = negated_close
            action = self._action(
                "close_app",
                close_target,
                RiskLevel.MEDIUM_RISK,
                None,
                {"app": close_target},
                implemented=False,
            )
            return self._with_exceptions(action, [{"type": "keep_app_open", "target": keep_target}])

        if normalized in {"tryb grania", "gaming mode", "tryb gaming"}:
            return self._action(
                "gaming_mode_plan",
                "gaming",
                RiskLevel.READ_ONLY,
                "mode.gaming.plan",
                {},
            )

        if normalized in {"tryb streamingu", "streaming mode", "tryb streaming"}:
            return self._action(
                "streaming_mode_plan",
                "streaming",
                RiskLevel.READ_ONLY,
                "mode.streaming.plan",
                {},
            )

        if normalized in {"tryb skupienia", "focus mode", "tryb focus"}:
            return self._action(
                "focus_mode_plan",
                "focus",
                RiskLevel.READ_ONLY,
                "mode.focus.plan",
                {},
            )

        if normalized in {"tryb szkoly", "tryb szkola", "school mode"}:
            return self._action(
                "school_mode_plan",
                "school",
                RiskLevel.READ_ONLY,
                "mode.school.plan",
                {},
            )

        if normalized.startswith("ogarnij pobrane") or normalized.startswith("organize downloads"):
            return self._action(
                "organize_downloads_simulation",
                "Downloads",
                RiskLevel.READ_ONLY,
                "files.organize_simulation",
                {"folder": "downloads", "simulation": True},
                implemented=True,
            )

        file_search = self._extract_file_search(segment, normalized)
        if file_search is not None:
            return self._action(
                "search_files",
                file_search,
                RiskLevel.READ_ONLY,
                "files.search",
                {"query": file_search},
            )

        browser_search = self._extract_browser_search(segment, normalized)
        if browser_search is not None:
            return self._action(
                "browser_search",
                browser_search,
                RiskLevel.READ_ONLY,
                "browser.search",
                {"query": browser_search},
            )

        news_query = self._extract_news_query(segment, normalized)
        if news_query is not None:
            return self._action("news_summary", news_query, RiskLevel.READ_ONLY, "news.summary", {"query": news_query})

        fact_query = self._extract_fact_check(segment, normalized)
        if fact_query is not None:
            return self._action("fact_check", fact_query, RiskLevel.READ_ONLY, "fact_check", {"query": fact_query})

        research_query = self._extract_research_query(segment, normalized)
        if research_query is not None:
            return self._action("web_research", research_query, RiskLevel.READ_ONLY, "web.research", {"query": research_query})

        current_query = self._extract_current_query(segment, normalized)
        if current_query is not None:
            return self._action("web_search", current_query, RiskLevel.READ_ONLY, "web.search", {"query": current_query})

        if normalized in {"co jest na ekranie", "wyjasnij widoczny blad", "explain visible error"}:
            return self._action(
                "explain_visible_error",
                "screen",
                RiskLevel.READ_ONLY,
                "screen.explain_visible_error",
                {},
            )

        if normalized in {"aktywne okno", "active window", "jakie okno jest aktywne"}:
            return self._action(
                "active_window",
                "screen",
                RiskLevel.READ_ONLY,
                "screen.active_window",
                {},
            )

        if normalized in {"status projektu", "project info", "info projektu jarvisa"}:
            return self._action(
                "project_info",
                "Jarvis project",
                RiskLevel.READ_ONLY,
                "coding.project_info",
                {},
            )

        if "duze pliki" in normalized or "duzych plikow" in normalized or "large files" in normalized:
            folder = "downloads" if "pobrane" in normalized or "downloads" in normalized else "project"
            return self._action(
                "find_large_files",
                folder,
                RiskLevel.READ_ONLY,
                "files.find_large",
                {"folder": folder, "min_bytes": 10_000_000},
            )

        if normalized in {"otworz folder projektu jarvisa", "otworz projekt jarvisa", "open jarvis project folder"}:
            return self._action(
                "open_folder",
                "Jarvis project",
                RiskLevel.LOW_RISK,
                "files.open_folder",
                {"path": str(Path.cwd())},
            )

        if normalized in {"zrob backup projektu jarvisa", "backup projektu jarvisa", "backup jarvis project"}:
            return self._action(
                "backup_folder",
                "Jarvis project",
                RiskLevel.MEDIUM_RISK,
                "files.backup_folder",
                {"path": str(Path.cwd())},
            )

        if normalized in {"spakuj projekt jarvisa do zip", "zip projektu jarvisa", "zip jarvis project"}:
            return self._action(
                "create_zip",
                "Jarvis project",
                RiskLevel.MEDIUM_RISK,
                "files.zip",
                {"source": str(Path.cwd()), "destination": str(Path.cwd() / "data" / "file_backups" / "jarvis_project.zip")},
            )

        app_status = self._extract_app_status(normalized)
        if app_status is not None:
            connector_id = self._connector_for_target(app_status)
            if connector_id is not None:
                return self._action(
                    "app_connector_status",
                    app_status,
                    RiskLevel.READ_ONLY,
                    "app_connector.status",
                    {"connector_id": connector_id},
                )

        if any(phrase in normalized for phrase in ["sprawdz czy telefon", "sprawdz telefon", "status telefonu", "android status", "phone status"]):
            return self._action("android_status", "Android phone", RiskLevel.READ_ONLY, "android.status", {})

        if any(phrase in normalized for phrase in ["pokaz ekran telefonu", "pokaz telefon", "show phone screen", "launch scrcpy", "odpal scrcpy"]):
            return self._action("show_phone_screen", "Android phone", RiskLevel.MEDIUM_RISK, "android.scrcpy_launch", {})

        if normalized in {"status", "stan pc", "sprawdz pc", "sprawdz komputer", "system"}:
            return self._action("system_status", "system", RiskLevel.READ_ONLY, "system.status", {})

        if normalized in {"pokaz notatki", "pokaz notatke", "list notes", "show notes", "notatki"}:
            return self._action("list_notes", "notes", RiskLevel.READ_ONLY, "notes.list", {"limit": 20})

        note = self._extract_note(segment, normalized)
        if note is not None:
            resolved = self._resolve_reference_value(note, "save", chain_content=None)
            if isinstance(resolved, NcuAction):
                return resolved
            content = resolved if resolved is not None else note
            return self._action(
                "create_note",
                "note",
                RiskLevel.LOW_RISK,
                "notes.create",
                {"title": "Jarvis note", "content": content},
            )

        open_reference = self._extract_open_reference(normalized)
        if open_reference is not None:
            resolved = self._resolve_reference_value(open_reference, "open", chain_content=None)
            if isinstance(resolved, NcuAction):
                return resolved
            if resolved and str(resolved).lower().startswith(("http://", "https://")):
                return self._action("open_url", str(resolved), RiskLevel.LOW_RISK, "browser.open_url", {"url": str(resolved)})
            return self._action("open_reference", str(resolved), RiskLevel.LOW_RISK, None, {"target": resolved}, implemented=False)

        if normalized in {"odpal projekt jarvisa w vscode", "otworz projekt jarvisa w vscode", "open jarvis project in vscode"}:
            project_path = str(self.context.get("current_project") or Path.cwd())
            return self._action(
                "open_project_in_vscode",
                project_path,
                RiskLevel.LOW_RISK,
                "vscode.open_path",
                {"path": project_path},
            )

        page_read_url = self._extract_page_read_url(segment, normalized)
        if page_read_url is not None:
            return self._action(
                "web_read_page",
                page_read_url,
                RiskLevel.READ_ONLY,
                "web.read_page",
                {"url": page_read_url},
            )

        url = self._extract_url(segment)
        if url is not None:
            return self._action("open_url", url, RiskLevel.LOW_RISK, "browser.open_url", {"url": url})

        send_phone = self._extract_send_phone(segment, normalized)
        if send_phone is not None:
            resolved = self._resolve_reference_value(send_phone, "send", chain_content=chain_content)
            if isinstance(resolved, NcuAction):
                return resolved
            message = resolved if resolved is not None else send_phone
            return self._action(
                "send_to_phone",
                "Android phone",
                RiskLevel.LOW_RISK,
                "android.send_text",
                {"title": "Jarvis", "message": message},
            )

        connector_search = self._extract_connector_search(segment, normalized)
        if connector_search is not None:
            connector_id, query = connector_search
            return self._action(
                "app_connector_search",
                query,
                RiskLevel.LOW_RISK,
                "app_connector.search",
                {"connector_id": connector_id, "query": query},
            )

        close_target = self._extract_close_app(segment)
        if close_target is not None:
            target = self.aliases.resolve(_strip_polish_case_suffix(close_target))
            return self._action(
                "close_app",
                target,
                RiskLevel.MEDIUM_RISK,
                None,
                {"app": target},
                implemented=False,
            )

        open_target = self._extract_open_app(segment, macro_expansion=macro_expansion)
        if open_target is not None:
            target = self.aliases.resolve(_strip_polish_case_suffix(open_target))
            connector_id = self._connector_for_target(target)
            if connector_id is not None:
                return self._action(
                    "launch_app_connector",
                    target,
                    RiskLevel.LOW_RISK,
                    "app_connector.launch",
                    {"connector_id": connector_id},
                )
            return self._action("open_app", target, RiskLevel.LOW_RISK, "app.launch", {"app": target})
        bare_connector = self._connector_for_target(_strip_polish_case_suffix(segment))
        if bare_connector is not None:
            target = self.aliases.resolve(_strip_polish_case_suffix(segment))
            return self._action(
                "launch_app_connector",
                target,
                RiskLevel.LOW_RISK,
                "app_connector.launch",
                {"connector_id": bare_connector},
            )
        return None

    def _resolve_reference_value(
        self,
        reference: str,
        action_label: str,
        chain_content: str | None,
    ) -> str | NcuAction | None:
        normalized = _normalize(reference)
        if chain_content and normalized in {"to", "this", "that", "tamto"}:
            return chain_content
        resolution = self.context.resolve_reference_request(reference, action_label=action_label)
        if resolution.clarification_needed:
            return self._clarifying_action(
                intent=f"{action_label}_context",
                target=reference,
                message=resolution.question or "Ktory kontekst mam wybrac?",
                clarification_type=resolution.clarification_type,
                choices=[choice.to_dict() for choice in resolution.choices],
                voice_fallback=resolution.voice_fallback,
            )
        return resolution.value

    def _extract_app_status(self, normalized: str) -> str | None:
        if "status" not in normalized and "sprawdz" not in normalized and "stan" not in normalized:
            return None
        for label in ["spotify", "discord", "obs", "vscode", "vs code", "visual studio code", "game launcher"]:
            if label in normalized:
                return label
        return None

    def _extract_file_search(self, segment: str, normalized: str) -> str | None:
        patterns = [
            r"^(?:znajdz|znajd\u017a|find)\s+(?:plik|file)\s+(?P<query>.+)$",
            r"^(?:szukaj|search)\s+(?:pliku|file)\s+(?P<query>.+)$",
        ]
        for pattern in patterns:
            match = re.match(pattern, segment, flags=re.IGNORECASE)
            if match:
                return _clean(match.group("query"))
        if normalized.startswith("znajdz plik "):
            return _clean(segment.split(" ", 2)[2])
        return None

    def _extract_browser_search(self, segment: str, normalized: str) -> str | None:
        patterns = [
            r"^(?:wyszukaj|search)\s+(?:w\s+sieci|web|internet)\s+(?P<query>.+)$",
            r"^(?:szukaj|search)\s+(?P<query>.+?)\s+(?:w\s+sieci|w\s+internecie|on\s+web)$",
            r"^(?:sprawdz|sprawdź)\s+w\s+internecie\s+(?P<query>.+)$",
        ]
        for pattern in patterns:
            match = re.match(pattern, segment, flags=re.IGNORECASE)
            if match:
                return _clean(match.group("query"))
        if normalized.startswith("web search "):
            return _clean(segment.split(" ", 2)[2])
        return None

    def _extract_page_read_url(self, segment: str, normalized: str) -> str | None:
        if not any(marker in normalized for marker in ["przeczytaj", "stresc", "summarize", "read page"]):
            return None
        match = re.search(r"https?://[^\s]+", segment, flags=re.IGNORECASE)
        return _clean(match.group(0)) if match else None

    def _extract_news_query(self, segment: str, normalized: str) -> str | None:
        match = re.match(r"^(?:sprawdz\s+)?(?:newsy|news|wiadomosci)\s+(?:o\s+)?(?P<query>.+)$", normalized)
        if match:
            return _clean(match.group("query"))
        return None

    def _extract_fact_check(self, segment: str, normalized: str) -> str | None:
        patterns = [
            r"^(?:czy\s+to\s+prawda|fact\s*check)\s*:?\s*(?P<query>.*)$",
            r"^(?:sprawdz|sprawdź)\s+czy\s+to\s+prawda\s*:?\s*(?P<query>.*)$",
        ]
        for pattern in patterns:
            match = re.match(pattern, segment, flags=re.IGNORECASE)
            if match:
                return _clean(match.group("query")) or segment
        return None

    def _extract_research_query(self, segment: str, normalized: str) -> str | None:
        normalized_patterns = [
            r"^(?:zrob\s+)?research\s+(?:o\s+)?(?P<query>.+)$",
            r"^znajdz\s+mi\s+(?P<query>.+)\s+w\s+internecie$",
            r"^sprawdz\s+swieze\s+informacje\s+(?:o\s+)?(?P<query>.+)$",
            r"^porownaj\s+zrodla\s+(?:o\s+)?(?P<query>.+)$",
            r"^znajdz\s+rozwiazanie\s+(?:tego\s+)?bledu\s*:?\s*(?P<query>.+)$",
        ]
        for pattern in normalized_patterns:
            match = re.match(pattern, normalized, flags=re.IGNORECASE)
            if match:
                return _clean(match.group("query"))
        patterns = [
            r"^(?:znajdz|znajdź)\s+mi\s+informacje\s+o\s+(?P<query>.+)$",
            r"^(?:zbadaj|research)\s+(?P<query>.+)$",
        ]
        for pattern in patterns:
            match = re.match(pattern, segment, flags=re.IGNORECASE)
            if match:
                return _clean(match.group("query"))
        return None

    def _extract_current_query(self, segment: str, normalized: str) -> str | None:
        if normalized in {"czy to jest aktualne", "czy to aktualne", "is this current"}:
            return None
        markers = {"dzisiaj", "dzisiejszy", "dzisiejsza", "najnowszy", "najnowsze", "aktualny", "aktualna", "aktualne", "obecnie"}
        if any(marker in normalized.split() for marker in markers) and len(normalized.split()) > 2:
            return _clean(segment)
        return None

    def _extract_note(self, segment: str, normalized: str) -> str | None:
        if normalized in {
            "zapisz to",
            "save this",
            "save that",
            "zapisz to jako notatke",
            "to zapisz jako notatke",
            "mi to zapisz jako notatke",
            "wez mi to zapisz jako notatke",
        }:
            return "to"
        patterns = [
            r"^(?:zapisz|dodaj)\s+notatk\S*\s*:?\s*(?P<content>.+)$",
            r"^(?:zapisz|dodaj)\s+(?:notatke|note)\s*:?\s*(?P<content>.+)$",
            r"^(?:save|add)\s+note\s*:?\s*(?P<content>.+)$",
            r"^notatka\s*:?\s*(?P<content>.+)$",
        ]
        for pattern in patterns:
            match = re.match(pattern, segment, flags=re.IGNORECASE)
            if match:
                return _clean(match.group("content"))
        return None

    def _extract_open_reference(self, normalized: str) -> str | None:
        if normalized in {"otworz to", "open this", "open that"}:
            return "to"
        return None

    def _extract_send_phone(self, segment: str, normalized: str) -> str | None:
        if not any(word in normalized for word in ["telefon", "phone", "android"]):
            if normalized in {"wyslij to", "wy\u015blij to", "send this"}:
                return "to"
            return None
        if normalized in {
            "wyslij to na telefon",
            "wyslij to na androida",
            "wyslij mi na telefon",
            "wyslij na telefon",
            "wyslij na androida",
            "daj to na telefon",
            "daj na telefon",
            "send this to phone",
            "send to phone",
        }:
            return "to"
        patterns = [
            r"^(?:wyslij|wy\u015blij|daj|send)\s+(?P<content>.+?)\s+(?:na|to)\s+(?:telefon|phone|androida|android)$",
            r"^(?P<content>.+?)\s+(?:daj|wyslij|wy\u015blij)\s+na\s+(?:telefon|androida|android)$",
        ]
        for pattern in patterns:
            match = re.match(pattern, segment, flags=re.IGNORECASE)
            if not match:
                continue
            content = _clean(match.group("content"))
            return content if self._looks_like_reference(content) else content
        return None

    def _extract_connector_search(self, segment: str, normalized: str) -> tuple[str, str] | None:
        connector_labels = r"spotify|spotek|music|muzyka|media"
        explicit_patterns = [
            rf"^(?:szukaj|search)\s+(?P<query>.+?)\s+(?:na|in)\s+(?P<connector>{connector_labels})$",
            rf"^(?:wlacz|w\u0142\u0105cz|play|pusc|pu\u015b\u0107)\s+(?P<query>.+?)\s+(?:na|in)\s+(?P<connector>{connector_labels})$",
        ]
        for pattern in explicit_patterns:
            match = re.match(pattern, segment, flags=re.IGNORECASE)
            if not match:
                continue
            connector_id = self._connector_for_target(match.group("connector")) or "media"
            return connector_id, _clean(match.group("query"))

        if re.match(r"^(?:wlacz|w\u0142\u0105cz|play|pusc|pu\u015b\u0107)\s+(?:cos|co\u015b|something)\s+z\s+.+$", segment, flags=re.IGNORECASE):
            query = re.sub(
                r"^(?:wlacz|w\u0142\u0105cz|play|pusc|pu\u015b\u0107)\s+(?:cos|co\u015b|something)\s+z\s+",
                "",
                segment,
                flags=re.IGNORECASE,
            )
            return "spotify", _clean(query)

        if normalized.startswith("spotify search "):
            return "spotify", _clean(segment.split(" ", 2)[2])
        return None

    def _extract_url(self, segment: str) -> str | None:
        match = re.search(r"https?://[^\s]+", segment, flags=re.IGNORECASE)
        if match:
            return match.group(0).rstrip(".,;")
        return None

    def _extract_open_app(self, segment: str, macro_expansion: bool) -> str | None:
        patterns = [
            r"^(?:odpal|otworz|otw\u00f3rz|uruchom|wlacz|w\u0142\u0105cz|start|open|launch)\s+(?P<target>.+)$",
        ]
        for pattern in patterns:
            match = re.match(pattern, segment, flags=re.IGNORECASE)
            if match:
                target = _clean(match.group("target"))
                target = re.sub(r"^(?:mi|prosze|prosz\u0119)\s+", "", target, flags=re.IGNORECASE)
                return target
        if macro_expansion and re.match(r"^[\w .\-\u0105\u0107\u0119\u0142\u0144\u00f3\u015b\u017a\u017c]{2,}$", segment, flags=re.IGNORECASE):
            return segment
        return None

    def _connector_for_target(self, target: str) -> str | None:
        mapping = {
            "spotify": "spotify",
            "spotek": "spotify",
            "spotka": "spotify",
            "music": "media",
            "muzyka": "media",
            "media": "media",
            "discord": "discord",
            "dc": "discord",
            "obs": "obs",
            "obs studio": "obs",
            "vscode": "vscode",
            "vs code": "vscode",
            "visual studio code": "vscode",
            "code": "vscode",
            "game launcher": "game_launcher",
            "launcher gier": "game_launcher",
        }
        return mapping.get(_normalize(target))

    def _extract_close_app(self, segment: str) -> str | None:
        patterns = [
            r"^(?:wylacz|wy\u0142\u0105cz|zamknij|close|quit)\s+(?P<target>.+)$",
        ]
        for pattern in patterns:
            match = re.match(pattern, segment, flags=re.IGNORECASE)
            if match:
                return _clean(match.group("target"))
        return None

    def _extract_negated_close_with_only(self, segment: str, normalized: str) -> tuple[str, str] | None:
        if not normalized.startswith("nie ") or " tylko " not in normalized:
            return None
        match = re.match(
            r"^nie\s+(?:zamykaj|zamknij|wylacz|wy\u0142\u0105cz)\s+(?P<keep>.+?)\s+tylko\s+(?P<close>.+)$",
            segment,
            flags=re.IGNORECASE,
        )
        if not match:
            return None
        keep_target = self.aliases.resolve(_strip_polish_case_suffix(match.group("keep")))
        close_target = self.aliases.resolve(_strip_polish_case_suffix(match.group("close")))
        return keep_target, close_target

    def _split_segments(self, text: str) -> list[str]:
        protected = re.sub(r"https?://[^\s]+", lambda match: match.group(0).replace("&", "%26"), text)
        protected = re.sub(r"\bo i jeszcze\b", " i ", protected, flags=re.IGNORECASE)
        protected = re.sub(r"\bi potem\b", " i ", protected, flags=re.IGNORECASE)
        protected = re.sub(r"\b(?:oraz|and|a takze|a tak\u017ce|jeszcze)\b", " i ", protected, flags=re.IGNORECASE)
        parts = re.split(r"\s+i\s+|[,;]+", protected, flags=re.IGNORECASE)
        return [_clean(part.replace("%26", "&")) for part in parts if _clean(part)]

    def _split_exception_clause(self, text: str) -> tuple[str, list[dict[str, Any]]]:
        match = re.search(r"\bale\s+(?P<exception>nie\s+.+|nic\s+nie\s+.+|bez\s+.+)$", text, flags=re.IGNORECASE)
        if match:
            return _clean(text[: match.start()]), [self._parse_exception(_clean(match.group("exception")))]
        match = re.search(r"\bbez\s+(?P<exception>.+)$", text, flags=re.IGNORECASE)
        if match:
            return _clean(text[: match.start()]), [self._parse_exception(f"bez {_clean(match.group('exception'))}")]
        return text, []

    def _parse_exception(self, text: str) -> dict[str, Any]:
        normalized = _normalize(text)
        if "zamykaj" in normalized or "zamykania" in normalized or "zamknij" in normalized or "close" in normalized:
            target = re.sub(r"^(?:nie|bez)\s+(?:zamykaj|zamykania|zamknij|close)\s+", "", text, flags=re.IGNORECASE)
            return {"type": "keep_app_open", "target": self.aliases.resolve(_strip_polish_case_suffix(target))}
        if "usuwaj" in normalized or "usuwania" in normalized or "delete" in normalized or normalized.startswith("nic nie"):
            return {"type": "forbid_delete", "target": "Downloads"}
        if "glosnosci" in normalized or "volume" in normalized:
            return {"type": "forbid_volume_changes", "target": "plan"}
        cleaned = re.sub(r"^(?:nie|bez)\s+", "", text, flags=re.IGNORECASE)
        return {"type": "negation", "target": cleaned}

    def _with_exceptions(self, action: NcuAction, exceptions: list[dict[str, Any]]) -> NcuAction:
        args = dict(action.args)
        args["exceptions"] = exceptions
        if any(exception.get("type") == "forbid_delete" for exception in exceptions):
            args["forbid_delete"] = True
        if any(exception.get("type") == "forbid_volume_changes" for exception in exceptions):
            args["forbid_volume_changes"] = True
        return NcuAction(
            intent=action.intent,
            target=action.target,
            risk=action.risk,
            requires_confirmation=action.requires_confirmation,
            tool_name=action.tool_name,
            args=args,
            implemented=action.implemented,
            required_confirmation=action.required_confirmation,
            original_text=action.original_text,
        )

    def _exception_action(self, exception: dict[str, Any]) -> NcuAction:
        return NcuAction(
            intent=str(exception.get("type", "exception")),
            target=exception.get("target"),
            risk=RiskLevel.READ_ONLY.value,
            requires_confirmation=False,
            tool_name=None,
            args={"exception": exception},
            implemented=False,
        )

    def _action(
        self,
        intent: str,
        target: str | None,
        risk: RiskLevel,
        tool_name: str | None,
        args: dict[str, Any],
        implemented: bool = True,
    ) -> NcuAction:
        required_confirmation = confirmation_for_risk(risk)
        return NcuAction(
            intent=intent,
            target=target,
            risk=risk.value,
            requires_confirmation=required_confirmation is not None,
            required_confirmation=required_confirmation,
            tool_name=tool_name,
            args=args,
            implemented=implemented,
        )

    def _clarifying_action(
        self,
        intent: str,
        target: str,
        message: str,
        clarification_type: str | None = None,
        choices: list[dict[str, Any]] | None = None,
        voice_fallback: str | None = None,
    ) -> NcuAction:
        return NcuAction(
            intent=intent,
            target=target,
            risk=RiskLevel.LOW_RISK.value,
            requires_confirmation=False,
            tool_name=None,
            args={
                "clarification_question": message,
                "clarification_type": clarification_type,
                "clarification_choices": choices or [],
                "voice_fallback": voice_fallback,
            },
            implemented=False,
        )

    def _strip_filler_prefix(self, segment: str) -> str:
        result = segment.strip()
        patterns = [
            r"^(?:wez|we\u017a|no|moze|mo\u017ce|prosze|prosz\u0119|please)\s+",
            r"^(?:wez|we\u017a)\s+(?:no|moze|mo\u017ce)\s+",
        ]
        changed = True
        while changed:
            changed = False
            for pattern in patterns:
                new = re.sub(pattern, "", result, count=1, flags=re.IGNORECASE).strip()
                if new != result:
                    result = new
                    changed = True
        return result

    def _strip_wake_prefix(self, text: str) -> str:
        result = text.strip()
        patterns = [
            r"^(?:hej|ej|dobra)\s+jarvis\b\s*[,;:]?\s*",
            r"^jarvis\b\s*[,;:]?\s*(?:we\u017a|wez|no)?\s*",
        ]
        changed = True
        while changed:
            changed = False
            for pattern in patterns:
                new = re.sub(pattern, "", result, count=1, flags=re.IGNORECASE).strip()
                if new != result:
                    result = new
                    changed = True
        return result or text.strip()

    def _with_original(self, action: NcuAction, original: str) -> NcuAction:
        return NcuAction(
            intent=action.intent,
            target=action.target,
            risk=action.risk,
            requires_confirmation=action.requires_confirmation,
            tool_name=action.tool_name,
            args=action.args,
            implemented=action.implemented,
            required_confirmation=action.required_confirmation,
            original_text=original,
        )

    def _looks_like_macro(self, target: str) -> bool:
        normalized = _normalize(target)
        return "," in target or " i " in normalized or " and " in normalized or ";" in target

    def _looks_like_reference(self, value: str) -> bool:
        normalized = _normalize(value)
        return normalized in {
            "to",
            "this",
            "that",
            "tamto",
            "ostatnia odpowiedz",
            "schowek",
            "aktualny link",
            "ten link",
            "link",
            "zrodla",
            "źródła",
            "sources",
            "ten drugi",
            "ten drugi wynik",
            "drugi wynik",
        }

    def _detect_language(self, text: str) -> str:
        normalized = _normalize(text)
        polish_markers = {"jarvis", "odpal", "otworz", "zapisz", "wyslij", "telefon", "cofnij"}
        english_markers = {"open", "launch", "save", "send", "phone", "undo", "when i say"}
        polish_score = sum(1 for item in polish_markers if item in normalized)
        english_score = sum(1 for item in english_markers if item in normalized)
        if polish_score > english_score:
            return "pl"
        if english_score > polish_score:
            return "en"
        return "pl" if re.search(r"[\u0105\u0107\u0119\u0142\u0144\u00f3\u015b\u017a\u017c]", text, flags=re.IGNORECASE) else "unknown"

    def _goal_from_actions(self, actions: list[NcuAction]) -> str:
        if len(actions) == 1:
            return actions[0].intent
        return "multi_action"

    def _spoken_response(self, actions: list[NcuAction]) -> str:
        if any(not action.implemented for action in actions):
            return "Czesc planu nie jest jeszcze skonfigurowana."
        if len(actions) == 1:
            action = actions[0]
            if action.intent in {"open_app", "launch_app_connector"}:
                return f"Otwieram {action.target}."
            if action.intent == "create_note":
                return "Zapisuję notatkę."
            if action.intent == "system_status":
                return "Sprawdzam status systemu."
            if action.intent == "undo_last":
                return "Cofam ostatnia odwracalna akcje."
        return "Wykonuje plan."
