"""Ses efektleri: tamamen sentezlenir (telifsiz), seslendirmenin altına kısık seviyede karışır."""
from __future__ import annotations

import wave

import numpy as np

RATE = 24000


def _env(n: int, attack: float = 0.01, decay: float = 6.0) -> np.ndarray:
    t = np.arange(n) / RATE
    a = np.clip(t / max(attack, 1e-4), 0, 1)
    return a * np.exp(-t * decay)


def whoosh(dur: float = 0.45) -> np.ndarray:
    n = int(RATE * dur)
    rng = np.random.default_rng(1)
    noise = rng.normal(0, 1, n)
    out = np.zeros(n)
    y = 0.0
    for i in range(n):  # kesim frekansı yükselip alçalan tek kutuplu alçak geçiren süzgeç
        f = 0.02 + 0.25 * np.sin(np.pi * i / n)
        y += f * (noise[i] - y)
        out[i] = y
    return out * np.sin(np.pi * np.arange(n) / n) ** 1.5 * 1.6


def boing(dur: float = 0.42) -> np.ndarray:
    t = np.arange(int(RATE * dur)) / RATE
    f = 170 + 260 * (1 - np.exp(-t * 12)) + 40 * np.sin(2 * np.pi * 18 * t) * np.exp(-t * 6)
    ph = 2 * np.pi * np.cumsum(f) / RATE
    return np.sin(ph) * _env(len(t), 0.005, 7) * 0.9


def pop(dur: float = 0.12) -> np.ndarray:
    t = np.arange(int(RATE * dur)) / RATE
    f = 900 * np.exp(-t * 25) + 250
    return np.sin(2 * np.pi * np.cumsum(f) / RATE) * _env(len(t), 0.002, 30)


def ding(dur: float = 0.9) -> np.ndarray:
    t = np.arange(int(RATE * dur)) / RATE
    s = sum(a * np.sin(2 * np.pi * f * t) for f, a in ((1568, 0.6), (2352, 0.3), (3136, 0.2)))
    return s * _env(len(t), 0.003, 5) * 0.6


def chime(dur: float = 0.9) -> np.ndarray:
    n = int(RATE * dur)
    out = np.zeros(n)
    for k, f in enumerate((523.25, 659.25, 783.99, 1046.5)):
        st = int(k * 0.09 * RATE)
        t = np.arange(n - st) / RATE
        out[st:] += np.sin(2 * np.pi * f * t) * _env(n - st, 0.004, 5) * 0.45
    return out


SOUNDS = {"whoosh": whoosh, "boing": boing, "pop": pop, "ding": ding, "chime": chime}


def render(events: list[tuple[float, str, float]], total: float, out_path: str, volume: float = 0.28) -> str:
    """events: (zaman_sn, ses_adı, şiddet 0-1)."""
    buf = np.zeros(int(RATE * (total + 1.0)))
    cache: dict[str, np.ndarray] = {}
    for t0, name, gain in events:
        if name not in cache:
            cache[name] = SOUNDS[name]()
        snd = cache[name] * gain
        st = max(0, int(t0 * RATE))
        en = min(len(buf), st + len(snd))
        if en > st:
            buf[st:en] += snd[: en - st]
    peak = np.max(np.abs(buf)) or 1.0
    buf = buf / max(peak, 1.0) * volume
    with wave.open(out_path, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(RATE)
        w.writeframes((buf[: int(RATE * total)] * 32767).astype(np.int16).tobytes())
    return out_path


def events_for(scenes, transitions: list[str]) -> list[tuple[float, str, float]]:
    """Sahne bilgilerinden efekt olaylarını çıkarır."""
    ev: list[tuple[float, str, float]] = []
    t = 0.0
    for i, sc in enumerate(scenes):
        if i > 0 and transitions[i - 1] != "none":
            ev.append((t - 0.2, "whoosh", 0.8))
        cast = [{"name": c} if isinstance(c, str) else c for c in (sc.cast or [])]
        if any(c.get("action") == "jump" for c in cast):
            ev.append((t + 0.05, "boing", 0.8))
        if any(c.get("pose") == "cheer" for c in cast) or "confetti" in (sc.props or []):
            ev.append((t + 0.1, "chime", 0.8))
        if any(p in (sc.props or []) for p in ("sparkles", "star", "shooting_star")):
            ev.append((t + 0.3, "ding", 0.5))
        for ob in sc.objects or []:
            at = ob.get("at", 0.0) if isinstance(ob, dict) else 0.0
            ev.append((t + at, "pop", 0.9))
        if sc.card:
            ev.append((t + float(sc.card.get("at", 0.2)), "pop", 1.0))
        t += sc.duration
    return ev
