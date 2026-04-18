from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Sequence


DEFAULT_AUDIO_EXTENSIONS: tuple[str, ...] = (
    ".wav",
    ".mp3",
    ".m4a",
    ".flac",
    ".ogg",
    ".aac",
    ".wma",
)


@dataclass(slots=True)
class ThreatPipelineConfig:
    """Runtime configuration for the threat-detection pipeline."""

    input_path: Path
    output_jsonl: Path
    output_csv: Path | None = None

    recursive: bool = True
    workers: int = 4
    max_files: int | None = None
    audio_extensions: Sequence[str] = field(default_factory=lambda: DEFAULT_AUDIO_EXTENSIONS)

    whisper_model_size: str = "large-v3"
    whisper_device: str = "cpu"
    whisper_compute_type: str = "int8"
    whisper_language: str | None = None
    whisper_vad_filter: bool = True
    whisper_beam_size: int = 5

    nli_model_name: str = "MoritzLaurer/mDeBERTa-v3-base-mnli-xnli"
    sentiment_model_name: str = "cardiffnlp/twitter-xlm-roberta-base-sentiment"

    medium_threshold: float = 0.62
    high_threshold: float = 0.80

    def normalized_extensions(self) -> tuple[str, ...]:
        return tuple(ext.lower() for ext in self.audio_extensions)

    def resolved(self) -> "ThreatPipelineConfig":
        return ThreatPipelineConfig(
            input_path=self.input_path.expanduser().resolve(),
            output_jsonl=self.output_jsonl.expanduser().resolve(),
            output_csv=self.output_csv.expanduser().resolve() if self.output_csv else None,
            recursive=self.recursive,
            workers=self.workers,
            max_files=self.max_files,
            audio_extensions=self.audio_extensions,
            whisper_model_size=self.whisper_model_size,
            whisper_device=self.whisper_device,
            whisper_compute_type=self.whisper_compute_type,
            whisper_language=self.whisper_language,
            whisper_vad_filter=self.whisper_vad_filter,
            whisper_beam_size=self.whisper_beam_size,
            nli_model_name=self.nli_model_name,
            sentiment_model_name=self.sentiment_model_name,
            medium_threshold=self.medium_threshold,
            high_threshold=self.high_threshold,
        )
