from __future__ import annotations

from dataclasses import dataclass

from .text_processing import lexical_threat_scoring


@dataclass(slots=True)
class ThreatDecision:
    nli_threat_score: float
    lexical_threat_score: float
    actionability_score: float
    final_threat_score: float
    threat_label: str
    threat_confidence: float
    review_required: bool
    reasons: list[str]
    sentiment_label: str | None
    sentiment_score: float | None


class ThreatClassifier:
    """Hybrid threat classifier using zero-shot NLI + lexical and actionability signals."""

    THREAT_LABEL = "credible threat to Indian national security"
    SAFE_LABEL = "not a threat to Indian national security"

    def __init__(
        self,
        nli_model_name: str,
        sentiment_model_name: str,
        medium_threshold: float,
        high_threshold: float,
    ) -> None:
        from transformers import pipeline

        self._zsc = pipeline(
            "zero-shot-classification",
            model=nli_model_name,
            tokenizer=nli_model_name,
        )

        self._sentiment = pipeline(
            "sentiment-analysis",
            model=sentiment_model_name,
            tokenizer=sentiment_model_name,
        )

        self.medium_threshold = medium_threshold
        self.high_threshold = high_threshold

    def _zero_shot_score(self, text: str) -> float:
        if not text.strip():
            return 0.0

        out = self._zsc(
            text,
            candidate_labels=[self.THREAT_LABEL, self.SAFE_LABEL],
            multi_label=False,
            hypothesis_template="This text is {}.",
        )

        labels = [lbl.lower() for lbl in out["labels"]]
        scores = out["scores"]
        mapping = {labels[idx]: float(scores[idx]) for idx in range(len(labels))}
        return mapping.get(self.THREAT_LABEL.lower(), 0.0)

    def _sentiment_score(self, text: str) -> tuple[str | None, float | None]:
        if not text.strip():
            return None, None

        out = self._sentiment(text[:1000], truncation=True, max_length=256)[0]
        label = str(out.get("label", "")).lower()
        score = float(out.get("score", 0.0))

        label_map = {
            "label_0": "negative",
            "label_1": "neutral",
            "label_2": "positive",
            "negative": "negative",
            "neutral": "neutral",
            "positive": "positive",
        }
        return label_map.get(label, label or None), score

    def classify(self, transcript: str) -> ThreatDecision:
        nli_score = self._zero_shot_score(transcript)
        lexical_score, actionability_score, reasons, gates = lexical_threat_scoring(transcript)

        final_score = (
            0.65 * nli_score
            + 0.25 * lexical_score
            + 0.10 * actionability_score
        )

        if not gates["targeted"] or not gates["harm_intent"]:
            final_score = min(final_score, self.medium_threshold - 0.05)
            reasons.append("gating=missing_india_target_or_harm_intent")

        threat_label = "non_threat"
        review_required = False

        if final_score >= self.high_threshold:
            threat_label = "high_threat"
        elif final_score >= self.medium_threshold:
            threat_label = "threat"
        elif nli_score >= 0.45 or lexical_score >= 0.45:
            review_required = True
            reasons.append("review=borderline_score")

        confidence = final_score
        sentiment_label, sentiment_score = self._sentiment_score(transcript)

        return ThreatDecision(
            nli_threat_score=round(nli_score, 4),
            lexical_threat_score=round(lexical_score, 4),
            actionability_score=round(actionability_score, 4),
            final_threat_score=round(final_score, 4),
            threat_label=threat_label,
            threat_confidence=round(confidence, 4),
            review_required=review_required,
            reasons=reasons,
            sentiment_label=sentiment_label,
            sentiment_score=round(sentiment_score, 4) if sentiment_score is not None else None,
        )
