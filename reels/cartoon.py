"""Ücretsiz, tamamen yerel çizgi film animasyonu.

Hiçbir görsel API'si kullanılmaz: arka planlar ve karakterler Pillow ile çizilir,
konuşan karakterin ağzı seslendirmenin ses seviyesine göre oynar, karakterler
göz kırpar ve hafifçe zıplar. Kareler doğrudan ffmpeg'e aktarılır.
"""
from __future__ import annotations

import math
import random
import subprocess
import wave
from functools import lru_cache

import numpy as np
from PIL import Image, ImageDraw

W, H, FPS = 1080, 1920, 30
SS = 2  # kenar yumuşatma için süper örnekleme katsayısı
GROUND_Y = 1330  # karakterlerin ayak hizası

KINDS = ("fox", "cat", "bear", "rabbit", "owl", "blob")
DEFAULT_COLORS = {
    "fox": "#F97316", "cat": "#94A3B8", "bear": "#92400E",
    "rabbit": "#F5F5F4", "owl": "#8B5E3C", "blob": "#22C55E",
}
SETTINGS = ("meadow", "forest", "night", "beach", "city", "space", "room")


# ---------------- yardımcılar ----------------

def _rgb(c) -> tuple[int, int, int]:
    if isinstance(c, (tuple, list)):
        return tuple(int(v) for v in c[:3])  # type: ignore[return-value]
    c = c.lstrip("#")
    return tuple(int(c[i:i + 2], 16) for i in (0, 2, 4))  # type: ignore[return-value]


def _shade(c, f: float) -> tuple[int, int, int]:
    r, g, b = _rgb(c)
    if f < 1:
        return int(r * f), int(g * f), int(b * f)
    return tuple(int(v + (255 - v) * (f - 1)) for v in (r, g, b))  # type: ignore[return-value]


def _vgrad(img: Image.Image, top, bottom, y0: int = 0, y1: int | None = None) -> None:
    d = ImageDraw.Draw(img)
    y1 = img.height if y1 is None else y1
    a, b = _rgb(top), _rgb(bottom)
    for y in range(y0, y1):
        f = (y - y0) / max(1, y1 - y0 - 1)
        d.line([(0, y), (img.width, y)], fill=tuple(int(a[k] + (b[k] - a[k]) * f) for k in range(3)))


def _e(d: ImageDraw.ImageDraw, cx, cy, rx, ry, **kw) -> None:
    d.ellipse([cx - rx, cy - ry, cx + rx, cy + ry], **kw)


# ---------------- arka planlar ----------------

def _cloud(d, x, y, s, col=(255, 255, 255)):
    for dx, dy, r in ((0, 0, 60), (60, -25, 70), (125, 0, 58), (60, 20, 60)):
        _e(d, x + dx * s, y + dy * s, r * s, r * s * 0.85, fill=col)


def _tree(d, x, base, s, leaf, trunk=(120, 72, 40)):
    d.rounded_rectangle([x - 28 * s, base - 260 * s, x + 28 * s, base], 14 * s, fill=trunk)
    for dx, dy, r in ((0, -380, 150), (-95, -290, 115), (95, -290, 115), (0, -250, 120)):
        _e(d, x + dx * s, base + dy * s, r * s, r * s, fill=leaf, outline=_shade(leaf, 0.7), width=int(8 * s))


def _hills(d, w, y, col, amp, phase, outline=None):
    pts = [(0, H * SS)]
    for x in range(0, w + 40, 40):
        pts.append((x, y + amp * math.sin(x / w * math.pi * 2 + phase)))
    pts.append((w, H * SS))
    d.polygon(pts, fill=col, outline=outline)


@lru_cache(maxsize=16)
def background(setting: str, seed: int = 0) -> Image.Image:
    rnd = random.Random(seed)
    w, h = W * SS, H * SS
    img = Image.new("RGB", (w, h))
    d = ImageDraw.Draw(img)
    g = GROUND_Y * SS

    if setting in ("meadow", "forest"):
        _vgrad(img, "#7DD3FC", "#E0F2FE", 0, g)
        _e(d, w * 0.8, h * 0.11, 150, 150, fill="#FDE047")
        _e(d, w * 0.8, h * 0.11, 190, 190, outline="#FEF08A", width=14)
        for _ in range(3):
            _cloud(d, rnd.uniform(0, w * 0.7), rnd.uniform(h * 0.06, h * 0.3), rnd.uniform(1.2, 2))
        _hills(d, w, g - 260, "#86EFAC", 90, rnd.uniform(0, 6))
        if setting == "forest":
            for x in (w * 0.08, w * 0.92, w * 0.3, w * 0.7):
                _tree(d, x, g - 140, rnd.uniform(1.7, 2.3), "#16A34A")
        else:
            for _ in range(2):
                _tree(d, rnd.choice((w * 0.1, w * 0.9)), g - 160, 1.6, "#22C55E")
        _hills(d, w, g - 40, "#4ADE80", 30, rnd.uniform(0, 6))
        for _ in range(60):  # çiçekler
            x, y = rnd.uniform(0, w), rnd.uniform(g + 60, h)
            col = rnd.choice(["#F472B6", "#FDE047", "#FFFFFF", "#A78BFA"])
            for a in range(5):
                _e(d, x + 18 * math.cos(a * 1.26), y + 18 * math.sin(a * 1.26), 13, 13, fill=col)
            _e(d, x, y, 10, 10, fill="#F59E0B")

    elif setting == "night":
        _vgrad(img, "#0B1026", "#3B2A6B", 0, g)
        for _ in range(160):
            x, y, r = rnd.uniform(0, w), rnd.uniform(0, g * 0.8), rnd.uniform(2, 6)
            _e(d, x, y, r, r, fill=(255, 255, rnd.randint(200, 255)))
        _e(d, w * 0.75, h * 0.12, 170, 170, fill="#FEF9C3")
        _e(d, w * 0.75 + 70, h * 0.12 - 40, 160, 160, fill="#13183A")  # hilal
        _hills(d, w, g - 220, "#1E3A5F", 80, rnd.uniform(0, 6))
        for x in (w * 0.07, w * 0.93):
            _tree(d, x, g - 120, 2.2, "#14532D", trunk=(70, 45, 30))
        _hills(d, w, g - 30, "#166534", 25, rnd.uniform(0, 6))

    elif setting == "beach":
        _vgrad(img, "#38BDF8", "#BAE6FD", 0, int(g * 0.72))
        _e(d, w * 0.2, h * 0.12, 140, 140, fill="#FDE047")
        _cloud(d, w * 0.55, h * 0.1, 1.8)
        _vgrad(img, "#0EA5E9", "#0369A1", int(g * 0.72), g - 60)
        for y in range(int(g * 0.74), g - 60, 70):
            for x in range(0, w, 160):
                d.arc([x, y, x + 120, y + 40], 200, 340, fill="#E0F2FE", width=8)
        _hills(d, w, g - 60, "#FDE68A", 20, 1.0)
        for _ in range(25):
            _e(d, rnd.uniform(0, w), rnd.uniform(g, h), 8, 6, fill="#F59E0B")

    elif setting == "city":
        _vgrad(img, "#FDA4AF", "#FDE68A", 0, g)
        x = -40
        while x < w:
            bw, bh = rnd.randint(220, 380), rnd.randint(600, 1500)
            col = rnd.choice(["#6366F1", "#8B5CF6", "#EC4899", "#0EA5E9", "#14B8A6"])
            d.rounded_rectangle([x, g - bh, x + bw, g], 18, fill=col, outline=_shade(col, 0.7), width=8)
            for wy in range(g - bh + 50, g - 80, 110):
                for wx in range(x + 35, x + bw - 60, 85):
                    d.rounded_rectangle([wx, wy, wx + 50, wy + 65], 8,
                                        fill="#FEF9C3" if rnd.random() < 0.6 else _shade(col, 0.75))
            x += bw + rnd.randint(10, 40)
        d.rectangle([0, g, w, h], fill="#9CA3AF")
        for x in range(0, w, 240):
            d.rectangle([x, g + 160, x + 130, g + 185], fill="#F9FAFB")

    elif setting == "space":
        _vgrad(img, "#020617", "#312E81", 0, h)
        for _ in range(260):
            x, y, r = rnd.uniform(0, w), rnd.uniform(0, h), rnd.uniform(2, 7)
            _e(d, x, y, r, r, fill="white")
        _e(d, w * 0.25, h * 0.14, 190, 190, fill="#F472B6")
        d.arc([w * 0.25 - 330, h * 0.14 - 70, w * 0.25 + 330, h * 0.14 + 70], 160, 380, fill="#FBCFE8", width=22)
        _e(d, w * 0.85, h * 0.3, 90, 90, fill="#FACC15")
        _hills(d, w, g - 20, "#64748B", 40, 2.0)
        for _ in range(12):
            _e(d, rnd.uniform(0, w), rnd.uniform(g + 40, h), rnd.uniform(30, 70), 20, fill="#475569")

    else:  # room
        _vgrad(img, "#FEF3C7", "#FDE68A", 0, g)
        for x in range(0, w, 120):
            d.line([(x, 0), (x, g)], fill="#FCD34D", width=10)
        d.rounded_rectangle([w * 0.3, h * 0.08, w * 0.7, h * 0.3], 20, fill="#7DD3FC", outline="#92400E", width=24)
        d.line([(w * 0.5, h * 0.08), (w * 0.5, h * 0.3)], fill="#92400E", width=18)
        d.line([(w * 0.3, h * 0.19), (w * 0.7, h * 0.19)], fill="#92400E", width=18)
        d.rectangle([0, g - 40, w, h], fill="#B45309")
        for x in range(0, w, 260):
            d.line([(x, g - 40), (x, h)], fill="#92400E", width=8)
        _e(d, w * 0.5, g + 330, 700, 160, fill="#F87171")

    return img.resize((W, H), Image.LANCZOS)


# ---------------- karakterler ----------------

CW, CH = 440, 560  # karakter kutusu (nihai piksel)


@lru_cache(maxsize=256)
def character(kind: str, color: str, accessory: str, mouth: int, blink: bool) -> Image.Image:
    """`mouth`: 0 kapalı (gülümseme) .. 3 sonuna kadar açık."""
    s = SS
    img = Image.new("RGBA", (CW * s, CH * s), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    base = _rgb(color)
    dark, light = _shade(base, 0.55), _shade(base, 1.55)
    ol = dict(outline=(30, 27, 40), width=7 * s)
    cx = CW * s // 2
    body_cy, head_cy = 400 * s, 215 * s

    # kuyruk
    if kind == "fox":
        d.polygon([(cx + 90 * s, 440 * s), (cx + 215 * s, 330 * s), (cx + 200 * s, 470 * s)], fill=base, **ol)
        d.polygon([(cx + 185 * s, 352 * s), (cx + 215 * s, 330 * s), (cx + 208 * s, 380 * s)], fill="white")
    elif kind == "cat":
        d.arc([cx + 60 * s, 250 * s, cx + 220 * s, 480 * s], 270, 90, fill=dark, width=26 * s)
    elif kind == "rabbit":
        _e(d, cx + 115 * s, 470 * s, 38 * s, 38 * s, fill="white", **ol)

    # gövde
    if kind == "blob":
        _e(d, cx, 340 * s, 170 * s, 200 * s, fill=base, **ol)
        _e(d, cx - 60 * s, 250 * s, 40 * s, 25 * s, fill=light)
    else:
        _e(d, cx, body_cy, 120 * s, 135 * s, fill=base, **ol)
        _e(d, cx, body_cy + 25 * s, 75 * s, 95 * s, fill=light if kind != "rabbit" else (255, 228, 230))
        for fx in (-60, 60):  # ayaklar
            _e(d, cx + fx * s, 525 * s, 50 * s, 28 * s, fill=dark, **ol)
        if kind == "owl":
            for fx in (-1, 1):  # kanatlar
                _e(d, cx + fx * 115 * s, 410 * s, 45 * s, 100 * s, fill=dark, **ol)
        else:
            for fx in (-1, 1):  # kollar
                _e(d, cx + fx * 120 * s, 400 * s, 32 * s, 60 * s, fill=base, **ol)

    # kulaklar
    if kind in ("fox", "cat"):
        for fx in (-1, 1):
            p = [(cx + fx * 55 * s, 120 * s), (cx + fx * 150 * s, 30 * s), (cx + fx * 150 * s, 160 * s)]
            d.polygon(p, fill=base, **ol)
            d.polygon([(cx + fx * 85 * s, 125 * s), (cx + fx * 140 * s, 65 * s), (cx + fx * 140 * s, 145 * s)],
                      fill=(255, 210, 220) if kind == "cat" else (40, 30, 30))
    elif kind == "bear":
        for fx in (-1, 1):
            _e(d, cx + fx * 115 * s, 105 * s, 52 * s, 52 * s, fill=base, **ol)
            _e(d, cx + fx * 115 * s, 105 * s, 26 * s, 26 * s, fill=light)
    elif kind == "rabbit":
        for fx, tilt in ((-1, -12), (1, 14)):
            _e(d, cx + fx * 60 * s + tilt * s, 40 * s, 38 * s, 115 * s, fill=base, **ol)
            _e(d, cx + fx * 60 * s + tilt * s, 45 * s, 18 * s, 85 * s, fill=(255, 200, 210))
    elif kind == "owl":
        for fx in (-1, 1):
            d.polygon([(cx + fx * 80 * s, 120 * s), (cx + fx * 150 * s, 55 * s), (cx + fx * 140 * s, 150 * s)],
                      fill=dark, **ol)

    # kafa
    if kind != "blob":
        _e(d, cx, head_cy, 160 * s, 140 * s, fill=base, **ol)
        if kind == "fox":
            d.polygon([(cx - 150 * s, 230 * s), (cx, 345 * s), (cx + 150 * s, 230 * s), (cx, 270 * s)], fill="white")
        elif kind == "owl":
            for fx in (-1, 1):
                _e(d, cx + fx * 62 * s, 205 * s, 70 * s, 70 * s, fill=light)
        elif kind in ("bear", "cat"):
            _e(d, cx, 270 * s, 70 * s, 50 * s, fill=light)
        elif kind == "rabbit":
            _e(d, cx, 270 * s, 60 * s, 42 * s, fill="white")

    # gözler
    ey = 200 * s if kind != "blob" else 290 * s
    for fx in (-1, 1):
        ex = cx + fx * 62 * s
        if blink:
            d.arc([ex - 36 * s, ey - 20 * s, ex + 36 * s, ey + 25 * s], 20, 160, fill=(30, 27, 40), width=8 * s)
        else:
            _e(d, ex, ey, 40 * s, 46 * s, fill="white", outline=(30, 27, 40), width=5 * s)
            _e(d, ex + 6 * s, ey + 6 * s, 22 * s, 26 * s, fill=(30, 27, 40))
            _e(d, ex + 13 * s, ey - 4 * s, 8 * s, 8 * s, fill="white")
    # yanaklar
    for fx in (-1, 1):
        _e(d, cx + fx * 110 * s, ey + 70 * s, 26 * s, 15 * s, fill=(251, 146, 160))

    # burun / gaga
    ny = ey + 55 * s
    if kind == "owl":
        d.polygon([(cx - 22 * s, ny - 15 * s), (cx + 22 * s, ny - 15 * s), (cx, ny + 22 * s)], fill="#F59E0B",
                  outline=(30, 27, 40), width=4 * s)
    elif kind != "blob":
        _e(d, cx, ny, 20 * s, 14 * s, fill=(30, 27, 40))

    # ağız
    my = ny + 40 * s
    if mouth == 0:
        d.arc([cx - 40 * s, my - 30 * s, cx + 40 * s, my + 15 * s], 20, 160, fill=(30, 27, 40), width=7 * s)
    else:
        mh = (10 + mouth * 13) * s
        mw = (28 + mouth * 4) * s
        _e(d, cx, my, mw, mh, fill=(120, 20, 40), outline=(30, 27, 40), width=6 * s)
        _e(d, cx, my + mh * 0.5, mw * 0.6, mh * 0.4, fill=(244, 114, 130))

    # aksesuarlar
    if accessory == "scarf":
        d.rounded_rectangle([cx - 115 * s, 330 * s, cx + 115 * s, 372 * s], 20 * s, fill="#3B82F6", **ol)
        d.rounded_rectangle([cx + 40 * s, 350 * s, cx + 85 * s, 450 * s], 14 * s, fill="#3B82F6", **ol)
    elif accessory == "bowtie":
        d.polygon([(cx, 350 * s), (cx - 55 * s, 325 * s), (cx - 55 * s, 380 * s)], fill="#EF4444", **ol)
        d.polygon([(cx, 350 * s), (cx + 55 * s, 325 * s), (cx + 55 * s, 380 * s)], fill="#EF4444", **ol)
        _e(d, cx, 350 * s, 14 * s, 14 * s, fill="#B91C1C")
    elif accessory == "glasses":
        for fx in (-1, 1):
            _e(d, cx + fx * 62 * s, ey, 52 * s, 52 * s, outline=(30, 27, 40), width=8 * s)
        d.line([(cx - 12 * s, ey), (cx + 12 * s, ey)], fill=(30, 27, 40), width=8 * s)
    elif accessory == "hat":
        d.rounded_rectangle([cx - 120 * s, 75 * s, cx + 120 * s, 100 * s], 10 * s, fill="#1F2937")
        d.rounded_rectangle([cx - 75 * s, -5 * s, cx + 75 * s, 85 * s], 12 * s, fill="#1F2937")
        d.rectangle([cx - 75 * s, 55 * s, cx + 75 * s, 75 * s], fill="#EF4444")
    elif accessory == "bow":
        d.polygon([(cx + 60 * s, 95 * s), (cx + 20 * s, 60 * s), (cx + 20 * s, 130 * s)], fill="#EC4899", **ol)
        d.polygon([(cx + 60 * s, 95 * s), (cx + 100 * s, 60 * s), (cx + 100 * s, 130 * s)], fill="#EC4899", **ol)

    return img.resize((CW, CH), Image.LANCZOS)


# ---------------- efektler ----------------

def _star(d, x, y, r, col="#FDE047", outline="#F59E0B"):
    pts = []
    for i in range(10):
        rr = r if i % 2 == 0 else r * 0.45
        a = -math.pi / 2 + i * math.pi / 5
        pts.append((x + rr * math.cos(a), y + rr * math.sin(a)))
    d.polygon(pts, fill=col, outline=outline)


def _heart(d, x, y, r, col="#F43F5E"):
    _e(d, x - r * 0.5, y, r * 0.55, r * 0.55, fill=col)
    _e(d, x + r * 0.5, y, r * 0.55, r * 0.55, fill=col)
    d.polygon([(x - r * 1.02, y + r * 0.15), (x + r * 1.02, y + r * 0.15), (x, y + r * 1.25)], fill=col)


def draw_props(frame: Image.Image, props: list[str], t: float, dur: float, seed: int) -> None:
    d = ImageDraw.Draw(frame)
    rnd = random.Random(seed)
    for prop in props:
        if prop == "star":
            _star(d, W / 2, 560 + 25 * math.sin(t * 2.5), 90 + 10 * math.sin(t * 6))
        elif prop == "shooting_star":
            p = min(1.0, t / max(0.5, dur * 0.6))
            x, y = W * (0.95 - 0.8 * p), 220 + 650 * p
            for k in range(14):
                _e(d, x + k * 22, y - k * 18, 14 - k, 14 - k, fill=(255, 250, 200))
            _star(d, x, y, 46)
        elif prop == "sparkles":
            for _ in range(18):
                x, y, ph = rnd.uniform(60, W - 60), rnd.uniform(250, 1250), rnd.uniform(0, 6.28)
                r = 10 + 14 * max(0.0, math.sin(t * 4 + ph))
                if r > 11:
                    _star(d, x, y, r, col="#FFFFFF", outline="#FDE047")
        elif prop == "hearts":
            for i in range(8):
                ph = rnd.uniform(0, 1)
                x = rnd.uniform(120, W - 120) + 30 * math.sin(t * 2 + i)
                y = 1250 - ((t * 0.25 + ph) % 1.0) * 1000
                _heart(d, x, y, 36)
        elif prop == "rain":
            for _ in range(120):
                x, ph = rnd.uniform(0, W), rnd.uniform(0, 1)
                y = ((t * 1.6 + ph) % 1.0) * H
                d.line([(x, y), (x - 8, y + 40)], fill=(186, 230, 253), width=4)
        elif prop == "snow":
            for _ in range(90):
                x, ph = rnd.uniform(0, W), rnd.uniform(0, 1)
                y = ((t * 0.3 + ph) % 1.0) * H
                _e(d, x + 20 * math.sin(t + ph * 9), y, 8, 8, fill="white")
        elif prop == "confetti":
            cols = ["#F43F5E", "#FDE047", "#22C55E", "#3B82F6", "#A855F7"]
            for i in range(80):
                x, ph = rnd.uniform(0, W), rnd.uniform(0, 1)
                y = ((t * 0.5 + ph) % 1.0) * H
                d.rectangle([x, y, x + 16, y + 26], fill=cols[i % len(cols)])


# ---------------- ses -> ağız ----------------

def mouth_levels(wav_path: str, frames: int, fake: bool = False) -> list[int]:
    with wave.open(wav_path, "rb") as w:
        rate = w.getframerate()
        a = np.frombuffer(w.readframes(w.getnframes()), dtype=np.int16).astype(np.float32)
    spf = rate / FPS
    rms = []
    for i in range(frames):
        seg = a[int(i * spf):int((i + 1) * spf)]
        rms.append(float(np.sqrt(np.mean(seg ** 2))) if seg.size else 0.0)
    peak = float(np.percentile(rms, 95)) if any(rms) else 0.0
    speech_frames = int(len(a) / spf)
    out = []
    for i, r in enumerate(rms):
        if fake:  # sessiz test sesi: konuşma süresince yapay ağız hareketi
            out.append([0, 2, 3, 1, 2, 0][i // 3 % 6] if i < speech_frames else 0)
        elif peak <= 0 or r < peak * 0.12:
            out.append(0)
        else:
            out.append(min(3, 1 + int(r / peak * 2.5)))
    return out


# ---------------- sahne çizimi ----------------

def render_scene(out: str, *, duration: float, audio: str, setting: str, cast: list[dict],
                 speaker: str | None, props: list[str], seed: int, fake_audio: bool = False) -> str:
    frames = max(1, round(duration * FPS))
    bg = background(setting if setting in SETTINGS else "meadow", seed % 3)
    mouths = mouth_levels(audio, frames, fake=fake_audio)

    n = max(1, len(cast))
    xs = {1: [0.5], 2: [0.29, 0.71], 3: [0.18, 0.5, 0.82]}.get(n, [(i + 0.5) / n for i in range(n)])
    rnd = random.Random(seed)
    blink_at = [[rnd.uniform(0.3, 2.5) + k * rnd.uniform(2.5, 4.0) for k in range(int(duration / 2) + 3)]
                for _ in cast]

    proc = subprocess.Popen(
        ["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24",
         "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-", "-c:v", "libx264", "-preset", "medium",
         "-crf", "20", "-pix_fmt", "yuv420p", out],
        stdin=subprocess.PIPE)
    assert proc.stdin
    scale = 1.0 if n <= 2 else 0.82
    for f in range(frames):
        t = f / FPS
        frame = bg.copy()
        for i, c in enumerate(cast):
            talking = speaker is not None and c["name"] == speaker
            mouth = mouths[f] if talking else 0
            blink = any(0 <= t - b < 0.12 for b in blink_at[i])
            sprite = character(c["kind"], c["color"], c.get("accessory", ""), mouth, blink)
            bob = abs(math.sin(t * (7 if talking and mouth else 2) + i)) * (22 if talking and mouth else 8)
            sq = 1 + (0.03 * math.sin(t * 14) if talking and mouth else 0)
            sw, sh = int(CW * scale * sq), int(CH * scale / sq)
            spr = sprite.resize((sw, sh), Image.BILINEAR) if (sw, sh) != sprite.size else sprite
            x = int(W * xs[i] - sw / 2)
            y = int(GROUND_Y - sh - bob)
            ground = frame.getpixel((int(W * xs[i]), GROUND_Y + 10))
            _e(ImageDraw.Draw(frame), W * xs[i], GROUND_Y - 4, sw * 0.32 - bob, 18, fill=_shade(ground, 0.7))
            frame.paste(spr, (x, y), spr)
        draw_props(frame, props, t, duration, seed)
        proc.stdin.write(frame.tobytes())
    proc.stdin.close()
    if proc.wait() != 0:
        raise RuntimeError("Çizgi film sahnesi kodlanamadı.")
    return out
