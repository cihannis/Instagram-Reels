"""Ses efektleri: tamamen sentezlenir (telifsiz), stereo 48 kHz, seslendirmenin altına karışır."""
from __future__ import annotations

import wave

import numpy as np

RATE = 48000
_RNG = np.random.default_rng(11)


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


# ================= sinematik efektler (katmanlı, stereo, yankılı) =================

def _noise(n: int, seed: int = 0) -> np.ndarray:
    return np.random.default_rng(seed).standard_normal(n)


def _sweep_filter(x: np.ndarray, centers: np.ndarray, width: float = 0.35) -> np.ndarray:
    """Zamanla kayan bant geçiren süzgeç (STFT üzerinde Gauss maske). centers: her blok için Hz."""
    blk, hop = 2048, 512
    win = np.hanning(blk)
    out = np.zeros(len(x) + blk)
    norm = np.zeros(len(x) + blk)
    freqs = np.fft.rfftfreq(blk, 1 / RATE)
    nb = max(1, (len(x) - blk) // hop + 1)
    for b in range(nb):
        i = b * hop
        seg = x[i:i + blk]
        if len(seg) < blk:
            seg = np.pad(seg, (0, blk - len(seg)))
        c = centers[min(len(centers) - 1, int(b * len(centers) / nb))]
        lf = np.log(np.maximum(freqs, 20) / c)
        mask = np.exp(-0.5 * (lf / width) ** 2)
        y = np.fft.irfft(np.fft.rfft(seg * win) * mask)
        out[i:i + blk] += y * win
        norm[i:i + blk] += win ** 2
    return (out / np.maximum(norm, 1e-3))[: len(x)]


def _lowpass(x: np.ndarray, hz: float) -> np.ndarray:
    a = np.exp(-2 * np.pi * hz / RATE)
    y = np.empty_like(x)
    acc = 0.0
    for i, v in enumerate(x):
        acc = (1 - a) * v + a * acc
        y[i] = acc
    return y


def _reverb(st: np.ndarray, size: float = 1.2, mix: float = 0.25, seed: int = 3) -> np.ndarray:
    """Basit stereo oda yankısı: üstel sönen, dekorele gürültü IR ile konvolüsyon."""
    n = int(RATE * size)
    t = np.arange(n) / RATE
    out = np.zeros((st.shape[0] + n - 1, 2))
    for ch in range(2):
        ir = _noise(n, seed + ch) * np.exp(-t * 6.0 / size)
        ir[: int(RATE * 0.012)] = 0  # ön gecikme
        ir /= np.sqrt(np.sum(ir ** 2))
        L = 1 << int(np.ceil(np.log2(st.shape[0] + n)))
        wet = np.fft.irfft(np.fft.rfft(st[:, ch], L) * np.fft.rfft(ir, L), L)[: st.shape[0] + n - 1]
        out[:, ch] = wet * mix
        out[: st.shape[0], ch] += st[:, ch] * (1 - mix * 0.5)
    return out


def _pan(mono: np.ndarray, pan) -> np.ndarray:
    """pan: -1 sol ... +1 sağ (sabit sayı ya da örnek başına dizi), eş güç."""
    p = np.broadcast_to(np.asarray(pan, dtype=float), mono.shape)
    a = (p + 1) * np.pi / 4
    return np.stack([mono * np.cos(a), mono * np.sin(a)], axis=1)


def swoosh(dur: float = 0.7, up: bool = True) -> np.ndarray:
    n = int(RATE * dur)
    t = np.linspace(0, 1, n)
    x = _noise(n, 1) + 0.5 * _noise(n, 2)
    f0, f1 = (250, 4200) if up else (3500, 300)
    nb = max(2, (n - 2048) // 512 + 1)
    cs = np.geomspace(f0, f1, nb) * (1 + 0.15 * np.sin(np.linspace(0, np.pi, nb)))
    y = _sweep_filter(x, cs, 0.45)
    env = np.sin(np.pi * np.clip(t, 0, 1)) ** 1.6
    y = y * env
    st = _pan(y, np.linspace(-0.8, 0.8, n))
    return _reverb(st, 0.9, 0.22)


def whoosh_short() -> np.ndarray:
    return swoosh(0.38, up=True)


def impact(dur: float = 1.6) -> np.ndarray:
    n = int(RATE * dur)
    t = np.arange(n) / RATE
    f = 62 * np.exp(-t * 2.2) + 32
    sub = np.sin(2 * np.pi * np.cumsum(f) / RATE) * np.exp(-t * 5.0)
    body = _lowpass(_noise(n, 4), 900) * np.exp(-t * 18) * 3.0
    click = np.zeros(n)
    k = int(0.004 * RATE)
    click[:k] = _noise(k, 5) * np.linspace(1, 0, k) * 0.8
    mono = np.tanh(1.6 * (sub * 1.1 + body + click))
    return _reverb(_pan(mono, 0.0), 1.0, 0.22)


def riser(dur: float = 1.1) -> np.ndarray:
    n = int(RATE * dur)
    t = np.linspace(0, 1, n)
    nb = max(2, (n - 2048) // 512 + 1)
    y = _sweep_filter(_noise(n, 6), np.geomspace(400, 6000, nb), 0.5) * t ** 2.2
    tone = np.sin(2 * np.pi * np.cumsum(220 + 660 * t ** 2) / RATE) * 0.25 * t ** 2
    st = _pan(y + tone, np.sin(t * 20) * 0.3)
    return _reverb(st, 0.8, 0.2)


def cash(dur: float = 1.2) -> np.ndarray:
    n = int(RATE * dur)
    t = np.arange(n) / RATE
    out = np.zeros(n)
    for st, base in ((0.0, 2093), (0.09, 2637)):
        k = int(st * RATE)
        tt = t[: n - k]
        bell = sum(a * np.sin(2 * np.pi * base * m * tt) * np.exp(-tt * d)
                   for m, a, d in ((1, 0.6, 4.5), (2.76, 0.3, 7), (5.4, 0.15, 10), (8.9, 0.08, 14)))
        out[k:] += bell
    drawer = _lowpass(_noise(n, 7), 2500) * np.exp(-np.maximum(t - 0.18, 0) * 14) * (t > 0.18) * 0.7
    return _reverb(_pan(out + drawer, 0.15), 1.0, 0.22)


def flyby(dur: float = 2.4) -> np.ndarray:
    n = int(RATE * dur)
    t = np.linspace(-1, 1, n)
    nb = max(2, (n - 2048) // 512 + 1)
    tb = np.linspace(-1, 1, nb)
    y = _sweep_filter(_noise(n, 8), 500 + 500 / (1 + 4 * tb ** 2) - 150 * tb, 0.7)
    rumble = _lowpass(_noise(n, 9), 160) * 3
    env = 1 / (1 + 6 * t ** 2) * np.sin(np.pi * (t + 1) / 2) ** 2
    st = _pan((y + rumble) * env, np.clip(t * 1.2, -1, 1))
    return _reverb(st, 1.0, 0.2)


def ui_pop() -> np.ndarray:
    n = int(RATE * 0.16)
    t = np.arange(n) / RATE
    f = 520 + 900 * (1 - np.exp(-t * 60))
    tone = np.sin(2 * np.pi * np.cumsum(f) / RATE) * np.exp(-t * 32)
    click = _lowpass(_noise(n, 10), 6000) * np.exp(-t * 300) * 0.4
    return _reverb(_pan(tone + click, 0.0), 0.3, 0.07)


def wood_tick() -> np.ndarray:
    n = int(RATE * 0.06)
    t = np.arange(n) / RATE
    y = _sweep_filter(_noise(n + 2048, 11), np.array([1900.0]), 0.25)[:n] * np.exp(-t * 90)
    return _pan(y, 0.0)


def bell() -> np.ndarray:
    n = int(RATE * 1.4)
    t = np.arange(n) / RATE
    y = sum(a * np.sin(2 * np.pi * 1318 * m * t) * np.exp(-t * d)
            for m, a, d in ((1, 0.6, 3), (2.0, 0.25, 5), (3.01, 0.12, 7), (4.2, 0.06, 9)))
    return _reverb(_pan(y, 0.0), 1.4, 0.3)


# ---------- yumuşak seyahat paleti: kâğıt, boğuk damga, yumuşak pop/tık, marimba tınısı ----------
def _fade(x: np.ndarray, a: float = 0.006, r: float = 0.04) -> np.ndarray:
    """Tıklamasız başlangıç/bitiş için yumuşak kenarlar."""
    x = x.copy()
    na, nr = max(1, int(RATE * a)), max(1, int(RATE * r))
    x[:na] *= np.sin(np.linspace(0, np.pi / 2, na)) ** 2
    x[-nr:] *= np.cos(np.linspace(0, np.pi / 2, nr)) ** 2
    return x


def paper(dur: float = 0.42) -> np.ndarray:
    """Kâğıt hışırtısı / masada kayma: orta frekanslı, tepesiz, yumuşak zarf."""
    n = int(RATE * dur)
    t = np.linspace(0, 1, n)
    nb = max(2, (n - 2048) // 512 + 1)
    y = _sweep_filter(_noise(n, 21), np.geomspace(900, 1500, nb), 0.55)
    grain = 1 + 0.35 * _lowpass(_noise(n, 22), 40) * 6  # düzensiz sürtünme
    y = y * np.clip(grain, 0.3, 2) * np.sin(np.pi * t) ** 1.2
    st = _pan(_fade(y, 0.02, 0.08), np.linspace(-0.25, 0.25, n))
    return _reverb(st, 0.5, 0.12)


def thud() -> np.ndarray:
    """Boğuk damga 'tok'u: alçak, kısa, tiz bileşensiz."""
    n = int(RATE * 0.45)
    t = np.arange(n) / RATE
    f = 135 + 70 * np.exp(-t * 40)  # telefon hoparlöründe de duyulsun
    body = np.sin(2 * np.pi * np.cumsum(f) / RATE) * np.exp(-t * 14)
    tap = _sweep_filter(_noise(n + 2048, 23), np.array([650.0]), 0.5)[:n] * np.exp(-t * 55) * 0.8
    return _reverb(_pan(_fade(body + tap, 0.003, 0.08), 0.0), 0.6, 0.1)


def soft_pop() -> np.ndarray:
    """Yumuşak 'pup': ahşap/baloncuk benzeri, tıklama yok."""
    n = int(RATE * 0.18)
    t = np.arange(n) / RATE
    f = 380 + 160 * np.exp(-t * 30)
    y = np.sin(2 * np.pi * np.cumsum(f) / RATE) * np.exp(-t * 26)
    return _reverb(_pan(_fade(y, 0.006, 0.05), 0.0), 0.35, 0.08)


def soft_tick() -> np.ndarray:
    """Kısa, yuvarlak 'tık' (kalem dokunuşu gibi)."""
    n = int(RATE * 0.07)
    t = np.arange(n) / RATE
    y = np.sin(2 * np.pi * 900 * t) * np.exp(-t * 70) * np.hanning(n) ** 0.3
    return _pan(_fade(y, 0.002, 0.02), 0.0)


def soft_chime() -> np.ndarray:
    """Marimba tınısında iki nota (Do-Mi): sıcak, kısa, tiz kulak tırmalamaz."""
    n = int(RATE * 1.1)
    t = np.arange(n) / RATE
    y = np.zeros(n)
    for k, f in enumerate((523.25, 659.25)):
        st = int(RATE * 0.09 * k)
        tt = t[: n - st]
        note = (np.sin(2 * np.pi * f * tt) + 0.18 * np.sin(2 * np.pi * f * 4 * tt) * np.exp(-tt * 18)) * np.exp(-tt * 4.5)
        y[st:] += note * (0.85 if k else 1.0)
    return _reverb(_pan(_fade(y, 0.004, 0.2), 0.0), 1.0, 0.18)


def soft_whoosh() -> np.ndarray:
    """Geçiş için yumuşak hava sesi: tizleri kesik, uzun yükselme."""
    n = int(RATE * 0.75)
    t = np.linspace(0, 1, n)
    nb = max(2, (n - 2048) // 512 + 1)
    y = _sweep_filter(_noise(n, 24), np.geomspace(300, 1400, nb), 0.6)
    y = y * np.sin(np.pi * t) ** 2.2
    return _reverb(_pan(y, np.linspace(-0.6, 0.6, n)), 0.8, 0.18)


def soft_flyby() -> np.ndarray:
    """Uzaktan geçen uçak: alçak uğultu, keskin tepe yok."""
    n = int(RATE * 2.2)
    t = np.linspace(-1, 1, n)
    y = _lowpass(_noise(n, 25), 420) * 4 + _lowpass(_noise(n, 26), 120) * 3
    env = 1 / (1 + 5 * t ** 2) * np.sin(np.pi * (t + 1) / 2) ** 2
    return _reverb(_pan(y * env, np.clip(t, -1, 1) * 0.8), 0.9, 0.15)


def _soften_bus(buf: np.ndarray) -> np.ndarray:
    """Tüm efekt kanalında tizleri yumuşat (3 kHz üstü kademeli kıs, 9 kHz üstü belirgin kıs)."""
    L = buf.shape[0]
    fr = np.fft.rfftfreq(L, 1 / RATE)
    g = 1 / np.sqrt(1 + (fr / 4500.0) ** 4)
    for ch in range(buf.shape[1]):
        buf[:, ch] = np.fft.irfft(np.fft.rfft(buf[:, ch]) * g, L)
    return buf


SOUNDS = {"whoosh": whoosh, "boing": boing, "pop": pop, "ding": ding, "chime": chime,
          "tada": tada, "sparkle": sparkle, "slide_up": slide_up, "wow": wow, "tick": tick,
          "steps": steps, "brr": brr, "rumble": rumble, "bubble": bubble,
          "swoosh": swoosh, "whoosh_short": whoosh_short, "impact": impact, "riser": riser, "cash": cash,
          "flyby": flyby, "ui_pop": ui_pop, "wood_tick": wood_tick, "bell": bell,
          "paper": paper, "thud": thud, "soft_pop": soft_pop, "soft_tick": soft_tick, "soft_chime": soft_chime,
          "soft_whoosh": soft_whoosh, "soft_flyby": soft_flyby}


def render(events: list[tuple[float, str, float]], total: float, out_path: str, volume: float = 0.5,
           soft: bool = True) -> str:
    """events: (zaman_sn, ses_adı, şiddet 0-1)."""
    buf = np.zeros((int(RATE * (total + 3.0)), 2))
    cache: dict[str, np.ndarray] = {}
    for t0, name, gain in events:
        if name not in cache:
            raw = SOUNDS[name]()
            if raw.ndim == 1:
                raw = np.stack([raw, raw], axis=1)
            k = min(len(raw) // 3, int(RATE * 0.35))  # kuyrukta yumuşak bitiş (kesik duyulmasın)
            raw = raw.copy()
            raw[-k:] *= np.linspace(1, 0, k)[:, None] ** 2
            raw[: int(RATE * 0.002)] *= np.linspace(0, 1, int(RATE * 0.002))[:, None]
            cache[name] = raw / (np.max(np.abs(raw)) or 1.0)  # her ses aynı tepe seviyede
        snd = cache[name] * gain
        st = max(0, int(t0 * RATE))
        en = min(len(buf), st + len(snd))
        if en > st:
            buf[st:en] += snd[: en - st]
    if soft:
        buf = _soften_bus(buf)
    peak = np.max(np.abs(buf)) or 1.0
    buf = np.tanh(buf / peak * 1.2) / np.tanh(1.2) * volume * (0.75 if soft else 1.0)  # yumuşak sınırlayıcı
    with wave.open(out_path, "wb") as w:
        w.setnchannels(2)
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
        pro = bool(getattr(sc, "graphics", None) or getattr(sc, "stock", None))
        if i == 0:
            ev.append((0.05, "soft_chime" if pro else "sparkle", 0.6 if pro else 0.9))  # kanca
        elif transitions[i - 1] != "none":
            ev.append((t - 0.4, "soft_whoosh", 0.6) if pro else (t - 0.35, "whoosh", 1.0))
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
            if kind == "stamp":  # pasaport kayar, damga boğuk 'tok'
                ev.append((at - 0.55, "paper", 0.45))
                ev.append((at + 0.12, "thud", 0.85))
            elif kind == "map":
                ev.append((at, "paper", 0.4))
                ev.append((at + 0.5, "soft_flyby", 0.4))
                ev.append((at + 0.5 + float(g.get("fly", 2.2)), "soft_pop", 0.35))
            elif kind == "counter":
                dur = float(g.get("dur", 1.6))
                for k in range(5):
                    ev.append((at + dur * (k / 5) ** 0.7, "soft_tick", 0.25))
                ev.append((at + dur, "soft_chime", 0.5))
            elif kind == "list":
                ev.append((at, "paper", 0.5))
                for k in range(len(g.get("items", []))):
                    ev.append((at + 0.4 + k * float(g.get("gap", 0.4)), "soft_tick", 0.3))
            elif kind == "tag":
                ev.append((at, "paper", 0.5))
                ev.append((at + 0.35, "soft_pop", 0.3))
            elif kind == "flag":
                ev.append((at, "paper", 0.4))
                ev.append((at + 0.85, "thud", 0.45))
            elif kind == "idcard":
                ev.append((at, "paper", 0.5))
                for f in g.get("fields", []) or []:
                    if isinstance(f, dict) and f.get("at") is not None:
                        ev.append((t + float(f["at"]), "soft_tick", 0.22))
            elif kind == "place":
                ev.append((at + 0.25, "soft_pop", 0.35))
            elif kind == "cta":
                ev.append((at, "paper", 0.45))
            elif kind == "social":
                for k in range(3):
                    ev.append((at + k * 0.18, "soft_pop", 0.3))
                    ev.append((at + 0.75 + k * 0.45, "soft_tick", 0.3))
                ev.append((at + 0.75 + 2 * 0.45 + 0.1, "soft_chime", 0.4))
            elif kind == "title" and i > 0:
                ev.append((at, "soft_pop", 0.3))
        if i == n - 1 and not any(g.get("type") == "social" for g in (getattr(sc, "graphics", None) or [])):
            ev.append((t + max(0.0, sc.duration - 2.9), "chime", 1.0))  # "Takip et" kartı
        if len(ev) == before:
            ev.append((t + 0.1, "pop", 0.6))  # sessiz sahne kalmasın
        t += sc.duration
    return ev
