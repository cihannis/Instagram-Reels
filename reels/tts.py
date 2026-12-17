"""Gemini TTS: metni WAV dosyasına çevirir."""
from __future__ import annotations

import base64
import json
import os
import time
import urllib.error
import urllib.request
import wave

API_URL = "https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
DEFAULT_MODEL = os.environ.get("GEMINI_TTS_MODEL", "gemini-2.5-flash-preview-tts")
SAMPLE_RATE = 24000  # Gemini TTS: 24 kHz, 16-bit, mono PCM


def _write_wav(path: str, pcm: bytes, rate: int = SAMPLE_RATE) -> None:
    with wave.open(path, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(rate)
        w.writeframes(pcm)


def synthesize(text: str, out_path: str, *, voice: str = "Kore", style: str | None = None,
               model: str = DEFAULT_MODEL, api_key: str | None = None, retries: int = 4) -> str:
    """`text`i Gemini TTS ile seslendirip `out_path` (WAV) olarak kaydeder."""
    api_key = api_key or os.environ.get("GEMINI_API_KEY") or os.environ.get("GOOGLE_API_KEY")
    if not api_key:
        raise RuntimeError("GEMINI_API_KEY ortam değişkeni tanımlı değil.")

    prompt = f"{style.strip()}: {text}" if style else text
    body = {
        "contents": [{"parts": [{"text": prompt}]}],
        "generationConfig": {
            "responseModalities": ["AUDIO"],
            "speechConfig": {"voiceConfig": {"prebuiltVoiceConfig": {"voiceName": voice}}},
        },
    }
    req = urllib.request.Request(
        API_URL.format(model=model),
        data=json.dumps(body).encode(),
        headers={"Content-Type": "application/json", "x-goog-api-key": api_key},
        method="POST",
    )

    last_err: Exception | None = None
    for attempt in range(retries):
        try:
            with urllib.request.urlopen(req, timeout=180) as resp:
                data = json.load(resp)
            part = data["candidates"][0]["content"]["parts"][0]["inlineData"]
            pcm = base64.b64decode(part["data"])
            rate = SAMPLE_RATE
            mime = part.get("mimeType", "")
            if "rate=" in mime:
                rate = int(mime.split("rate=")[1].split(";")[0])
            _write_wav(out_path, pcm, rate)
            return out_path
        except urllib.error.HTTPError as e:
            detail = e.read().decode(errors="replace")[:500]
            last_err = RuntimeError(f"Gemini TTS HTTP {e.code}: {detail}")
            if e.code not in (429, 500, 502, 503, 504):
                break
        except (urllib.error.URLError, KeyError, IndexError, TimeoutError) as e:
            last_err = e
        time.sleep(2 ** attempt * 2)
    raise RuntimeError(f"Seslendirme başarısız: {last_err}")


def synthesize_silent(text: str, out_path: str, **_: object) -> str:
    """API anahtarı olmadan test için: metin uzunluğuna göre sessiz WAV üretir."""
    seconds = max(1.5, len(text.split()) / 2.6)
    _write_wav(out_path, b"\x00\x00" * int(SAMPLE_RATE * seconds))
    return out_path


def wav_duration(path: str) -> float:
    with wave.open(path, "rb") as w:
        return w.getnframes() / float(w.getframerate())
