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
# Ücretsiz katman dakikada ~3 istek veriyor: istekler arasında en az bu kadar saniye beklenir.
MIN_INTERVAL = float(os.environ.get("GEMINI_TTS_MIN_INTERVAL", "21"))
_last_request = 0.0


def _retry_delay(detail: str) -> float | None:
    """Google'ın 429 yanıtındaki önerilen bekleme süresini ("retryDelay": "41s") okur."""
    import re
    m = re.search(r'"retryDelay":\s*"(\d+(?:\.\d+)?)s"', detail)
    return float(m.group(1)) if m else None


def _write_wav(path: str, pcm: bytes, rate: int = SAMPLE_RATE) -> None:
    with wave.open(path, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(rate)
        w.writeframes(pcm)


def _speech_config(voice: str | dict) -> dict:
    if isinstance(voice, dict):  # çok konuşmacılı: {"Etiket": "SesAdı", ...} (en fazla 2)
        return {"multiSpeakerVoiceConfig": {"speakerVoiceConfigs": [
            {"speaker": spk, "voiceConfig": {"prebuiltVoiceConfig": {"voiceName": v}}}
            for spk, v in voice.items()]}}
    return {"voiceConfig": {"prebuiltVoiceConfig": {"voiceName": voice}}}


def synthesize(text: str, out_path: str, *, voice: str | dict = "Kore", style: str | None = None,
               model: str = DEFAULT_MODEL, api_key: str | None = None, retries: int = 8) -> str:
    """`text`i Gemini TTS ile seslendirip `out_path` (WAV) olarak kaydeder."""
    global _last_request
    api_key = api_key or os.environ.get("GEMINI_API_KEY") or os.environ.get("GOOGLE_API_KEY")
    if not api_key:
        raise RuntimeError("GEMINI_API_KEY ortam değişkeni tanımlı değil.")

    prompt = f"{style.strip()}: {text}" if style else text
    body = {
        "contents": [{"parts": [{"text": prompt}]}],
        "generationConfig": {
            "responseModalities": ["AUDIO"],
            "speechConfig": _speech_config(voice),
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
        wait = _last_request + MIN_INTERVAL - time.time()
        if wait > 0:
            time.sleep(wait)
        _last_request = time.time()
        delay = min(60.0, 2 ** attempt * 2)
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
            detail = e.read().decode(errors="replace")
            last_err = RuntimeError(f"Gemini TTS HTTP {e.code}: {detail[:600]}")
            if e.code not in (429, 500, 502, 503, 504):
                break
            if e.code == 429 and "PerDay" in detail and "PerMinute" not in detail:
                # günlük kota bitti: beklemek işe yaramaz
                raise RuntimeError("Gemini TTS günlük ücretsiz kotası doldu, yarın tekrar deneyin.\n"
                                   + detail[:800]) from e
            if e.code == 429:
                delay = (_retry_delay(detail) or 30.0) + 2
                print(f"  Dakikalık kota doldu, {delay:.0f} sn bekleniyor…", flush=True)
        except (urllib.error.URLError, KeyError, IndexError, TimeoutError) as e:
            last_err = e
        time.sleep(delay)
    raise RuntimeError(f"Seslendirme başarısız: {last_err}")


def synthesize_silent(text: str, out_path: str, **_: object) -> str:
    """API anahtarı olmadan test için: metin uzunluğuna göre sessiz WAV üretir."""
    seconds = max(1.5, len(text.split()) / 2.6)
    _write_wav(out_path, b"\x00\x00" * int(SAMPLE_RATE * seconds))
    return out_path


def wav_duration(path: str) -> float:
    with wave.open(path, "rb") as w:
        return w.getnframes() / float(w.getframerate())


def split_on_silences(wav_path: str, weights: list[float], out_paths: list[str],
                      window: float = 1.5) -> list[str]:
    """Tek parça seslendirmeyi sahnelere böler.

    Sınırlar önce metin uzunluğuna göre tahmin edilir, sonra ±`window` sn içindeki
    en uzun sessizliğin ortasına kaydırılır.
    """
    import numpy as np
    with wave.open(wav_path, "rb") as w:
        params = w.getparams()
        a = np.frombuffer(w.readframes(w.getnframes()), dtype=np.int16)
    rate = params.framerate
    hop = int(rate * 0.02)
    n = len(a) // hop
    rms = np.sqrt(np.mean(a[: n * hop].astype(np.float32).reshape(n, hop) ** 2, axis=1))
    silent = rms < max(150.0, float(np.percentile(rms, 90)) * 0.06)

    total = sum(weights)
    cuts, acc = [0], 0.0
    for wgt in weights[:-1]:
        acc += wgt
        guess = int(n * acc / total)
        lo, hi = max(cuts[-1] + 1, guess - int(window / 0.02)), min(n - 1, guess + int(window / 0.02))
        best, best_len, i = guess, 0, lo
        while i <= hi:  # aralıktaki en uzun sessiz bölgeyi bul
            if silent[i]:
                j = i
                while j + 1 <= hi and silent[j + 1]:
                    j += 1
                ln = j - i + 1
                if ln > best_len or (ln == best_len and abs((i + j) // 2 - guess) < abs(best - guess)):
                    best, best_len = (i + j) // 2, ln
                i = j + 1
            else:
                i += 1
        cuts.append(max(cuts[-1] + 1, best))
    cuts.append(n)

    for k, out in enumerate(out_paths):
        seg = a[cuts[k] * hop: (cuts[k + 1] * hop if k + 1 < len(out_paths) else len(a))]
        with wave.open(out, "wb") as o:
            o.setparams(params)
            o.writeframes(seg.tobytes())
    return out_paths


def split_at(wav_path: str, cuts: list[float], out_paths: list[str]) -> list[str]:
    """Sesi verilen zamanlardan (saniye) böler."""
    with wave.open(wav_path, "rb") as w:
        params = w.getparams()
        data = w.readframes(w.getnframes())
    rate, bpf = params.framerate, params.sampwidth * params.nchannels
    n = len(data) // bpf
    edges = [0] + [min(n, max(0, int(c * rate))) for c in cuts] + [n]
    for k, out in enumerate(out_paths):
        with wave.open(out, "wb") as o:
            o.setparams(params)
            o.writeframes(data[edges[k] * bpf: edges[k + 1] * bpf])
    return out_paths
