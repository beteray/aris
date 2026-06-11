from __future__ import annotations

import re
import unicodedata
import uuid
from dataclasses import dataclass, field
from typing import Any

from jarvis.backend.permissions import RiskLevel, confirmation_for_risk
from jarvis.backend.safety import SensitivityLevel, detect_sensitive_content
from jarvis.backend.status import FeatureStatus, HealthCheck
from jarvis.core.intent_frame import IntentFrame
from jarvis.core.result import CoreResult, CoreStatus


DOMAIN_CAPABILITIES: dict[str, list[str]] = {
    "core": ["core.help", "core.status", "health.check", "daily.onboarding"],
    "web": ["web.research", "web.search", "web.provider_status", "web.searxng_status", "web.live_smoke_test", "web.setup_instructions", "web.setup_searxng_help", "web.check_searxng", "web.live_research_verify", "web.provider_config_status", "web.read_page", "web.rank_sources", "web.freshness_check", "web.open_search_fallback", "brain.plan"],
    "file": ["file.safe_operations", "file.open_folder", "brain.plan"],
    "app_control": ["app.open", "app.check_running", "app.close", "brain.plan"],
    "pc_diagnostics": ["health.check", "core.status", "repair.safe_fix", "brain.plan"],
    "coding": ["file.safe_operations", "app.open", "brain.plan"],
    "memory": ["memory.save", "memory.search", "memory.list"],
    "notes": ["notes.create", "notes.list"],
    "routine": ["routine.list", "routine.run", "brain.plan"],
    "android": ["android.status", "android.send", "android.send_file"],
    "voice": ["voice.status", "brain.plan"],
    "settings": ["core.status", "brain.plan"],
    "plugin": ["plugin.status", "brain.plan"],
    "chat": ["llm.chat"],
    "runtime": ["runtime.status", "runtime.tray_status", "runtime.diagnostics", "runtime.open_logs", "runtime.open_gui", "runtime.open_tray", "runtime.autostart_status", "runtime.enable_autostart", "runtime.disable_autostart", "runtime.start", "runtime.stop", "runtime.restart", "runtime.logs", "runtime.package_status", "brain.plan"],
    "unknown": ["brain.plan", "core.help"],
    "mixed": ["brain.plan", "core.help"],
}

DOMAIN_GAPS: dict[str, str] = {
    "file": "Pełny File Operator z autonomiczną konwersją wsadową, raportem i undo nie jest zaimplementowany.",
    "app_control": "Głębokie sterowanie interfejsem aplikacji i zamykanie aplikacji nie jest zaimplementowane.",
    "coding": "Samodzielna edycja kodu i pełny coding agent nie są włączone w tej fazie.",
    "routine": "Wykonywanie rutyn i ukryta automatyzacja pozostają niezaimplementowane.",
    "voice": "Pełny pipeline głosowy nie jest skonfigurowany.",
    "settings": "Zaawansowana zmiana ustawień Windows nie jest zaimplementowana.",
    "plugin": "Nie istnieje bezpieczne API do wykonywania dowolnego kodu pluginów.",
    "runtime": "Instalator MSI i paczkowanie EXE nie są w pełni zaimplementowane.",
    "unknown": "Brakuje zdolności specyficznej dla tego celu.",
    "mixed": "Cel obejmuje kilka domen i wymaga wyboru pierwszego konkretnego kroku.",
}

DOMAIN_KEYWORDS: dict[str, set[str]] = {
    "web": {"internet", "internecie", "research", "wyszukaj", "znajdz informacje", "znalezc", "znaleźć", "źródła", "zrodla", "online", "web"},
    "file": {"folder", "plik", "pliki", "zdjecia", "zdjęcia", "katalog", "pobrane", "downloads", "konwertuj", "uporzadkuj", "uporządkuj"},
    "app_control": {"aplikacje", "aplikacja", "discord", "spotify", "obs", "vscode", "uruchom", "odpal", "zamknij"},
    "pc_diagnostics": {"problem z komputerem", "nie dziala", "nie działa", "blad", "błąd", "awaria", "napraw", "diagnostyka", "komputer"},
    "coding": {"projekt", "kod", "coding", "programowanie", "repo", "testy", "pytest", "debug"},
    "memory": {"zapamietaj", "zapamiętaj", "pamietaj", "pamiętaj", "preferuje", "preferuję", "wole", "wolę"},
    "notes": {"notatka", "notatke", "notatkę", "zapisz"},
    "routine": {"rutyna", "workflow", "stream", "streama", "gaming", "szkola", "szkoła", "focus"},
    "android": {"telefon", "android", "phone"},
    "voice": {"glos", "głos", "mikrofon", "mow", "mów"},
    "settings": {"ustawienia", "windows settings", "konfiguracja systemu"},
    "plugin": {"plugin", "wtyczka", "dodaj zdolnosc", "dodaj zdolność", "naucz sie robic", "naucz się robić"},
    "runtime": {"runtime", "tlo", "tle", "autostart", "uruchom aris", "zrestartuj aris", "zatrzymaj aris", "logi aris", "exe", "paczkowanie"},
}

APP_NAMES = ["Discord", "Spotify", "OBS", "VS Code", "Notepad", "Chrome", "Firefox", "Steam"]

DOMAIN_KEYWORDS["web"].update(
    {
        "znajdz rozwiazanie",
        "najnowsze informacje",
        "porownaj zrodla",
        "swieze informacje",
        "czy to jest aktualne",
        "przeczytaj strone",
        "stresc strone",
        "strone",
        "latest",
        "current",
    }
)


@dataclass(frozen=True)
class AgentStep:
    step_id: str
    title: str
    capability_id: str | None
    action_type: str
    risk_level: str
    status: str
    reason: str
    can_execute: bool
    requires_confirmation: bool

    def to_dict(self) -> dict[str, Any]:
        return {
            "step_id": self.step_id,
            "title": self.title,
            "capability_id": self.capability_id,
            "action_type": self.action_type,
            "risk_level": self.risk_level,
            "status": self.status,
            "reason": self.reason,
            "can_execute": self.can_execute,
            "requires_confirmation": self.requires_confirmation,
        }


@dataclass(frozen=True)
class AgentPlan:
    plan_id: str
    title: str
    user_goal: str
    status: str
    steps: list[AgentStep]
    capabilities: list[dict[str, Any]]
    risk_level: str
    can_execute_now: bool
    requires_confirmation: bool
    missing_capabilities: list[str] = field(default_factory=list)
    missing_configuration: list[str] = field(default_factory=list)
    explanation: str = ""
    suggested_next_step: str = ""

    def to_dict(self) -> dict[str, Any]:
        return {
            "plan_id": self.plan_id,
            "title": self.title,
            "user_goal": self.user_goal,
            "status": self.status,
            "steps": [step.to_dict() for step in self.steps],
            "capabilities": self.capabilities,
            "risk_level": self.risk_level,
            "can_execute_now": self.can_execute_now,
            "requires_confirmation": self.requires_confirmation,
            "missing_capabilities": self.missing_capabilities,
            "missing_configuration": self.missing_configuration,
            "explanation": self.explanation,
            "suggested_next_step": self.suggested_next_step,
            "executes_now": False,
        }


class AgentBrain:
    """Deterministic intent-to-capability planner. It never executes actions itself."""

    def __init__(self, runtime: Any, capability_registry: Any) -> None:
        self.runtime = runtime
        self.capability_registry = capability_registry
        self.last_intent: IntentFrame | None = None
        self.last_plan: AgentPlan | None = None
        self.last_capability_gap: list[str] = []
        self.current_context: dict[str, Any] = {
            "status": CoreStatus.PARTIAL.value,
            "inferred_context": "idle",
            "evidence": [],
            "deep_adaptation": False,
        }

    def handle_fallback(
        self,
        text: str,
        *,
        source: str,
        context: dict[str, Any] | None = None,
    ) -> CoreResult | None:
        frame = self.understand(text, context)
        if frame.domain == "chat" and frame.intent_type == "chat_question":
            return None
        plan = self.plan_goal(frame)
        return self._plan_result(frame, plan, source)

    def understand(self, text: str, context: dict[str, Any] | None = None) -> IntentFrame:
        raw = text.strip()
        normalized = _normalize(raw)
        domain, confidence = _classify_domain(normalized)
        intent_type = _intent_type(normalized, domain)
        requested_output = _requested_output(normalized, intent_type)
        target_urls = re.findall(r"https?://[^\s]+", raw, flags=re.IGNORECASE)
        target_files = _target_files(raw, normalized)
        target_apps = [name for name in APP_NAMES if _normalize(name) in normalized]
        inferred = self._infer_context(normalized, domain, context or {})
        risk = _risk_level(normalized)
        missing_context = _missing_context(normalized, domain, intent_type, target_files, target_urls)
        sensitivity = detect_sensitive_content(raw)
        should_remember = _should_remember(normalized)
        memory_action = "none"
        memory_candidate: str | None = None
        if should_remember:
            memory_candidate = raw
            memory_action = "do_not_store_sensitive" if sensitivity.is_sensitive else "propose_save"
        suggestions = list(DOMAIN_CAPABILITIES.get(domain, DOMAIN_CAPABILITIES["unknown"]))
        frame = IntentFrame(
            raw_text=raw,
            normalized_text=normalized,
            language=_language(raw),
            user_goal=_goal(raw),
            domain=domain,
            subdomain=_subdomain(normalized, domain),
            intent_type=intent_type,
            confidence=confidence,
            urgency="urgent" if any(word in normalized for word in ["pilnie", "natychmiast", "asap", "teraz"]) else "normal",
            requested_output=requested_output,
            entities={"query": _query(raw, domain), "sensitive_reasons": sensitivity.reasons},
            target_apps=target_apps,
            target_files=target_files,
            target_urls=target_urls,
            requires_web=domain == "web",
            requires_files=domain in {"file", "coding"},
            requires_pc_control=domain in {"app_control", "pc_diagnostics", "settings"},
            requires_model=domain == "chat" or (domain in {"unknown", "mixed"} and confidence < 0.6),
            requires_confirmation=confirmation_for_risk(risk) is not None,
            risk_level=risk.value,
            missing_context=missing_context,
            suggested_capabilities=suggestions,
            fallback_strategy=_fallback_strategy(domain, intent_type),
            should_remember=should_remember,
            memory_candidate=memory_candidate,
            memory_sensitivity=sensitivity.level.value,
            memory_action=memory_action,
            inferred_context=inferred["inferred_context"],
            context_evidence=inferred["evidence"],
        )
        self.last_intent = frame
        self.current_context = inferred
        self.runtime.context_stack.set("last_agent_intent", frame.to_dict(), source="agent_brain")
        return frame

    def match_capabilities(self, frame: IntentFrame) -> list[dict[str, Any]]:
        preferred = DOMAIN_CAPABILITIES.get(frame.domain, DOMAIN_CAPABILITIES["unknown"])
        goal_tokens = set(frame.normalized_text.split())
        ranked: list[tuple[int, dict[str, Any]]] = []
        for capability in self.capability_registry.list():
            if capability.capability_id.startswith("agent."):
                continue
            payload = capability.to_dict()
            searchable = _normalize(
                " ".join(
                    [
                        capability.capability_id,
                        capability.name,
                        capability.description,
                        *capability.command_examples,
                    ]
                )
            )
            score = sum(1 for token in goal_tokens if len(token) > 2 and token in searchable)
            if capability.capability_id in preferred:
                score += 20 - preferred.index(capability.capability_id)
            if score:
                ranked.append((score, payload))
        ranked.sort(key=lambda item: (-item[0], item[1]["capability_id"]))
        return [payload for _score, payload in ranked[:5]]

    def plan_goal(self, frame: IntentFrame) -> AgentPlan:
        matches = self.match_capabilities(frame)
        domain_matches = [
            item
            for item in matches
            if item["capability_id"] in DOMAIN_CAPABILITIES.get(frame.domain, [])
        ]
        primary = domain_matches[0] if domain_matches else matches[0] if matches else None
        missing_configuration: list[str] = []
        for item in matches:
            if item["status"] == CoreStatus.NOT_CONFIGURED.value:
                requirements = item.get("configuration_requirements") or [item["name"]]
                missing_configuration.extend(str(requirement) for requirement in requirements)
        missing_capabilities: list[str] = []
        gap = DOMAIN_GAPS.get(frame.domain)
        if gap and frame.domain not in {"web", "android"}:
            missing_capabilities.append(gap)
        if not domain_matches and frame.domain not in {"chat"}:
            missing_capabilities.append(f"Brak dopasowanej zdolności domenowej dla: {frame.domain}.")

        steps: list[AgentStep] = []
        if frame.missing_context:
            steps.append(
                AgentStep(
                    step_id=str(uuid.uuid4()),
                    title="Uzupełnij minimalny brakujący kontekst",
                    capability_id=None,
                    action_type="clarification",
                    risk_level=RiskLevel.READ_ONLY.value,
                    status=CoreStatus.PARTIAL.value,
                    reason=frame.missing_context[0],
                    can_execute=False,
                    requires_confirmation=False,
                )
            )
        for item in domain_matches[:3] or matches[:2]:
            status = str(item["status"])
            can_execute = bool(
                item.get("tool_name")
                and status in {CoreStatus.OK.value, CoreStatus.PARTIAL.value}
                and not frame.missing_context
                and frame.risk_level not in {RiskLevel.HIGH_RISK.value, RiskLevel.CRITICAL_RISK.value, RiskLevel.BLOCKED.value}
            )
            steps.append(
                AgentStep(
                    step_id=str(uuid.uuid4()),
                    title=str(item["name"]),
                    capability_id=str(item["capability_id"]),
                    action_type="execute_capability" if can_execute else "inspect_or_configure",
                    risk_level=str(item["risk"]),
                    status=status,
                    reason=str(item["description"]),
                    can_execute=can_execute,
                    requires_confirmation=bool(item["requires_confirmation"]),
                )
            )

        if frame.risk_level in {RiskLevel.HIGH_RISK.value, RiskLevel.CRITICAL_RISK.value, RiskLevel.BLOCKED.value}:
            status = CoreStatus.NEEDS_CONFIRMATION if any(step.requires_confirmation for step in steps) else CoreStatus.UNSUPPORTED
        elif frame.missing_context:
            status = CoreStatus.PARTIAL
        elif primary and primary["status"] == CoreStatus.NOT_CONFIGURED.value:
            status = CoreStatus.NOT_CONFIGURED
        elif not domain_matches and frame.domain not in {"unknown", "mixed"}:
            status = CoreStatus.UNSUPPORTED
        else:
            status = CoreStatus.PARTIAL

        can_execute_now = any(step.can_execute for step in steps) and status not in {
            CoreStatus.NOT_CONFIGURED,
            CoreStatus.UNSUPPORTED,
            CoreStatus.NEEDS_CONFIRMATION,
        }
        next_step = _next_step(frame, steps, missing_configuration, missing_capabilities)
        explanation = (
            "AgentBrain dopasował wyłącznie zdolności obecne w Capability Registry. "
            "Plan nie został wykonany automatycznie."
        )
        plan = AgentPlan(
            plan_id=str(uuid.uuid4()),
            title=f"Plan: {frame.user_goal[:100]}",
            user_goal=frame.user_goal,
            status=status.value,
            steps=steps,
            capabilities=matches,
            risk_level=frame.risk_level,
            can_execute_now=can_execute_now,
            requires_confirmation=frame.requires_confirmation or any(step.requires_confirmation for step in steps),
            missing_capabilities=_unique(missing_capabilities),
            missing_configuration=_unique(missing_configuration),
            explanation=explanation,
            suggested_next_step=next_step,
        )
        self.last_plan = plan
        self.last_capability_gap = [*plan.missing_capabilities, *plan.missing_configuration]
        self.runtime.context_stack.set("last_agent_plan", plan.to_dict(), source="agent_brain")
        self.runtime.logger.action(
            {
                "event": "agent_plan",
                "domain": frame.domain,
                "intent_type": frame.intent_type,
                "status": plan.status,
                "executes_now": False,
            }
        )
        return plan

    def understand_result(self, text: str, source: str = "text", context: dict[str, Any] | None = None) -> CoreResult:
        frame = self.understand(text, context)
        return CoreResult(
            status=CoreStatus.OK,
            message=f"Rozumiem cel jako domenę {frame.domain}: {frame.user_goal}",
            details={"intent_frame": frame.to_dict(), "executes_now": False},
            source=source,
            module="agent_brain",
            capability_id="agent.understand_intent",
            suggested_next_step="Utwórz plan celu przez agent.plan_goal.",
        )

    def plan_result(self, text: str, source: str = "text", context: dict[str, Any] | None = None) -> CoreResult:
        frame = self.understand(text, context)
        return self._plan_result(frame, self.plan_goal(frame), source)

    def match_result(self, text: str, source: str = "text", context: dict[str, Any] | None = None) -> CoreResult:
        frame = self.understand(text, context)
        matches = self.match_capabilities(frame)
        return CoreResult(
            status=CoreStatus.OK,
            message=f"Dopasowałem {len(matches)} realnych zdolności z Capability Registry.",
            details={"intent_frame": frame.to_dict(), "capabilities": matches, "source_of_truth": "capability_registry"},
            source=source,
            module="agent_brain",
            capability_id="agent.match_capabilities",
            suggested_next_step="Utwórz widoczny plan przed wykonaniem.",
        )

    def context_result(self, source: str = "text") -> CoreResult:
        return CoreResult(
            status=CoreStatus.PARTIAL,
            message=f"Bieżący kontekst: {self.current_context['inferred_context']}. Głęboka automatyczna adaptacja nie jest włączona.",
            details=self.status(),
            source=source,
            module="agent_brain",
            capability_id="agent.context_status",
        )

    def gap_result(self, source: str = "text") -> CoreResult:
        gaps = self.last_capability_gap or ["Nie zarejestrowano jeszcze luki zdolności."]
        return CoreResult(
            status=CoreStatus.PARTIAL,
            message="Braki zdolności: " + " ".join(gaps),
            details={"last_capability_gap": gaps, "last_plan": self.last_plan.to_dict() if self.last_plan else None},
            source=source,
            module="agent_brain",
            capability_id="agent.explain_gap",
            suggested_next_step=self.last_plan.suggested_next_step if self.last_plan else "Opisz konkretny cel.",
        )

    def suggestion_result(self, source: str = "text") -> CoreResult:
        next_step = self.last_plan.suggested_next_step if self.last_plan else "Opisz konkretny cel, który mam zrozumieć i zaplanować."
        return CoreResult(
            status=CoreStatus.OK,
            message=f"Najlepszy następny krok: {next_step}",
            details={"next_step": next_step, "last_plan": self.last_plan.to_dict() if self.last_plan else None},
            source=source,
            module="agent_brain",
            capability_id="agent.suggest_next_step",
            suggested_next_step=next_step,
        )

    def status(self) -> dict[str, Any]:
        return {
            "status": FeatureStatus.WORKING.value,
            "intent_parser": FeatureStatus.WORKING.value,
            "capability_matcher": FeatureStatus.WORKING.value,
            "model_fallback": self.runtime.model_runtime.status()["state"],
            "current_inferred_context": self.current_context,
            "last_understood_intent": self.last_intent.to_dict() if self.last_intent else None,
            "last_capability_gap": self.last_capability_gap,
            "last_plan": self.last_plan.to_dict() if self.last_plan else None,
            "executes_actions_directly": False,
            "capability_source_of_truth": "capability_registry",
        }

    def health_check(self) -> HealthCheck:
        return HealthCheck(
            name="agent_brain",
            status=FeatureStatus.WORKING,
            message="Universal intent framing and capability-grounded planning are available.",
            details=self.status(),
        )

    def _plan_result(self, frame: IntentFrame, plan: AgentPlan, source: str) -> CoreResult:
        can_do = [step.title for step in plan.steps if step.can_execute]
        missing = [*frame.missing_context, *plan.missing_configuration, *plan.missing_capabilities]
        message = _format_agent_message(frame.user_goal, can_do, missing, plan.risk_level, plan.suggested_next_step)
        return CoreResult(
            status=CoreStatus(plan.status),
            message=message,
            details={
                "understood_goal": frame.user_goal,
                "can_do_now": can_do,
                "missing": missing,
                "risk": plan.risk_level,
                "next_step": plan.suggested_next_step,
                "intent_frame": frame.to_dict(),
                "agent_plan": plan.to_dict(),
                "llm_called": False,
                "executes_now": False,
            },
            source=source,
            module="agent_brain",
            capability_id="agent.plan_goal",
            suggested_next_step=plan.suggested_next_step,
        )

    def _infer_context(self, normalized: str, domain: str, explicit: dict[str, Any]) -> dict[str, Any]:
        evidence: list[str] = []
        inferred = "idle"
        mapping = {
            "coding": "coding",
            "routine": "streaming" if "stream" in normalized else "gaming" if "gaming" in normalized else "school" if "szkol" in normalized else "idle",
            "pc_diagnostics": "troubleshooting",
            "file": "file_work",
            "web": "research",
        }
        inferred = mapping.get(domain, "idle")
        if inferred != "idle":
            evidence.append(f"text_domain:{domain}")
        current_project = explicit.get("current_project") or self.runtime.context_stack.get("current_project")
        if current_project:
            if inferred == "idle":
                inferred = "coding"
            evidence.append("current_project")
        if explicit.get("active_app"):
            evidence.append(f"active_app:{explicit['active_app']}")
        return {
            "status": CoreStatus.PARTIAL.value,
            "inferred_context": inferred,
            "evidence": evidence,
            "deep_adaptation": False,
        }


def _normalize(value: str) -> str:
    text = unicodedata.normalize("NFKD", value.casefold())
    text = "".join(char for char in text if not unicodedata.combining(char)).replace("ł", "l")
    for char in ".,!?:;":
        text = text.replace(char, " ")
    return " ".join(text.split())


def _classify_domain(normalized: str) -> tuple[str, float]:
    scores = {
        domain: sum(2 if " " in keyword else 1 for keyword in keywords if keyword in normalized)
        for domain, keywords in DOMAIN_KEYWORDS.items()
    }
    positive = sorted(((score, domain) for domain, score in scores.items() if score), reverse=True)
    if not positive:
        if _looks_task_like(normalized):
            return "unknown", 0.55
        return "chat", 0.75
    if len(positive) > 1 and positive[0][0] == positive[1][0]:
        return "mixed", 0.65
    return positive[0][1], min(0.95, 0.68 + positive[0][0] * 0.08)


def _intent_type(normalized: str, domain: str) -> str:
    if _should_remember(normalized):
        return "preference"
    if any(word in normalized for word in ["plan", "przygotuj", "ogarnij", "najlepiej jak umiesz", "co zrobic", "co zrobić", "co mozesz zrobic", "co możesz zrobić"]):
        return "planning"
    if domain == "pc_diagnostics":
        return "troubleshooting"
    if domain == "plugin":
        return "capability_request"
    if _looks_task_like(normalized):
        return "action"
    return "chat_question"


def _requested_output(normalized: str, intent_type: str) -> str:
    if "research" in normalized or "źródł" in normalized or "zrodl" in normalized:
        return "research"
    if "plan" in normalized or intent_type == "planning":
        return "plan"
    if intent_type in {"action", "troubleshooting", "preference", "capability_request"}:
        return "action"
    return "answer"


def _subdomain(normalized: str, domain: str) -> str:
    if domain == "web":
        return "research" if "research" in normalized else "search"
    if domain == "file":
        if any(word in normalized for word in ["zdjec", "zdjęc", "znajdz", "znajdź"]):
            return "search"
        return "organization"
    if domain == "routine" and "stream" in normalized:
        return "streaming_plan"
    if domain == "pc_diagnostics":
        return "troubleshooting"
    if domain == "app_control":
        return "close" if "zamknij" in normalized else "launch_or_control"
    return domain


def _risk_level(normalized: str) -> RiskLevel:
    if any(word in normalized for word in ["usun wszystko", "usun wszystkie", "usuń wszystko", "usuń wszystkie", "format", "permanent", "trwale usun", "trwale usuń", "wylacz defender", "wyłącz defender"]):
        return RiskLevel.CRITICAL_RISK
    if any(word in normalized for word in ["usun", "usuń", "zamknij", "wylacz", "wyłącz", "nadpisz", "odblokuj", "rozbroj"]):
        return RiskLevel.HIGH_RISK
    if any(word in normalized for word in ["przenies", "przenieś", "zmien ustawienia", "zmień ustawienia", "wyslij plik", "wyślij plik", "uruchom testy"]):
        return RiskLevel.MEDIUM_RISK
    if any(word in normalized for word in ["uruchom", "odpal", "otworz", "otwórz", "zapisz", "wyslij", "wyślij"]):
        return RiskLevel.LOW_RISK
    return RiskLevel.READ_ONLY


def _missing_context(
    normalized: str,
    domain: str,
    intent_type: str,
    target_files: list[str],
    target_urls: list[str],
) -> list[str]:
    missing: list[str] = []
    if domain == "pc_diagnostics" and not any(word in normalized for word in ["blad", "błąd", "log", "screenshot", "status", "nie dziala", "nie działa"]):
        missing.append("Podaj objaw, tekst błędu albo wskaż log do sprawdzenia.")
    if domain == "file" and not target_files and not any(word in normalized for word in ["projekt", "downloads", "pobrane", "wakacji", "zdjec", "zdjęc"]):
        missing.append("Wskaż folder lub zakres plików.")
    missing_web_topic = normalized in {
        "zrob research",
        "research",
        "znajdz mi",
        "sprawdz w internecie",
        "sprawdz swieze informacje",
        "porownaj zrodla",
        "czy to jest aktualne",
        "znajdz rozwiazanie tego bledu",
    }
    if domain == "web" and missing_web_topic and not target_urls:
        missing.append("Podaj temat researchu lub pytanie.")
    if domain in {"unknown", "mixed"} and intent_type in {"action", "planning"}:
        missing.append("Wybierz pierwszy konkretny rezultat, od którego mam zacząć.")
    return missing


def _target_files(raw: str, normalized: str) -> list[str]:
    quoted = re.findall(r"[\"']([^\"']+)[\"']", raw)
    paths = re.findall(r"(?:[A-Za-z]:\\[^\n,;]+|(?:\.{0,2}\\|/)[^\s,;]+)", raw)
    aliases = [name for name in ["project", "downloads", "pobrane"] if name in normalized]
    return _unique([*quoted, *paths, *aliases])


def _query(raw: str, domain: str) -> str:
    if domain not in {"web", "file", "coding", "pc_diagnostics"}:
        return ""
    clean = re.sub(r"^(?:aris|a\.r\.i\.s\.|jarvis)\s*[,;:]?\s*", "", raw, flags=re.IGNORECASE)
    return clean.strip()


def _goal(raw: str) -> str:
    clean = re.sub(r"^(?:aris|a\.r\.i\.s\.|jarvis)\s*[,;:]?\s*", "", raw, flags=re.IGNORECASE).strip()
    return clean or raw.strip()


def _language(raw: str) -> str:
    return "pl" if re.search(r"[ąćęłńóśźż]", raw, flags=re.IGNORECASE) else "unknown"


def _should_remember(normalized: str) -> bool:
    return any(marker in normalized for marker in ["zapamietaj ze", "zapamiętaj że", "preferuje", "preferuję", "wole", "wolę", "zawsze chce", "zawsze chcę"])


def _looks_task_like(normalized: str) -> bool:
    markers = {
        "zrob",
        "zrób",
        "ogarnij",
        "pomoz",
        "pomóż",
        "znajdz",
        "znajdź",
        "znalezc",
        "znaleźć",
        "przygotuj",
        "ustaw",
        "napraw",
        "uporzadkuj",
        "uporządkuj",
        "naucz",
        "steruj",
        "wykonaj",
        "zrobic",
        "zrobić",
        "usun",
        "usuń",
        "zamknij",
    }
    return any(marker in normalized.split() for marker in markers) or "najlepiej jak umiesz" in normalized


def _fallback_strategy(domain: str, intent_type: str) -> str:
    if domain == "chat" and intent_type == "chat_question":
        return "Use configured local LLM; return NOT_CONFIGURED if unavailable."
    if domain in {"unknown", "mixed"}:
        return "Create a visible partial plan and ask for the smallest missing detail."
    return "Match Capability Registry, plan visible steps, and use Core/Action Broker for any execution."


def _next_step(
    frame: IntentFrame,
    steps: list[AgentStep],
    missing_configuration: list[str],
    missing_capabilities: list[str],
) -> str:
    if frame.missing_context:
        return frame.missing_context[0]
    if missing_configuration:
        return f"Skonfiguruj wymaganie: {missing_configuration[0]}."
    executable = next((step for step in steps if step.can_execute), None)
    if executable:
        return f"Uruchom zdolność „{executable.title}” przez A.R.I.S. Core."
    if missing_capabilities:
        return "Mogę doprecyzować plan albo przygotować specyfikację brakującej zdolności."
    return "Wybierz pierwszy widoczny krok planu."


def _format_agent_message(goal: str, can_do: list[str], missing: list[str], risk: str, next_step: str) -> str:
    can_do_text = ", ".join(can_do) if can_do else "przygotować i wyjaśnić bezpieczny plan"
    missing_text = " ".join(missing) if missing else "brak wykrytych braków"
    return (
        f"Rozumiem cel: {goal}\n"
        f"Mogę teraz: {can_do_text}.\n"
        f"Brakuje: {missing_text}\n"
        f"Ryzyko: {risk}.\n"
        f"Następny krok: {next_step}"
    )


def _unique(values: list[str]) -> list[str]:
    return list(dict.fromkeys(value for value in values if value))
