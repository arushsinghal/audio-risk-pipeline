from __future__ import annotations

from pathlib import Path
from typing import Any

from .asr import FasterWhisperTranscriber
from .classifier import ThreatClassifier
from .schemas import ThreatResult

_TRANSCRIBER: FasterWhisperTranscriber | None = None
_CLASSIFIER: ThreatClassifier | None = None


def init_worker(config: dict[str, Any]) -> None:
    """Initialize heavy models exactly once per process."""
    global _TRANSCRIBER, _CLASSIFIER

    _TRANSCRIBER = FasterWhisperTranscriber(
        model_size=config["whisper_model_size"],
        device=config["whisper_device"],
        compute_type=config["whisper_compute_type"],
        vad_filter=config["whisper_vad_filter"],
        beam_size=config["whisper_beam_size"],
        language=config["whisper_language"],
    )

    _CLASSIFIER = ThreatClassifier(
        nli_model_name=config["nli_model_name"],
        sentiment_model_name=config["sentiment_model_name"],
        medium_threshold=float(config["medium_threshold"]),
        high_threshold=float(config["high_threshold"]),
    )


def process_audio_file(audio_path: str) -> dict[str, Any]:
    global _TRANSCRIBER, _CLASSIFIER

    if _TRANSCRIBER is None or _CLASSIFIER is None:
        raise RuntimeError("Worker models were not initialized. Run init_worker first.")

    path = Path(audio_path)

    try:
        asr = _TRANSCRIBER.transcribe(str(path))
        decision = _CLASSIFIER.classify(asr.text)

        result = ThreatResult(
            audio_path=str(path),
            transcript=asr.text,
            detected_language=asr.language,
            nli_threat_score=decision.nli_threat_score,
            lexical_threat_score=decision.lexical_threat_score,
            actionability_score=decision.actionability_score,
            final_threat_score=decision.final_threat_score,
            sentiment_label=decision.sentiment_label,
            sentiment_score=decision.sentiment_score,
            threat_label=decision.threat_label,
            threat_confidence=decision.threat_confidence,
            review_required=decision.review_required,
            reasons=decision.reasons,
            error=None,
        )
        return result.to_dict()

    except Exception as exc:
        error_result = ThreatResult(
            audio_path=str(path),
            transcript=None,
            detected_language=None,
            nli_threat_score=None,
            lexical_threat_score=None,
            actionability_score=None,
            final_threat_score=None,
            sentiment_label=None,
            sentiment_score=None,
            threat_label="error",
            threat_confidence=0.0,
            review_required=True,
            reasons=["processing=failed"],
            error=str(exc),
        )
        return error_result.to_dict()
