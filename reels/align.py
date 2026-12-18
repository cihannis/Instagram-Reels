"""Whisper ile kelime zamanlaması: senaryodaki her kelimenin seste ne zaman söylendiğini bulur.

faster-whisper kurulu değilse (veya model indirilemezse) None döner; çağıran taraf
tahmini (metin uzunluğuna göre) zamanlamaya geri döner.
"""
from __future__ import annotations

import difflib
import os
import re
import subprocess

import numpy as np

_MODEL = None


def _norm(w: str) -> str:
    w = w.replace("İ", "i").replace("I", "ı").lower()
    return re.sub(r"[^0-9a-zçğıöşü]", "", w)


def _model():
    global _MODEL
    if _MODEL is None:
        from faster_whisper import WhisperModel  # noqa: PLC0415
        _MODEL = WhisperModel(os.environ.get("WHISPER_MODEL", "small"), device="cpu", compute_type="int8")
    return _MODEL


def transcribe(wav: str, hint: str = "") -> list[tuple[str, float, float]] | None:
    """Sesi Türkçe yazıya döker, kelime başına (kelime, başlangıç, bitiş) verir."""
    try:
        model = _model()
    except Exception as e:  # noqa: BLE001
        print(f"  Whisper kullanılamıyor ({type(e).__name__}: {e}); tahmini zamanlama kullanılacak.")
        return None
    try:
        # Sesi ffmpeg ile 16 kHz mono float'a çevirip dizi olarak veriyoruz (PyAV sürüm sorunlarından kaçınır).
        raw = subprocess.run(["ffmpeg", "-v", "error", "-i", wav, "-f", "f32le", "-ac", "1", "-ar", "16000", "-"],
                             check=True, capture_output=True).stdout
        audio = np.frombuffer(raw, dtype=np.float32)
        script = [_norm(w) for w in hint.split()]

        def run(prompt, vad):
            segs, _ = model.transcribe(audio, language="tr", word_timestamps=True, beam_size=5, temperature=0.0,
                                       initial_prompt=prompt, condition_on_previous_text=False, vad_filter=vad)
            return [(w.word.strip(), float(w.start), float(w.end)) for s in segs for w in (s.words or [])]

        def score(h):
            if not script:
                return len(h)
            sm = difflib.SequenceMatcher(None, script, [_norm(w) for w, _, _ in h], autojunk=False)
            return sum(b.size for b in sm.get_matching_blocks())

        # Uzun ipucu bazen ilk 30 sn'lik pencerede halüsinasyona yol açıyor: birkaç deneme yap, en iyi eşleşeni seç.
        best, best_sc = None, -1
        for prompt, vad in ((hint[:600] or None, False), (None, False), (hint[:200] or None, True)):
            h = run(prompt, vad)
            sc = score(h)
            print(f"  Whisper denemesi (ipucu={'var' if prompt else 'yok'}, vad={vad}): {sc}/{len(script)} kelime eşleşti")
            if sc > best_sc:
                best, best_sc = h, sc
            if script and sc >= 0.9 * len(script):
                break
        return best
    except Exception as e:  # noqa: BLE001
        print(f"  Whisper hatası ({type(e).__name__}: {e}); tahmini zamanlama kullanılacak.")
        return None


def align(script_words: list[str], hyp: list[tuple[str, float, float]]) -> list[tuple[float, float]] | None:
    """Senaryo kelimelerini Whisper çıktısıyla eşleştirir; her senaryo kelimesine (başlangıç, bitiş) verir."""
    if not hyp or not script_words:
        return None
    a = [_norm(w) for w in script_words]
    b = [_norm(w) for w, _, _ in hyp]
    sm = difflib.SequenceMatcher(None, a, b, autojunk=False)
    times: list[tuple[float, float] | None] = [None] * len(a)
    matched = 0
    for tag, i1, i2, j1, j2 in sm.get_opcodes():
        if tag == "equal":
            for k in range(i2 - i1):
                times[i1 + k] = (hyp[j1 + k][1], hyp[j1 + k][2])
                matched += 1
        elif tag == "replace":
            # farklı yazılmış ama aynı yerde söylenmiş kelimeler: süreyi harf sayısına göre paylaştır
            s, e = hyp[j1][1], hyp[j2 - 1][2]
            lens = [max(1, len(a[k])) for k in range(i1, i2)]
            tot, acc = sum(lens), s
            for k, ln in zip(range(i1, i2), lens):
                d = (e - s) * ln / tot
                times[k] = (acc, acc + d)
                acc += d
            matched += min(i2 - i1, j2 - j1) * 0.5
    if matched < len(a) * 0.5:  # eşleşme çok zayıf: güvenme
        print(f"  Hizalama zayıf ({matched:.0f}/{len(a)} kelime); tahmini zamanlama kullanılacak.")
        return None
    # eşleşmeyen kelimeler: komşular arasında doğrusal ara değer
    known = [i for i, t in enumerate(times) if t is not None]
    for i in range(len(times)):
        if times[i] is not None:
            continue
        prev = max((k for k in known if k < i), default=None)
        nxt = min((k for k in known if k > i), default=None)
        if prev is None and nxt is not None:
            st = max(0.0, times[nxt][0] - 0.3 * (nxt - i))
            times[i] = (st, st + 0.25)
        elif nxt is None and prev is not None:
            st = times[prev][1] + 0.3 * (i - prev - 1)
            times[i] = (st, st + 0.25)
        else:
            s, e = times[prev][1], times[nxt][0]
            span = nxt - prev
            f0, f1 = (i - prev - 0.5) / span, (i - prev + 0.5) / span
            times[i] = (s + (e - s) * max(0, f0), s + (e - s) * min(1, f1))
    # zamanlar artan olsun
    out, last = [], 0.0
    for s, e in times:  # type: ignore[misc]
        s = max(s, last)
        e = max(e, s + 0.05)
        out.append((s, e))
        last = s
    return out


def scene_boundaries(words_per_scene: list[list[str]], times: list[tuple[float, float]]) -> list[float]:
    """Sahne sınır zamanları: önceki sahnenin son kelimesi ile sonrakinin ilk kelimesinin ortası."""
    cuts, idx = [], 0
    for k, ws in enumerate(words_per_scene[:-1]):
        idx += len(ws)
        cuts.append((times[idx - 1][1] + times[idx][0]) / 2)
    return cuts
