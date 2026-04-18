# Parallel Audio Threat Pipeline: Research-Grade Technical Specification

## Abstract

This document specifies a production-oriented, parallel audio threat-triage pipeline for Indian national security workflows. The system converts raw audio into transcript-level risk signals and outputs structured decisions (`non_threat`, `threat`, `high_threat`, `error`) for downstream analyst queues.

The architecture combines multilingual ASR, zero-shot NLI semantic risk scoring, lexicon-driven intent/target/actionability features, and policy gating to reduce unsupported escalation. It is designed as a triage layer, not a legal adjudication system.

## 1. Problem Definition

Given an audio item $a_i$, the objective is to estimate a bounded threat score $S_i \in [0,1]$ and map it to an operational class:

- `high_threat`: immediate priority queue
- `threat`: standard threat review queue
- `non_threat`: no immediate escalation
- `error`: processing failure requiring technical handling

Operational requirements:

- High throughput over large audio collections.
- Robustness to multilingual and code-mixed content.
- Deterministic, inspectable scoring components.
- Human-in-the-loop support for borderline cases.

## 2. System Architecture

### 2.1 High-Level Flow

```mermaid
flowchart TD
    A[Audio file discovery] --> B[Parallel workers]
    B --> C[ASR: faster-whisper]
    C --> D[Text normalization + lexical scoring]
    C --> E[Zero-shot NLI threat score]
    C --> F[Sentiment signal]
    D --> G[Fusion + gating policy]
    E --> G
    F --> H[Context field only]
    G --> I[Label + confidence + review flag]
    H --> I
    I --> J[JSONL output]
    I --> K[Optional CSV output]
```

### 2.2 Implementation Modules

- `threat_pipeline/asr.py`: ASR wrapper over `faster-whisper`.
- `threat_pipeline/text_processing.py`: normalization, lexical/actionability scoring, benign/negation penalties.
- `threat_pipeline/classifier.py`: NLI scoring, sentiment signal, weighted fusion, threshold policy.
- `threat_pipeline/worker.py`: per-process model initialization and item-level inference.
- `threat_pipeline/engine.py`: file discovery, process pool execution, deterministic output writing.
- `threat_pipeline/cli.py`: command-line interface and run summary.

## 3. Threat Modeling and Decision Policy

### 3.1 Core Signals

For each transcript $t$:

- $S_{nli}$: zero-shot NLI threat probability.
- $S_{lex}$: lexical threat score from intent/target/phrase cues.
- $S_{act}$: actionability score from procedural planning phrases.

### 3.2 Fusion Function

The final score before gating is:

$$
S = 0.65\cdot S_{nli} + 0.25\cdot S_{lex} + 0.10\cdot S_{act}
$$

### 3.3 Gating Rule

Let `targeted` indicate target relevance to India/security assets and `harm_intent` indicate explicit harm intent. If either is absent:

$$
S \leftarrow \min\left(S,\; \tau_{medium}-0.05\right)
$$

where default $\tau_{medium}=0.62$.

### 3.4 Label Mapping

With default thresholds $\tau_{medium}=0.62$, $\tau_{high}=0.80$:

- `high_threat` if $S \ge \tau_{high}$
- `threat` if $\tau_{medium} \le S < \tau_{high}$
- `non_threat` otherwise

Borderline review rule:

- if label is `non_threat` and $(S_{nli} \ge 0.45 \lor S_{lex} \ge 0.45)$, set `review_required=true`.

## 4. Text Normalization and Lexical Scoring

### 4.1 Multilingual Normalization

Normalization includes:

- Unicode NFKD normalization + accent stripping.
- Devanagari keyword mapping to canonical English tokens.
- Romanized Hindi transliteration mapping to canonical tokens.
- Non-alphanumeric filtering and whitespace compaction.

Examples:

- `भारत`, `bharat`, `hindustan` -> `india`
- `हमला`, `hamla` -> `attack`
- `नहीं`, `nahi`, `mat` -> `not`

### 4.2 Lexical Components

Scores are derived from weighted vocabularies:

- Intent terms (`attack`, `bomb`, `sabotage`, ...)
- Target terms (`india`, `army`, `parliament`, `nuclear`, ...)
- Threat phrases (`attack india`, `plant bomb`, ...)
- Actionability phrases (`how to`, `plan attack`, `detonate`, ...)

Raw formulation:

$$
R_{lex} = R_{intent} + R_{target} + R_{phrase}
$$

$$
S_{lex} = \min(1.0, R_{lex} / 4.0),\quad S_{act} = \min(1.0, R_{action} / 2.0)
$$

### 4.3 Benign and Negation Penalties

- Benign context phrases (for example, prevention/news/drill context) reduce lexical score.
- Negation patterns (for example, "do not attack", "attack mat") apply additional lexical penalty.

This is intended to lower false positives for condemnation, quotation, and preventive context.

## 5. ASR and Semantic Layers

### 5.1 ASR

- Backend: `faster-whisper` (`WhisperModel`)
- Default model: `large-v3`
- Default inference mode: `cpu`, `int8`
- Uses VAD filtering and beam search (`beam_size=5`)

Transcript text is built by concatenating non-empty segment texts.

### 5.2 Zero-shot NLI

Default model:

- `MoritzLaurer/mDeBERTa-v3-base-mnli-xnli`

Candidate labels:

- `credible threat to Indian national security`
- `not a threat to Indian national security`

The threat label posterior is used as $S_{nli}$.

### 5.3 Sentiment Signal

Default model:

- `cardiffnlp/twitter-xlm-roberta-base-sentiment`

Sentiment is retained as analyst context (`sentiment_label`, `sentiment_score`) and is not directly fused into the final threat score.

## 6. Parallel Execution Model

### 6.1 Worker Lifecycle

- `ProcessPoolExecutor` executes per-file inference.
- Heavy models are initialized once per process via `init_worker`.
- Each task returns a serializable `ThreatResult` payload.

### 6.2 Error Semantics

If processing fails for an item:

- `threat_label = error`
- `review_required = true`
- `reasons` includes `processing=failed`
- `error` stores exception text

This preserves batch continuity and enables retry workflows.

## 7. Configuration Surface

Core runtime parameters:

- Input/output: `--input`, `--output-jsonl`, `--output-csv`
- Throughput: `--workers`, `--recursive`, `--max-files`
- ASR: `--whisper-model`, `--device`, `--compute-type`, `--language`
- Policy: `--medium-threshold`, `--high-threshold`

Default accepted audio extensions:

- `.wav`, `.mp3`, `.m4a`, `.flac`, `.ogg`, `.aac`, `.wma`

## 8. Reproducible Runbook

### 8.1 Install

```bash
pip install -r requirements-threat-pipeline.txt
```

### 8.2 Execute

```bash
python scripts/run_threat_pipeline.py \
  --input /path/to/audio_dir \
  --output-jsonl outputs/threat_results.jsonl \
  --output-csv outputs/threat_results.csv \
  --workers 4 \
  --recursive \
  --whisper-model large-v3 \
  --device cpu \
  --compute-type int8 \
  --medium-threshold 0.62 \
  --high-threshold 0.80
```

### 8.3 Runtime Summary

At completion, CLI reports:

- total processed items
- count of `threat` and `high_threat`
- `review_required` count
- `error` count

## 9. Output Contract

Each output row includes:

- `audio_path`
- `transcript`
- `detected_language`
- `nli_threat_score`
- `lexical_threat_score`
- `actionability_score`
- `final_threat_score`
- `sentiment_label`
- `sentiment_score`
- `threat_label` (`high_threat | threat | non_threat | error`)
- `threat_confidence`
- `review_required`
- `reasons` (pipe-delimited provenance string)
- `error`

## 10. Research Evaluation Protocol (Recommended)

To operate at research-grade quality, evaluate with an annotated corpus (audio + transcript + adjudicated labels):

- Primary metrics:
  - Macro-F1 across `non_threat`, `threat`, `high_threat`
  - PR-AUC for positive (`threat`/`high_threat`) class
  - Calibration error (ECE/Brier)
- Safety metrics:
  - False negative rate on high-severity threat subset
  - False positive rate on benign-but-lexically-heavy subset
- Queue metrics:
  - `review_required` precision and analyst acceptance rate

Recommended experiments:

- Ablation A: remove lexical branch.
- Ablation B: remove NLI branch.
- Ablation C: disable gating.
- Ablation D: disable benign/negation penalties.
- Threshold sweep for $\tau_{medium}$ and $\tau_{high}$ under target precision/recall constraints.

## 11. Security, Policy, and Governance

- This system is a triage aid, not a legal verdict engine.
- Human review is required for operational decisions.
- Store raw audio/transcripts per data-governance policy.
- Implement audit logs for model/version/threshold changes.
- Red-team regularly for adversarial wording, sarcasm, obfuscation, and code-mixed drift.

## 12. Known Limitations

- ASR errors propagate to downstream classification.
- Zero-shot models can underperform on niche dialects/slang.
- Lexical rules require ongoing updates for evolving terminology.
- Sentiment does not imply threat and should not be used as a standalone detector.
- First-run model download and CPU inference can be time-intensive.

## 13. Extension Roadmap

- Add diarization and speaker-role-aware threat attribution.
- Add confidence decomposition and explanation spans.
- Introduce active-learning loops from analyst feedback.
- Add multilingual benchmark suite with fixed train/dev/test splits.
- Add drift monitoring and periodic recalibration pipeline.

## 14. Responsible Use Statement

Use this pipeline for prioritized safety triage with strict human oversight, transparent logging, and documented policy controls. Avoid any deployment mode where automated output directly triggers punitive action without review.
