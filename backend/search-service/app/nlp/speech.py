"""Reconocimiento de voz (Speech-to-Text) con faster-whisper para búsqueda por audio."""

from pathlib import Path
import tempfile
from typing import Any

from faster_whisper import WhisperModel


class SpeechTranscriber:
    def __init__(self, model_size: str = "base", device: str = "cpu", compute_type: str = "int8") -> None:
        self.model_size = model_size
        self._model = WhisperModel(model_size, device=device, compute_type=compute_type)

    def transcribe_bytes(self, audio_bytes: bytes, suffix: str = ".wav") -> dict[str, Any]:
        clean_suffix = suffix if suffix.startswith(".") else f".{suffix or 'wav'}"
        tmp_path: Path | None = None
        try:
            with tempfile.NamedTemporaryFile(delete=False, suffix=clean_suffix) as tmp:
                tmp.write(audio_bytes)
                tmp_path = Path(tmp.name)

            segments, info = self._model.transcribe(str(tmp_path), beam_size=5, vad_filter=True)
            text = " ".join(seg.text.strip() for seg in segments if seg.text.strip()).strip()
            return {
                "transcription": text,
                "language": getattr(info, "language", None),
                "duration_sec": round(float(getattr(info, "duration", 0.0)), 2),
            }
        finally:
            if tmp_path is not None and tmp_path.exists():
                tmp_path.unlink(missing_ok=True)