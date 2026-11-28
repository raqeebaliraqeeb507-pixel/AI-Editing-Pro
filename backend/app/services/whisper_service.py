import asyncio
import threading
from pathlib import Path

from ..config import settings
from ..errors import UserError

_model = None
_lock = threading.Lock()


def _get_model():
    global _model
    with _lock:
        if _model is None:
            from faster_whisper import WhisperModel

            _model = WhisperModel(
                settings.whisper_model, device=settings.whisper_device, compute_type=settings.whisper_compute_type
            )
        return _model


def _transcribe_sync(path: Path, language: str | None) -> tuple[list[tuple[float, float, str]], str]:
    model = _get_model()
    segments, info = model.transcribe(
        str(path), language=language, vad_filter=True, beam_size=5
    )
    out = [(s.start, s.end, s.text.strip()) for s in segments if s.text.strip()]
    return out, info.language


async def transcribe_segments(path: Path, language: str | None = None) -> tuple[list[tuple[float, float, str]], str]:
    """Returns ([(start, end, text)], detected_language). language=None means auto-detect."""
    if language == "auto":
        language = None
    try:
        return await asyncio.to_thread(_transcribe_sync, path, language)
    except ImportError:
        raise UserError("Speech recognition is not installed on the server")


async def transcribe_text(path: Path) -> tuple[str, str]:
    segments, lang = await transcribe_segments(path, None)
    return " ".join(t for _, _, t in segments).strip(), lang
