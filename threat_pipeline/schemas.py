from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any


@dataclass(slots=True)
class ThreatResult:
    audio_path: str
    transcript: str | None
    detected_language: str | None

    nli_threat_score: float | None
    lexical_threat_score: float | None
    actionability_score: float | None
    final_threat_score: float | None

    sentiment_label: str | None
    sentiment_score: float | None

    threat_label: str
    threat_confidence: float
    review_required: bool

    reasons: list[str] = field(default_factory=list)
    error: str | None = None

    def to_dict(self) -> dict[str, Any]:
        payload = asdict(self)
        payload["reasons"] = " | ".join(self.reasons)
        return payload
