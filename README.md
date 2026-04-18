# Audio Risk Pipeline

Parallel, multilingual audio threat triage focused on Indian national security workflows.

This repository turns raw audio into structured, auditable threat signals using:
- ASR (faster-whisper)
- semantic zero-shot NLI scoring
- lexical and actionability heuristics
- policy gating and review flags

The output is a machine-consumable decision stream with labels:
`non_threat`, `threat`, `high_threat`, and `error`.

For the full technical specification, see [THREAT_PIPELINE.md](THREAT_PIPELINE.md).

## Why This Pipeline

Threat triage has two hard constraints: scale and accountability. This project is designed to handle both:
- High-throughput processing via multiprocessing workers.
- Deterministic feature signals (`nli`, lexical, actionability).
- Human-in-the-loop safeguards (`review_required`, gating, transparent `reasons`).
- Structured outputs (JSONL/CSV) for analyst queues and downstream systems.

## Threat Pipeline At A Glance

```mermaid
flowchart LR
    A[Audio files] --> B[Parallel workers]
    B --> C[ASR: faster-whisper]
    C --> D[Text normalization]
    D --> E[Lexical + actionability scoring]
    C --> F[Zero-shot NLI threat score]
    C --> G[Sentiment context]
    E --> H[Fusion + policy gating]
    F --> H
    G --> I[Context only]
    H --> J[Label + confidence + review flag]
    I --> J
    J --> K[JSONL / CSV outputs]
```

## Scoring and Decision Policy

For each transcript, the final score is:

$$
S = 0.65 \cdot S_{nli} + 0.25 \cdot S_{lex} + 0.10 \cdot S_{act}
$$

Where:
- $S_{nli}$ = zero-shot NLI threat posterior
- $S_{lex}$ = lexical threat score
- $S_{act}$ = actionability score

Default thresholds:
- `high_threat` if $S >= 0.80$
- `threat` if $0.62 <= S < 0.80$
- `non_threat` otherwise

Gating rule:
- If either target relevance or harm intent is missing, score is capped below medium threshold to reduce unsupported escalation.

Borderline review policy:
- If label is `non_threat` but either `nli_score >= 0.45` or `lexical_score >= 0.45`, set `review_required=true`.

## Core Features

- Multilingual and code-mixed normalization
  - Devanagari and romanized Hindi normalization to canonical English security tokens.
- Hybrid detection strategy
  - Semantic model plus deterministic lexical/actionability features.
- Safety-oriented heuristics
  - Benign-context and negation penalties to reduce false positives.
- Parallel runtime design
  - Heavy models are initialized once per worker process.
- Failure-tolerant batch processing
  - Per-file errors are captured as `threat_label=error` without halting the batch.

## Repository Structure

```text
threat_pipeline/
  asr.py             # Whisper transcription wrapper
  classifier.py      # NLI + sentiment + fusion + thresholds
  text_processing.py # normalization and lexical scoring
  worker.py          # per-process model init + per-file inference
  engine.py          # discovery, parallel execution, output writing
  cli.py             # command-line interface
  config.py          # runtime config dataclass
  schemas.py         # ThreatResult output schema
scripts/
  run_threat_pipeline.py
THREAT_PIPELINE.md   # deep technical spec
requirements-threat-pipeline.txt
```

## Installation

### Option A: Install dependencies directly

```bash
pip install -r requirements-threat-pipeline.txt
```

### Option B: Install as a package (editable)

```bash
pip install -e .
```

## Quick Start

### Run from script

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

### Run via installed CLI entrypoint

```bash
threat-pipeline \
  --input /path/to/audio_dir \
  --output-jsonl outputs/threat_results.jsonl \
  --output-csv outputs/threat_results.csv
```

## CLI Options

| Option | Description | Default |
|---|---|---|
| `--input` | Input audio file or directory | required |
| `--output-jsonl` | Output JSONL path | required |
| `--output-csv` | Optional CSV output path | none |
| `--workers` | Parallel worker processes | `4` |
| `--recursive` | Recursively scan input dir | `false` |
| `--max-files` | Process first N files only | none |
| `--whisper-model` | faster-whisper model size | `large-v3` |
| `--device` | Inference device (`cpu` or `cuda`) | `cpu` |
| `--compute-type` | Whisper compute type | `int8` |
| `--language` | ASR language hint (`en`, `hi`, etc.) | auto |
| `--medium-threshold` | Threat threshold | `0.62` |
| `--high-threshold` | High-threat threshold | `0.80` |

Accepted audio extensions:
- `.wav`, `.mp3`, `.m4a`, `.flac`, `.ogg`, `.aac`, `.wma`

## Output Schema

Each output record includes:
- `audio_path`
- `transcript`
- `detected_language`
- `nli_threat_score`
- `lexical_threat_score`
- `actionability_score`
- `final_threat_score`
- `sentiment_label`
- `sentiment_score`
- `threat_label`
- `threat_confidence`
- `review_required`
- `reasons`
- `error`

`reasons` is pipe-delimited provenance text, for example:
- `threat_phrases=attack india | target_terms=india, army | review=borderline_score`

## Performance and Operations Notes

- First run may be slow due to model downloads.
- CPU mode with larger whisper models can be compute-heavy.
- ASR quality strongly influences downstream threat scores.
- Use analyst review for all medium/high risk and borderline records.

## Responsible Use

This project is a triage aid, not an autonomous enforcement system. Keep a strict human-in-the-loop review process and maintain auditability for model/version/threshold changes.

## Development

Run a quick local smoke test:

```bash
python scripts/run_threat_pipeline.py --help
```

Then execute a small test batch with `--max-files` to validate environment and runtime behavior before full-scale processing.
