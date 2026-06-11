from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


@dataclass(frozen=True)
class IntentFrame:
    raw_text: str
    normalized_text: str
    language: str
    user_goal: str
    domain: str
    subdomain: str
    intent_type: str
    confidence: float
    urgency: str
    requested_output: str
    entities: dict[str, Any] = field(default_factory=dict)
    target_apps: list[str] = field(default_factory=list)
    target_files: list[str] = field(default_factory=list)
    target_urls: list[str] = field(default_factory=list)
    requires_web: bool = False
    requires_files: bool = False
    requires_pc_control: bool = False
    requires_model: bool = False
    requires_confirmation: bool = False
    risk_level: str = "READ_ONLY"
    missing_context: list[str] = field(default_factory=list)
    suggested_capabilities: list[str] = field(default_factory=list)
    fallback_strategy: str = ""
    should_remember: bool = False
    memory_candidate: str | None = None
    memory_sensitivity: str = "NONE"
    memory_action: str = "none"
    inferred_context: str = "idle"
    context_evidence: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return {
            "raw_text": self.raw_text,
            "normalized_text": self.normalized_text,
            "language": self.language,
            "user_goal": self.user_goal,
            "domain": self.domain,
            "subdomain": self.subdomain,
            "intent_type": self.intent_type,
            "confidence": self.confidence,
            "urgency": self.urgency,
            "requested_output": self.requested_output,
            "entities": self.entities,
            "target_apps": self.target_apps,
            "target_files": self.target_files,
            "target_urls": self.target_urls,
            "requires_web": self.requires_web,
            "requires_files": self.requires_files,
            "requires_pc_control": self.requires_pc_control,
            "requires_model": self.requires_model,
            "requires_confirmation": self.requires_confirmation,
            "risk_level": self.risk_level,
            "missing_context": self.missing_context,
            "suggested_capabilities": self.suggested_capabilities,
            "fallback_strategy": self.fallback_strategy,
            "should_remember": self.should_remember,
            "memory_candidate": self.memory_candidate,
            "memory_sensitivity": self.memory_sensitivity,
            "memory_action": self.memory_action,
            "inferred_context": self.inferred_context,
            "context_evidence": self.context_evidence,
        }
