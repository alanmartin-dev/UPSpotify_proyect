"""F7 — Transcriptor (faster-whisper). La lógica propia se prueba sin modelo; el modelo real va con -m voice."""

import io
import wave
from pathlib import Path

import pytest

from app.speech.whisper import WhisperTranscriber, pick_language


def test_pick_language_keeps_the_most_likely_of_the_corpus_languages():
    probs = [("pt", 0.50), ("es", 0.30), ("en", 0.15), ("it", 0.05)]
    assert pick_language(probs, allowed=("es", "en")) == "es"


def test_pick_language_without_restriction_is_the_most_likely():
    assert pick_language([("pt", 0.5), ("es", 0.3)], allowed=None) == "pt"


def test_pick_language_falls_back_to_the_first_allowed_if_none_appears():
    assert pick_language([("pt", 1.0)], allowed=("es", "en")) == "es"


def _silence_wav(seconds=1.0, rate=16000) -> bytes:
    buf = io.BytesIO()
    with wave.open(buf, "wb") as w:
        w.setnchannels(1), w.setsampwidth(2), w.setframerate(rate)
        w.writeframes(b"\x00\x00" * int(seconds * rate))
    return buf.getvalue()


@pytest.mark.voice
def test_real_whisper_hears_nothing_in_silence():
    t = WhisperTranscriber("tiny", vad_filter=True, languages=("es", "en"))
    out = t.transcribe(_silence_wav())
    assert out.text == "" and out.duration_s == pytest.approx(1.0, abs=0.05)


@pytest.mark.voice
def test_real_whisper_reads_an_itunes_m4a_preview():
    """El formato real de previewUrl (AAC en .m4a): con av>=14 faster-whisper 1.2.1 fallaba al decodificarlo."""
    clips = sorted(Path("/workspace/data/raw/previews").glob("*.m4a"))
    if not clips:
        pytest.skip("sin previews descargados (python -m app.cli voice-eval los descarga)")
    out = WhisperTranscriber("tiny", vad_filter=False, languages=("es", "en")).transcribe(clips[0].read_bytes())
    assert out.language in ("es", "en") and 25 <= out.duration_s <= 31
