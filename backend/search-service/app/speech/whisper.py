"""F7 — Transcriptor con faster-whisper (CPU, int8): bytes de audio → Transcription.

- El audio se decodifica en memoria (PyAV, sin archivo temporal) a 16 kHz mono.
- `languages=("es", "en")`: el idioma se elige solo entre los del corpus (el más probable de los dos);
  `None` = Whisper decide entre todos los idiomas.
- `vad_filter`: Silero VAD recorta lo que no es voz. Se decide con la medición de la F7 (con música de fondo
  puede recortar también el canto).
- Velocidad: `beam_size` (WHISPER_BEAM; 1 = greedy, el más rápido), sin marcas de tiempo (no se usan) y sin
  condicionar en el texto anterior (más rápido y evita bucles de repetición con música). Al cargar se hace
  una transcripción de calentamiento para que la primera búsqueda real no pague el arranque.
"""

import io

import numpy as np

SAMPLE_RATE = 16000


def pick_language(probs: list[tuple[str, float]], allowed: tuple[str, ...] | None) -> str:
    """El idioma más probable; con `allowed`, el más probable entre esos (o el primero si ninguno aparece)."""
    if not allowed:
        return max(probs, key=lambda p: p[1])[0]
    candidates = [p for p in probs if p[0] in allowed]
    return max(candidates, key=lambda p: p[1])[0] if candidates else allowed[0]


class WhisperTranscriber:
    def __init__(self, model_size: str = "small", vad_filter: bool = False,
                 languages: tuple[str, ...] | None = ("es", "en"), compute_type: str = "int8",
                 beam_size: int = 5) -> None:
        from faster_whisper import WhisperModel

        self.model_size, self.vad_filter, self.languages, self.beam_size = model_size, vad_filter, languages, beam_size
        self.model_name = f"whisper-{model_size}"
        self._model = WhisperModel(model_size, device="cpu", compute_type=compute_type)
        self._warm_up()

    def _warm_up(self) -> None:
        """1 s de silencio: reserva memoria e inicializa los kernels antes de la primera búsqueda real."""
        try:
            segments, _ = self._model.transcribe(np.zeros(SAMPLE_RATE, dtype=np.float32), language="es",
                                                 beam_size=1, without_timestamps=True)
            list(segments)
        except Exception:  # el calentamiento nunca debe impedir que la API arranque
            pass

    def _decode(self, audio: bytes) -> np.ndarray:
        from faster_whisper.audio import decode_audio

        try:
            return decode_audio(io.BytesIO(audio), sampling_rate=SAMPLE_RATE)
        except Exception as e:  # av.FFmpegError y similares: no es un audio que se pueda leer
            raise ValueError(f"no se pudo leer el audio ({type(e).__name__})") from e

    def transcribe(self, audio: bytes) -> "Transcription":
        from app.domain.models import Transcription

        samples = self._decode(audio)
        duration = len(samples) / SAMPLE_RATE
        if not len(samples):
            return Transcription(text="", language=None, duration_s=0.0)
        language = None
        if self.languages:
            _, _, probs = self._model.detect_language(audio=samples)
            language = pick_language(probs, self.languages)
        segments, info = self._model.transcribe(samples, language=language, vad_filter=self.vad_filter,
                                                beam_size=self.beam_size, without_timestamps=True,
                                                condition_on_previous_text=False)
        text = " ".join(s.text.strip() for s in segments if s.text.strip()).strip()
        return Transcription(text=text, language=(language or info.language) if text else None, duration_s=duration)
