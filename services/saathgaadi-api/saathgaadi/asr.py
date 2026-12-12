"""Speech to text for voice bookings, fully offline (faster-whisper / CTranslate2, int8 on CPU).

1. Whisper large-v3-turbo identifies the language, restricted to the ones we serve (Hindi, Punjabi, English).
2. Hindi speech is transcribed with a Whisper model fine-tuned on Indian Hindi; everything else with turbo.
3. The model gets a vocabulary hint in the caller's script: this district's village names, crops and units.
   That is what turns "Surine" back into "Sirhind".

Audio in any common format (WhatsApp .ogg/opus, .mp3, .m4a, .wav, call recordings) is decoded to 16 kHz mono.
Models live in ./models (scripts/download_models.py, then the int8 conversion in README). They load on first use.
"""
from __future__ import annotations

import io
import os
import threading
import time
from pathlib import Path

import numpy as np

from . import nlu
from .domain import District

MODELS = Path(os.environ.get("SAATHGAADI_MODELS", Path(__file__).resolve().parents[1] / "models"))
TURBO = MODELS / "openai__whisper-large-v3-turbo-ct2-int8"
HINDI = MODELS / "vasista22__whisper-hindi-medium-ct2-int8"
SR = 16_000
MAX_SECONDS = 60
SUPPORTED = ("hi", "pa", "en")

_lock = threading.Lock()
_models: dict[str, object] = {}

# common booking words, written the way each language's speakers would see them
VOCAB = {
    "en": "mandi, quintal, crates, bags, kg, tomorrow morning",
    "hi": "मंडी, क्विंटल, बोरी, क्रेट, किलो, कल सुबह, टमाटर, प्याज, आलू, गेहूं, धान, गोभी",
    "pa": "ਮੰਡੀ, ਕੁਇੰਟਲ, ਬੋਰੀਆਂ, ਕਰੇਟ, ਕਿੱਲੋ, ਕੱਲ੍ਹ ਸਵੇਰੇ, ਕਣਕ, ਝੋਨਾ, ਆਲੂ, ਗੋਭੀ, ਮਟਰ",
}
SCRIPT = {"en": "latin", "hi": "deva", "pa": "guru"}


def available() -> dict:
    return {"turbo": (TURBO / "model.bin").exists(), "hindi": (HINDI / "model.bin").exists()}


def decode(data: bytes) -> np.ndarray:
    """Any audio container/codec -> float32 mono at 16 kHz."""
    import av  # PyAV bundles ffmpeg's decoders

    with av.open(io.BytesIO(data)) as box:
        stream = next(s for s in box.streams if s.type == "audio")
        res = av.AudioResampler(format="flt", layout="mono", rate=SR)
        chunks = []
        for frame in box.decode(stream):
            for f in res.resample(frame):
                chunks.append(f.to_ndarray().reshape(-1))
        for f in res.resample(None):
            chunks.append(f.to_ndarray().reshape(-1))
    audio = np.concatenate(chunks) if chunks else np.zeros(0, dtype=np.float32)
    return audio[: SR * MAX_SECONDS].astype(np.float32)


def _model(name: str):
    with _lock:
        if name not in _models:
            from faster_whisper import WhisperModel

            path = TURBO if name == "turbo" else HINDI
            if not (path / "model.bin").exists():
                raise RuntimeError(f"Speech model not found: {path}. See README: download and convert the models.")
            _models[name] = WhisperModel(str(path), device="cpu", compute_type="int8",
                                         cpu_threads=max(1, (os.cpu_count() or 4) - 1))
        return _models[name]


def warm_up() -> None:
    """Load both models now (takes a few seconds) so the first caller is not kept waiting."""
    for name, ok in available().items():
        if ok:
            _model(name)


def detect_language(audio: np.ndarray) -> tuple[str, float]:
    """Whisper's language guess, restricted to the languages we serve and renormalised over them."""
    _, _, probs = _model("turbo").detect_language(audio)
    ours = {code: p for code, p in probs if code in SUPPORTED}
    total = sum(ours.values()) or 1.0
    code = max(ours, key=ours.get) if ours else "hi"
    return code, ours.get(code, 0.0) / total


def hint(d: District | None, lang: str) -> str:
    if d is None:
        return VOCAB[lang]
    names = nlu.native_names(d, SCRIPT[lang]) or nlu.native_names(d, "latin")
    return ", ".join(names) + ". " + VOCAB[lang]


def transcribe(data: bytes, district: District | None = None, lang: str | None = None) -> dict:
    """Audio bytes in -> {"text", "lang", "lang_conf", "model", "seconds", "audio_seconds", "hint"}."""
    t0 = time.perf_counter()
    audio = decode(data)
    if audio.size < SR // 4:
        raise ValueError("Recording is too short")
    conf = 1.0
    if lang not in SUPPORTED:
        lang, conf = detect_language(audio)
    use_hindi = lang == "hi" and available()["hindi"]
    prompt = hint(district, lang)
    segments, _ = _model("hindi" if use_hindi else "turbo").transcribe(
        audio, language=lang, task="transcribe", beam_size=5, initial_prompt=prompt,
        without_timestamps=True, condition_on_previous_text=False, vad_filter=True)
    text = " ".join(s.text.strip() for s in segments).strip()
    return {"text": text, "lang": lang, "lang_conf": round(conf, 3),
            "model": "whisper-hindi-medium" if use_hindi else "whisper-large-v3-turbo",
            "seconds": round(time.perf_counter() - t0, 2), "audio_seconds": round(audio.size / SR, 2), "hint": prompt}
