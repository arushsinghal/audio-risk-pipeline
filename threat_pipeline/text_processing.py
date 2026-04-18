from __future__ import annotations

import re
import unicodedata

_TRANSLIT_TOKEN_MAP = {
    "bharat": "india",
    "hindustan": "india",
    "hindostan": "india",
    "hindustaan": "india",
    "seema": "border",
    "sarhad": "border",
    "sena": "army",
    "fauj": "army",
    "hamla": "attack",
    "aakraman": "attack",
    "akraman": "attack",
    "visphot": "blast",
    "dhamaka": "blast",
    "ghuspaith": "infiltrate",
    "jasoosi": "espionage",
    "aatank": "terror",
    "atank": "terror",
    "hathiyar": "weapon",
    "asla": "weapon",
    "mat": "not",
    "nahi": "not",
    "nahin": "not",
}

_DEVANAGARI_TOKEN_MAP = {
    "भारत": "india",
    "हिंदुस्तान": "india",
    "सीमा": "border",
    "सरहद": "border",
    "सेना": "army",
    "हमला": "attack",
    "आक्रमण": "attack",
    "विस्फोट": "blast",
    "धमाका": "blast",
    "घुसपैठ": "infiltrate",
    "जासूसी": "espionage",
    "आतंक": "terror",
    "हथियार": "weapon",
    "मत": "not",
    "नहीं": "not",
    "ना": "not",
}

_INTENT_WEIGHTS = {
    "attack": 1.0,
    "blast": 1.0,
    "bomb": 1.0,
    "explode": 0.9,
    "kill": 0.8,
    "assassinate": 1.0,
    "infiltrate": 0.9,
    "espionage": 0.8,
    "sabotage": 0.9,
    "hack": 0.6,
    "terror": 0.8,
    "weapon": 0.6,
    "arms": 0.6,
    "ammo": 0.6,
}

_TARGET_WEIGHTS = {
    "india": 1.0,
    "army": 0.9,
    "navy": 0.9,
    "military": 0.9,
    "bsf": 0.8,
    "crpf": 0.8,
    "border": 0.8,
    "parliament": 1.0,
    "embassy": 0.8,
    "intelligence": 0.8,
    "nuclear": 1.0,
    "missile": 0.9,
    "airport": 0.6,
    "railway": 0.5,
}

_THREAT_PHRASES = {
    "attack india": 1.0,
    "harm india": 1.0,
    "hit india": 0.9,
    "target india": 1.0,
    "bomb india": 1.0,
    "attack army": 0.9,
    "attack border": 0.8,
    "blow up": 0.8,
    "plant bomb": 0.9,
    "cyber attack": 0.8,
}

_ACTIONABILITY_PHRASES = {
    "how to": 1.0,
    "plan attack": 1.0,
    "when to attack": 0.9,
    "where to attack": 0.9,
    "cross border": 0.8,
    "inside india": 0.6,
    "detonate": 0.8,
    "explosive material": 0.8,
}

_BENIGN_CONTEXT = {
    "prevent attack",
    "stop attack",
    "counter terror",
    "anti terror",
    "news report",
    "reported that",
    "police arrested",
    "security drill",
    "mock drill",
    "history lesson",
    "movie scene",
    "fictional story",
}

_NEGATION_PATTERNS = (
    r"\bdo not attack\b",
    r"\bdont attack\b",
    r"\bnever attack\b",
    r"\bavoid attack\b",
    r"\battack mat\b",
    r"\bnot attack\b",
)


def normalize_for_security(text: str) -> tuple[str, list[str]]:
    cleaned = unicodedata.normalize("NFKD", text.lower())
    cleaned = "".join(ch for ch in cleaned if not unicodedata.combining(ch))

    for source, target in _DEVANAGARI_TOKEN_MAP.items():
        cleaned = cleaned.replace(source, f" {target} ")

    cleaned = re.sub(r"[^a-z0-9\s]", " ", cleaned)
    cleaned = re.sub(r"\s+", " ", cleaned).strip()

    tokens = [_TRANSLIT_TOKEN_MAP.get(tok, tok) for tok in cleaned.split() if tok]
    return " ".join(tokens), tokens


def _phrase_score(text: str, mapping: dict[str, float]) -> tuple[float, list[str]]:
    hits: list[str] = []
    score = 0.0
    for phrase, weight in mapping.items():
        if re.search(r"\b" + re.escape(phrase) + r"\b", text):
            score += weight
            hits.append(phrase)
    return score, hits


def _token_score(tokens: list[str], mapping: dict[str, float]) -> tuple[float, list[str]]:
    uniq = sorted(set(tokens))
    hits = [tok for tok in uniq if tok in mapping]
    score = sum(mapping[t] for t in hits)
    return score, hits


def lexical_threat_scoring(text: str) -> tuple[float, float, list[str], dict[str, bool]]:
    normalized, tokens = normalize_for_security(text)
    if not tokens:
        return 0.0, 0.0, [], {"targeted": False, "harm_intent": False, "benign": False}

    intent_score, intent_hits = _token_score(tokens, _INTENT_WEIGHTS)
    target_score, target_hits = _token_score(tokens, _TARGET_WEIGHTS)
    phrase_score, phrase_hits = _phrase_score(normalized, _THREAT_PHRASES)
    action_score, action_hits = _phrase_score(normalized, _ACTIONABILITY_PHRASES)

    benign_score, benign_hits = _phrase_score(normalized, {x: 1.0 for x in _BENIGN_CONTEXT})
    negation_hit = any(re.search(pattern, normalized) for pattern in _NEGATION_PATTERNS)

    raw_lexical = intent_score + target_score + phrase_score
    lexical = min(1.0, raw_lexical / 4.0)
    actionability = min(1.0, action_score / 2.0)

    if benign_score > 0:
        lexical = max(0.0, lexical - min(0.5, 0.2 * benign_score))
    if negation_hit:
        lexical = max(0.0, lexical - 0.4)

    reasons: list[str] = []
    if phrase_hits:
        reasons.append("threat_phrases=" + ", ".join(phrase_hits[:5]))
    if intent_hits:
        reasons.append("intent_terms=" + ", ".join(intent_hits[:8]))
    if target_hits:
        reasons.append("target_terms=" + ", ".join(target_hits[:8]))
    if action_hits:
        reasons.append("actionability=" + ", ".join(action_hits[:6]))
    if benign_hits:
        reasons.append("benign_context=" + ", ".join(benign_hits[:4]))
    if negation_hit:
        reasons.append("negation_context=present")

    targeted = bool(target_hits or any("india" in p for p in phrase_hits))
    harm_intent = bool(intent_hits or phrase_hits)

    return lexical, actionability, reasons, {
        "targeted": targeted,
        "harm_intent": harm_intent,
        "benign": bool(benign_hits or negation_hit),
    }
