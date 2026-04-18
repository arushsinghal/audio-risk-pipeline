from __future__ import annotations

from dataclasses import dataclass


@dataclass(slots=True)
class ASROutput:
    text: str
    language: str | None


class FasterWhisperTranscriber:
    """Wrapper around faster-whisper for robust multilingual audio transcription."""

    def __init__(
        self,
        model_size: str,
        device: str = "cpu",
        compute_type: str = "int8",
        vad_filter: bool = True,
        beam_size: int = 5,
        language: str | None = None,
    ) -> None:
        from faster_whisper import WhisperModel

        self._model = WhisperModel(model_size, device=device, compute_type=compute_type)
        self._vad_filter = vad_filter
        self._beam_size = beam_size
        self._language = language

    def transcribe(self, audio_path: str) -> ASROutput:
        segments, info = self._model.transcribe(
            audio_path,
            beam_size=self._beam_size,
            language=self._language,
            vad_filter=self._vad_filter,
            condition_on_previous_text=True,
            temperature=0.0,
        )

        text_parts: list[str] = []
        for segment in segments:
            if segment.text:
                text_parts.append(segment.text.strip())

        transcript = " ".join(part for part in text_parts if part).strip()
        return ASROutput(text=transcript, language=getattr(info, "language", None))
