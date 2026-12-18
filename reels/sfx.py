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


def tada(dur: float = 1.0) -> np.ndarray:
    """Kart açılışı: iki notalı parlak fanfar."""
    t = np.arange(int(RATE * dur)) / RATE
    out = np.zeros_like(t)
    for st, notes in ((0.0, (523, 659, 784)), (0.14, (784, 988, 1175))):
        k = int(st * RATE)
        tt = t[: len(t) - k]
        tone = sum(np.sin(2 * np.pi * f * tt) + 0.3 * np.sin(4 * np.pi * f * tt) for f in notes) / 3
        out[k:] += tone * _env(len(tt), 0.006, 4.5) * 0.5
    return out


def sparkle(dur: float = 0.8) -> np.ndarray:
    """Parıltı: hızla yükselen minik çan sesleri."""
    out = np.zeros(int(RATE * dur))
    rng = np.random.default_rng(7)
    for k in range(9):
        st = int(k * 0.06 * RATE)
        n = len(out) - st
        tt = np.arange(n) / RATE
        f = 1800 + k * 220 + rng.uniform(-60, 60)
        out[st:] += np.sin(2 * np.pi * f * tt) * _env(n, 0.002, 14) * 0.28
    return out


def slide_up(dur: float = 0.35) -> np.ndarray:
    """Zıplama: yukarı kayan düdük."""
    t = np.arange(int(RATE * dur)) / RATE
    f = 400 + 1100 * (t / dur) ** 1.4
    vib = 1 + 0.02 * np.sin(2 * np.pi * 18 * t)
    return np.sin(2 * np.pi * np.cumsum(f * vib) / RATE) * _env(len(t), 0.01, 3) * 0.6


def wow(dur: float = 0.6) -> np.ndarray:
    """Şaşırma: yükselen-alçalan 'vuuup'."""
    t = np.arange(int(RATE * dur)) / RATE
    f = 300 + 500 * np.sin(np.pi * t / dur)
    s = np.sin(2 * np.pi * np.cumsum(f) / RATE)
    s = np.tanh(2.2 * s) * 0.5
    return s * np.sin(np.pi * t / dur) ** 0.6


def tick(dur: float = 0.6) -> np.ndarray:
    """Soru işareti: düşünme tık-tık'ı."""
    out = np.zeros(int(RATE * dur))
    for k in range(3):
        st = int(k * 0.18 * RATE)
        n = int(0.04 * RATE)
        tt = np.arange(n) / RATE
        out[st:st + n] += np.sin(2 * np.pi * 2400 * tt) * _env(n, 0.001, 60) * 0.5
    return out


def steps(dur: float = 0.9) -> np.ndarray:
    """Yürüyüş: hafif adım tıpırtısı."""
    rng = np.random.default_rng(3)
    out = np.zeros(int(RATE * dur))
    for k in range(4):
        st = int(k * 0.21 * RATE)
        n = int(0.07 * RATE)
        noise = rng.standard_normal(n)
        tt = np.arange(n) / RATE
        thump = np.sin(2 * np.pi * 140 * tt)
        out[st:st + n] += (0.4 * thump + 0.15 * noise) * _env(n, 0.002, 40)
    return out


def brr(dur: float = 0.6) -> np.ndarray:
    """Titreme: titrek 'brrr'."""
    t = np.arange(int(RATE * dur)) / RATE
    s = np.sin(2 * np.pi * 220 * t) * (0.5 + 0.5 * np.sign(np.sin(2 * np.pi * 28 * t)))
    return s * _env(len(t), 0.02, 3) * 0.4


def rumble(dur: float = 1.0) -> np.ndarray:
    """Gök gürültüsü: alçak gürleme."""
    rng = np.random.default_rng(5)
    n = int(RATE * dur)
    x = rng.standard_normal(n)
    y = np.zeros(n)
    acc = 0.0
    for i in range(n):
        acc += 0.015 * (x[i] - acc)
        y[i] = acc
    return y / (np.max(np.abs(y)) or 1) * _env(n, 0.05, 3) * 0.8


def bubble(dur: float = 0.5) -> np.ndarray:
    """Su altı: blup blup."""
    out = np.zeros(int(RATE * dur))
    for k, f0 in enumerate((500, 700, 600)):
        st = int(k * 0.13 * RATE)
        n = int(0.09 * RATE)
        tt = np.arange(n) / RATE
        f = f0 + 1500 * tt / 0.09
        out[st:st + n] += np.sin(2 * np.pi * np.cumsum(f) / RATE) * _env(n, 0.003, 25) * 0.45
    return out


SOUNDS = {"whoosh": whoosh, "boing": boing, "pop": pop, "ding": ding, "chime": chime,
          "tada": tada, "sparkle": sparkle, "slide_up": slide_up, "wow": wow, "tick": tick,
          "steps": steps, "brr": brr, "rumble": rumble, "bubble": bubble}


def render(events: list[tuple[float, str, float]], total: float, out_path: str, volume: float = 0.5) -> str:
    """events: (zaman_sn, ses_adı, şiddet 0-1)."""
    buf = np.zeros(int(RATE * (total + 1.0)))
    cache: dict[str, np.ndarray] = {}
    for t0, name, gain in events:
        if name not in cache:
            raw = SOUNDS[name]()
            cache[name] = raw / (np.max(np.abs(raw)) or 1.0)  # her ses aynı tepe seviyede
        snd = cache[name] * gain
        st = max(0, int(t0 * RATE))
        en = min(len(buf), st + len(snd))
        if en > st:
            buf[st:en] += snd[: en - st]
    peak = np.max(np.abs(buf)) or 1.0
    buf = buf / peak * volume  # en yüksek efekt hep aynı netlikte
    with wave.open(out_path, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(RATE)
        w.writeframes((buf[: int(RATE * total)] * 32767).astype(np.int16).tobytes())
    return out_path


def events_for(scenes, transitions: list[str]) -> list[tuple[float, str, float]]:
    """Sahne bilgilerinden efekt olaylarını çıkarır. Her sahnede en az bir efekt olur."""
    ev: list[tuple[float, str, float]] = []
    t = 0.0
    n = len(scenes)
    for i, sc in enumerate(scenes):
        before = len(ev)
        if i == 0:
            ev.append((0.05, "sparkle", 0.9))  # kanca: ilk saniyede dikkat çek
        elif transitions[i - 1] != "none":
            ev.append((t - 0.2, "whoosh", 1.0))
        cast = [{"name": c} if isinstance(c, str) else c for c in (sc.cast or [])]
        acts = {c.get("action") for c in cast}
        poses = {c.get("pose") for c in cast}
        moods = {c.get("mood") for c in cast}
        props = set(sc.props or [])
        if "jump" in acts:
            ev.append((t + 0.05, "slide_up", 0.8))
            ev.append((t + 0.45, "boing", 0.7))
        if "walk_in" in acts or "walk_out" in acts:
            ev.append((t + 0.1, "steps", 0.6))
        if "shiver" in acts:
            ev.append((t + 0.2, "brr", 0.7))
        if "dance" in acts:
            ev.append((t + 0.1, "chime", 0.6))
        if "surprised" in moods:
            ev.append((t + 0.15, "wow", 0.8))
        if "cheer" in poses or "confetti" in props:
            ev.append((t + 0.1, "chime", 0.9))
        if props & {"sparkles", "star", "shooting_star"}:
            ev.append((t + 0.3, "sparkle", 0.6))
        if getattr(sc, "setting", None) == "underwater":
            ev.append((t + 0.4, "bubble", 0.6))
        for ob in sc.objects or []:
            ob = ob if isinstance(ob, dict) else {"type": ob}
            at = t + float(ob.get("at", 0.0))
            kind = ob.get("type")
            ev.append((at, "pop", 1.0))
            if kind == "question":
                ev.append((at + 0.2, "tick", 0.7))
            elif kind == "storm_cloud":
                ev.append((at + 0.1, "rumble", 0.9))
            elif kind in ("lightbulb", "rainbow", "sun", "moon_phases"):
                ev.append((at + 0.15, "ding", 0.6))
            elif kind in ("octopus", "fish"):
                ev.append((at + 0.1, "bubble", 0.6))
        if sc.card:
            ev.append((t + float(sc.card.get("at", 0.2)), "tada", 1.0))
        for g in getattr(sc, "graphics", None) or []:
            at = t + float(g.get("at", 0.0))
            kind = g.get("type")
            if kind == "stamp":
                ev.append((at + 0.18, "boing", 0.9))
            elif kind == "map":
                ev.append((at + 0.4, "whoosh", 1.0))
                ev.append((at + 0.4 + float(g.get("fly", 2.2)), "ding", 0.8))
            elif kind == "counter":
                dur = float(g.get("dur", 1.6))
                for k in range(8):
                    ev.append((at + dur * (k / 8) ** 0.6, "tick", 0.35))
                ev.append((at + dur, "tada", 1.0))
            elif kind == "list":
                for k in range(len(g.get("items", []))):
                    ev.append((at + k * float(g.get("gap", 0.5)), "pop", 0.8))
            elif kind == "flag":
                ev.append((at, "sparkle", 0.8))
            elif kind == "cta":
                ev.append((at, "chime", 0.9))
            else:  # title, tag
                ev.append((at, "pop", 0.7))
        if i == n - 1:
            ev.append((t + max(0.0, sc.duration - 2.9), "chime", 1.0))  # "Takip et" kartı
        if len(ev) == before:
            ev.append((t + 0.1, "pop", 0.6))  # sessiz sahne kalmasın
        t += sc.duration
    return ev
