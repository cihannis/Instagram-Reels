"""Ücretsiz, tamamen yerel 2.5D çizgi film animasyonu.

Hiçbir görsel API'si kullanılmaz: arka planlar ve karakterler Pillow ile çizilir.

- 2.5D: her parça kabartma haritasından ışıklandırılır (yan ışık, parlama, kenar ışığı),
  parçalar birbirine temas gölgesi düşürür, gözler camsı parlar.
- Uzak plan hafif bulanık (alan derinliği), kamera katmanlı (parallax) hareket eder.
- 7 duygu ifadesi vardır.
- Konuşanın ağzı seslendirmenin ses seviyesine göre oynar, eller jest yapar.
- Karakterler göz kırpar, konuşana bakar; zıplama, yürüme, dans gibi hareketler yapar.
- Bulutlar akar, yıldızlar ışıldar, ateş böcekleri uçar; kamera konuşana yaklaşır.
"""
from __future__ import annotations

import math
import random
import subprocess
import wave
from functools import lru_cache

import numpy as np
from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageFont

W, H, FPS = 1080, 1920, 30
SS = 2  # kenar yumuşatma için süper örnekleme
GROUND_Y = 1330  # karakterlerin ayak hizası
OL = (34, 28, 48)  # çizgi rengi

KINDS = ("adult", "child", "fox", "cat", "dog", "bear", "rabbit", "owl", "penguin", "frog", "blob")
HAIR_STYLES = ("short", "curly", "spiky", "bob", "ponytail", "pigtails", "long", "bald", "bun")
OUTFITS = ("tshirt", "dress", "hoodie", "shirt", "suit", "chef")
CHILD_DEFAULTS = {"hair": "#3B2314", "hair_style": "short", "shirt": "#EF4444", "pants": "#1D4ED8",
                  "shoes": "#1F2937", "outfit": "tshirt", "freckles": False}
ADULT_DEFAULTS = {"hair": "#2B1B12", "hair_style": "short", "shirt": "#2563EB", "pants": "#374151",
                  "shoes": "#1F2937", "outfit": "shirt", "tie": "#DC2626", "beard": False, "mustache": False,
                  "belly": False, "freckles": False}
HUMAN_KEYS = frozenset(CHILD_DEFAULTS) | frozenset(ADULT_DEFAULTS)
DEFAULT_COLORS = {
    "adult": "#E8B98F", "child": "#F1C9A5", "fox": "#F97316", "cat": "#94A3B8", "dog": "#D6A266", "bear": "#92400E", "rabbit": "#F5F5F4",
    "owl": "#8B5E3C", "penguin": "#334155", "frog": "#4ADE80", "blob": "#22C55E",
}
MOODS = ("happy", "neutral", "excited", "surprised", "sad", "angry", "sleepy")
ACTIONS = ("idle", "jump", "walk_in", "walk_out", "dance", "shiver")
POSES = ("idle", "wave", "cheer", "point")
SETTINGS = ("meadow", "forest", "night", "beach", "city", "space", "room", "underwater", "sunset", "kitchen",
            "classroom", "lab", "pizzeria")


# =============== renk ve şekil yardımcıları ===============

def _rgb(c) -> tuple[int, int, int]:
    if isinstance(c, (tuple, list)):
        return tuple(int(v) for v in c[:3])  # type: ignore[return-value]
    c = c.lstrip("#")
    return tuple(int(c[i:i + 2], 16) for i in (0, 2, 4))  # type: ignore[return-value]


def _shade(c, f: float) -> tuple[int, int, int]:
    """f<1 koyulaştırır, f>1 açar."""
    r, g, b = _rgb(c)
    if f < 1:
        return int(r * f), int(g * f), int(b * f)
    return tuple(min(255, int(v + (255 - v) * (f - 1))) for v in (r, g, b))  # type: ignore[return-value]


def _lum(c) -> float:
    r, g, b = _rgb(c)
    return 0.299 * r + 0.587 * g + 0.114 * b


def E(cx, cy, rx, ry):
    return lambda d, f, o, w: d.ellipse([cx - rx, cy - ry, cx + rx, cy + ry], fill=f, outline=o, width=w)


def Poly(pts):
    return lambda d, f, o, w: d.polygon(pts, fill=f, outline=o, width=w)


def RE(cx, cy, rx, ry, theta):
    """Döndürülmüş elips (theta radyan)."""
    ct, st = math.cos(theta), math.sin(theta)
    pts = []
    for k in range(48):
        a = 2 * math.pi * k / 48
        x, y = rx * math.cos(a), ry * math.sin(a)
        pts.append((cx + x * ct - y * st, cy + x * st + y * ct))
    return Poly(pts)


def Multi(*shapes):
    def f(d, fill, o, w):
        for s in shapes:
            s(d, fill, o, w)
    f.union = True  # dış çizgi yalnızca birleşik şeklin kenarına çizilir
    return f


_LIGHT = np.array([-0.55, -0.68, 0.48]); _LIGHT /= np.linalg.norm(_LIGHT)
_HALF = _LIGHT + np.array([0.0, 0.0, 1.0]); _HALF /= np.linalg.norm(_HALF)
_DEFAULT = object()


def _box_blur(a: np.ndarray, r: int) -> np.ndarray:
    """Ondalıklı (bantlanmasız) kutu bulanıklığı, iki eksende."""
    if r < 1:
        return a
    for axis in (0, 1):
        pad = [(0, 0), (0, 0)]
        pad[axis] = (r + 1, r)
        c = np.cumsum(np.pad(a, pad, mode="edge"), axis=axis, dtype=np.float64)
        if axis == 0:
            a = (c[2 * r + 1:] - c[:-(2 * r + 1)]) / (2 * r + 1)
        else:
            a = (c[:, 2 * r + 1:] - c[:, :-(2 * r + 1)]) / (2 * r + 1)
    return a.astype(np.float32)


def _gauss(a: np.ndarray, sigma: float) -> np.ndarray:
    r = max(1, int(sigma * 0.9))
    for _ in range(3):  # 3 kutu bulanıklığı ≈ Gauss
        a = _box_blur(a, r)
    return a


def _shade3d(m_img: Image.Image, color, depth: float, rim_color, spec: float, sss: float = 0.0) -> Image.Image:
    """2.5D aydınlatma: şeklin kabartma haritasından normal hesaplanır, Lambert + parlama + kenar ışığı."""
    m = np.asarray(m_img, np.float32) / 255.0
    bb = m_img.getbbox()
    bw, bh = bb[2] - bb[0], bb[3] - bb[1]
    sigma = max(2.0, min(bw, bh) * 0.2 * depth)
    h = np.sqrt(np.clip(_gauss(m, sigma), 0, 1))
    gy, gx = np.gradient(h)
    k = sigma * 1.5
    nx, ny = -gx * k, -gy * k
    inv = 1.0 / np.sqrt(nx * nx + ny * ny + 1.0)
    nx, ny, nz = nx * inv, ny * inv, inv
    lam = np.clip(nx * _LIGHT[0] + ny * _LIGHT[1] + nz * _LIGHT[2], 0, 1)
    sp = np.clip(nx * _HALF[0] + ny * _HALF[1] + nz * _HALF[2], 0, 1) ** 36 * spec
    fres = np.clip(1 - nz, 0, 1) ** 2 * np.clip(-nx * 0.6 + ny * 0.4 + 0.5, 0, 1)  # arka/alt kenar ışığı
    base = np.array(_rgb(color), np.float32) / 255.0
    rim = np.array(_rgb(rim_color), np.float32) / 255.0
    flat = 0.48 + 0.62 * _LIGHT[2]  # kameraya bakan düz yüzey asıl rengini korusun
    rgb = base[None, None, :] * ((0.48 + 0.62 * lam) * (0.97 / flat))[..., None]
    if sss:  # deri altı saçılma: gölgeler griye değil sıcak kırmızıya kayar
        rgb += ((1 - lam) * sss)[..., None] * np.array([0.30, 0.06, 0.02], np.float32)[None, None, :]
    rgb += fres[..., None] * rim[None, None, :] * 0.55
    rgb += sp[..., None] * 0.9
    rgb = np.clip(rgb, 0, 1) * 255
    out = np.dstack([rgb, m * 255]).astype(np.uint8)
    return Image.fromarray(out, "RGBA")


class Painter:
    """Şekilleri çizen yardımcı. depth>0 ise 2.5D aydınlatma ve temas gölgesi uygulanır."""

    def __init__(self, img: Image.Image, depth: float = 0.0, ao: float = 0.0,
                 rim_color=(255, 240, 215), auto_outline: bool = False):
        self.img = img
        self.depth, self.ao, self.rim_color, self.auto_outline = depth, ao, rim_color, auto_outline

    def part(self, shape, color, *, shade=0.34, rim=0.28, outline=_DEFAULT, width=None, light=None,
             depth=None, ao=None, spec=0.55, sss=0.0):
        depth = self.depth if depth is None else depth
        ao = self.ao if ao is None else ao
        col = _rgb(color)
        if outline is _DEFAULT:
            outline = _shade(col, 0.42) if self.auto_outline else OL
        if width is None:
            width = (4 if self.auto_outline else 6) * SS
        w, h = self.img.size
        m = Image.new("L", (w, h), 0)
        shape(ImageDraw.Draw(m), 255, None, 0)
        bb = m.getbbox()
        if not bb:
            return
        bw, bh = bb[2] - bb[0], bb[3] - bb[1]
        union = getattr(shape, "union", False) and outline
        ao_sig = max(2.0, min(bw, bh) * 0.06)
        ao_off = (int(bw * 0.03) + 2, int(bh * 0.05) + 2)
        pad = 4 + (width if union else 0) + (int(ao_sig * 3) + max(ao_off) if ao else 0)
        x0, y0, x1, y1 = max(0, bb[0] - pad), max(0, bb[1] - pad), min(w, bb[2] + pad), min(h, bb[3] + pad)
        m = m.crop((x0, y0, x1, y1))
        size = m.size

        if ao:  # temas gölgesi: alttaki çizime düşen yumuşak gölge
            sm = Image.new("L", size, 0)
            sm.paste(m, ao_off)
            sm = sm.filter(ImageFilter.GaussianBlur(ao_sig)).point(lambda v, a=ao: int(v * a))
            if self.img.mode == "RGBA":
                sm = ImageChops.multiply(sm, self.img.crop((x0, y0, x1, y1)).getchannel("A"))
            dark = Image.new("RGBA", size, (25, 15, 40, 0))
            dark.putalpha(sm)
            if self.img.mode == "RGBA":
                self.img.alpha_composite(dark, (x0, y0))
            else:
                self.img.paste(dark, (x0, y0), dark)

        if depth:
            layer = _shade3d(m, col, depth, self.rim_color, spec, sss)
        else:
            layer = Image.new("RGBA", size, (0, 0, 0, 0))
            layer.paste(col + (255,), (0, 0) + size, m)
            dx, dy = max(2, int(bw * 0.13)), max(2, int(bh * 0.15))
            if shade:
                sm = Image.new("L", size, 0)
                sm.paste(m, (-dx, -dy))
                sh = ImageChops.subtract(m, sm).filter(ImageFilter.GaussianBlur(max(1, dx * 0.45)))
                sh = ImageChops.multiply(sh, m).point(lambda v, s=shade: int(v * s))
                layer.paste(_shade(col, 0.55) + (255,), (0, 0) + size, sh)
            if rim:
                rm = Image.new("L", size, 0)
                rm.paste(m, (dx // 2, dy // 2))
                hl = ImageChops.subtract(m, rm).filter(ImageFilter.GaussianBlur(max(1, dx * 0.3)))
                hl = ImageChops.multiply(hl, m).point(lambda v, s=rim: int(v * s))
                layer.paste((light or _shade(col, 1.7)) + (255,), (0, 0) + size, hl)
        if union:
            k = width | 1
            edge = ImageChops.subtract(m.filter(ImageFilter.MaxFilter(k)), m.filter(ImageFilter.MinFilter(3)))
            layer.paste(_rgb(outline) + (255,), (0, 0) + size, edge)
        if self.img.mode == "RGBA":
            self.img.alpha_composite(layer, (x0, y0))
        else:
            self.img.paste(layer, (x0, y0), layer)
        if outline and not union:
            shape(ImageDraw.Draw(self.img), None, outline, width)


def _vgrad(img: Image.Image, top, bottom, y0: int = 0, y1: int | None = None) -> None:
    d = ImageDraw.Draw(img)
    y1 = img.height if y1 is None else y1
    a, b = _rgb(top), _rgb(bottom)
    for y in range(y0, y1):
        f = (y - y0) / max(1, y1 - y0 - 1)
        d.line([(0, y), (img.width, y)], fill=tuple(int(a[k] + (b[k] - a[k]) * f) for k in range(3)))


@lru_cache(maxsize=32)
def _glow(radius: int, color, strength: float = 1.0) -> Image.Image:
    size = radius * 6  # bulanıklık kenara ulaşmasın diye geniş tuval
    g = Image.new("L", (size, size), 0)
    ImageDraw.Draw(g).ellipse([radius * 2, radius * 2, radius * 4, radius * 4], fill=int(255 * strength))
    g = g.filter(ImageFilter.GaussianBlur(radius * 0.8))
    img = Image.new("RGBA", (size, size), _rgb(color) + (0,))
    img.putalpha(g)
    return img


# =============== arka planlar ===============

def _paste_glow(img: Image.Image, radius: int, color, strength: float, cx: float, cy: float,
                scale: float = 2.0) -> None:
    gl = _glow(radius, color, strength)
    gl = gl.resize((int(gl.width * scale), int(gl.height * scale)))
    img.paste(gl, (int(cx - gl.width / 2), int(cy - gl.height / 2)), gl)


def _tree(p: Painter, x, base, s, leaf, trunk=(120, 72, 40)):
    p.part(lambda d, f, o, w: d.rounded_rectangle([x - 30 * s, base - 270 * s, x + 30 * s, base], 14 * s,
                                                  fill=f, outline=o, width=w), trunk, width=4 * SS,
           outline=_shade(trunk, 0.45), depth=0.6, ao=0.2)
    blobs = [(-95, -290, 115), (95, -290, 115), (0, -250, 120), (0, -390, 150)]
    p.part(Multi(*[E(x + dx * s, base + dy * s, r * s, r * s) for dx, dy, r in blobs]), leaf,
           outline=_shade(leaf, 0.5), width=4 * SS, depth=0.55, ao=0.25)


def _hills(w, y, amp, phase, h):
    pts = [(0, h)] + [(x, y + amp * math.sin(x / w * math.pi * 2 + phase)) for x in range(0, w + 40, 40)] + [(w, h)]
    return Poly(pts)


def _bush(p: Painter, x, y, s, col):
    p.part(Multi(E(x - 60 * s, y, 70 * s, 55 * s), E(x + 60 * s, y, 70 * s, 55 * s), E(x, y - 35 * s, 80 * s, 65 * s)),
           col, outline=_shade(col, 0.5), width=4 * SS, depth=0.6, ao=0.25)


@lru_cache(maxsize=16)
def background(setting: str, seed: int = 0) -> Image.Image:
    """Statik arka plan (bulut ve yıldız gibi hareketli katmanlar hariç)."""
    rnd = random.Random(seed)
    w, h = W * SS, H * SS
    img = Image.new("RGB", (w, h))
    p = Painter(img)
    d = ImageDraw.Draw(img)
    g = GROUND_Y * SS

    if setting in ("meadow", "forest"):
        _vgrad(img, "#60C5F8", "#E0F2FE", 0, g)
        _paste_glow(img, 260, "#FEF9C3", 0.9, w * 0.8, h * 0.11)
        p.part(E(w * 0.8, h * 0.11, 150, 150), "#FDE047", outline=None, depth=0.5, spec=0.2)
        p.part(_hills(w, g - 300, 110, rnd.uniform(0, 6), h), "#A7E8B8", outline=None, shade=0.2)
        p.part(_hills(w, g - 180, 70, rnd.uniform(0, 6), h), "#86EFAC", outline=None, shade=0.25)
        if setting == "forest":
            for x in (w * 0.07, w * 0.93, w * 0.3, w * 0.7):
                _tree(p, x, g - 120, rnd.uniform(1.8, 2.3), "#22A04A")
        else:
            _tree(p, w * 0.1, g - 150, 1.6, "#2BB35A")
            _tree(p, w * 0.92, g - 170, 1.4, "#2BB35A")
        p.part(_hills(w, g - 40, 30, rnd.uniform(0, 6), h), "#4ADE80", outline=None, shade=0.25)
        _bush(p, w * 0.18, g + 10, 1.6, "#16A34A")
        _bush(p, w * 0.85, g + 30, 1.4, "#16A34A")
        for _ in range(70):  # çiçekler
            x, y = rnd.uniform(0, w), rnd.uniform(g + 120, h)
            col = rnd.choice(["#F472B6", "#FDE047", "#FFFFFF", "#A78BFA", "#FB7185"])
            for a in range(5):
                d.ellipse([x + 18 * math.cos(a * 1.26) - 13, y + 18 * math.sin(a * 1.26) - 13,
                           x + 18 * math.cos(a * 1.26) + 13, y + 18 * math.sin(a * 1.26) + 13], fill=col)
            d.ellipse([x - 10, y - 10, x + 10, y + 10], fill="#F59E0B")
        for _ in range(140):  # çim tutamları
            x, y = rnd.uniform(0, w), rnd.uniform(g + 40, h)
            for k in (-1, 0, 1):
                d.line([(x, y), (x + k * 14, y - 40)], fill="#22C55E", width=6)

    elif setting == "night":
        _vgrad(img, "#0B1026", "#3B2A6B", 0, g)
        mx, my = int(w * 0.75), int(h * 0.12)
        _paste_glow(img, 300, "#FEF9C3", 0.5, mx, my)
        p.part(E(mx, my, 170, 170), "#FEF9C3", outline=None, depth=0.9, spec=0.1)
        for cx, cy, r in ((-50, -40, 30), (40, 50, 22), (60, -60, 16)):  # ay kraterleri
            d.ellipse([mx + cx - r, my + cy - r, mx + cx + r, my + cy + r], fill="#EDE9C0")
        p.part(_hills(w, g - 240, 90, rnd.uniform(0, 6), h), "#1E3A5F", outline=None, shade=0.2)
        for x in (w * 0.06, w * 0.94):
            _tree(p, x, g - 100, 2.2, "#14532D", trunk=(70, 45, 30))
        p.part(_hills(w, g - 30, 25, rnd.uniform(0, 6), h), "#166534", outline=None, shade=0.25)
        _bush(p, w * 0.2, g + 20, 1.5, "#14532D")
        _bush(p, w * 0.82, g + 40, 1.3, "#14532D")
        for _ in range(120):
            x, y = rnd.uniform(0, w), rnd.uniform(g + 40, h)
            for k in (-1, 0, 1):
                d.line([(x, y), (x + k * 14, y - 40)], fill="#15803D", width=6)

    elif setting == "beach":
        _vgrad(img, "#38BDF8", "#BAE6FD", 0, int(g * 0.72))
        _paste_glow(img, 200, "#FEF9C3", 0.8, w * 0.2, h * 0.12)
        p.part(E(w * 0.2, h * 0.12, 140, 140), "#FDE047", outline=None, depth=0.5, spec=0.2)
        _vgrad(img, "#0EA5E9", "#0369A1", int(g * 0.72), g - 60)
        for y in range(int(g * 0.74), g - 60, 70):
            for x in range(rnd.randint(-80, 0), w, 160):
                d.arc([x, y, x + 120, y + 40], 200, 340, fill="#E0F2FE", width=8)
        p.part(_hills(w, g - 60, 20, 1.0, h), "#FDE68A", outline=None, shade=0.2)
        # palmiye
        px, pb = w * 0.88, g - 20
        p.part(Poly([(px - 40, pb), (px + 40, pb), (px - 60, pb - 900), (px - 110, pb - 900)]), "#A16207", width=8, depth=0.5)
        for ang in (-150, -110, -60, -20, 20):
            a = math.radians(ang)
            p.part(RE(px - 85 + math.cos(a) * 200, pb - 920 + math.sin(a) * 120, 230, 55, a), "#16A34A",
                   outline=_shade("#16A34A", 0.5), width=6, depth=0.6, ao=0.2)
        for _ in range(25):
            x, y = rnd.uniform(0, w), rnd.uniform(g, h)
            d.ellipse([x - 8, y - 6, x + 8, y + 6], fill="#F59E0B")
        p.part(RE(w * 0.2, g + 400, 90, 60, 0.3), "#F472B6", width=6, depth=1.0, ao=0.3)  # deniz kabuğu

    elif setting == "city":
        _vgrad(img, "#FDA4AF", "#FDE68A", 0, g)
        x = -40
        while x < w:  # arka sıra (soluk)
            bw, bh = rnd.randint(200, 320), rnd.randint(900, 1700)
            d.rectangle([x, g - bh, x + bw, g], fill="#F9A8D4")
            x += bw + 10
        x = -40
        while x < w:
            bw, bh = rnd.randint(220, 380), rnd.randint(600, 1400)
            col = rnd.choice(["#6366F1", "#8B5CF6", "#EC4899", "#0EA5E9", "#14B8A6"])
            p.part(lambda dd, f, o, ww, x=x, bw=bw, bh=bh: dd.rounded_rectangle([x, g - bh, x + bw, g], 18, fill=f,
                                                                               outline=o, width=ww),
                   col, outline=_shade(col, 0.5), width=8, depth=0.25, ao=0.3)
            for wy in range(g - bh + 50, g - 80, 110):
                for wx in range(x + 35, x + bw - 60, 85):
                    d.rounded_rectangle([wx, wy, wx + 50, wy + 65], 8,
                                        fill="#FEF9C3" if rnd.random() < 0.6 else _shade(col, 0.75))
            x += bw + rnd.randint(10, 40)
        d.rectangle([0, g, w, h], fill="#9CA3AF")
        d.rectangle([0, g, w, g + 40], fill="#6B7280")
        for x in range(0, w, 240):
            d.rectangle([x, g + 200, x + 130, g + 225], fill="#F9FAFB")

    elif setting == "space":
        _vgrad(img, "#020617", "#312E81", 0, h)
        for _ in range(200):
            x, y, r = rnd.uniform(0, w), rnd.uniform(0, h), rnd.uniform(2, 6)
            d.ellipse([x - r, y - r, x + r, y + r], fill="white")
        _paste_glow(img, 200, "#F472B6", 0.5, w * 0.25, h * 0.14)
        p.part(E(w * 0.25, h * 0.14, 190, 190), "#F472B6", outline=None, depth=1.0)
        d.arc([w * 0.25 - 330, h * 0.14 - 70, w * 0.25 + 330, h * 0.14 + 70], 160, 380, fill="#FBCFE8", width=22)
        p.part(E(w * 0.85, h * 0.3, 90, 90), "#FACC15", outline=None, depth=1.0)
        p.part(_hills(w, g - 20, 40, 2.0, h), "#64748B", outline=None, shade=0.3)
        for _ in range(10):
            cx, cy, r = rnd.uniform(0, w), rnd.uniform(g + 80, h), rnd.uniform(40, 80)
            p.part(E(cx, cy, r, r * 0.35), "#475569", outline=None, depth=0.8)

    elif setting == "underwater":
        _vgrad(img, "#38BDF8", "#0C4A6E", 0, h)
        for k in range(6):  # ışık huzmeleri
            x = w * (0.1 + 0.17 * k)
            ray = Image.new("L", (w, h), 0)
            ImageDraw.Draw(ray).polygon([(x - 60, 0), (x + 60, 0), (x + 260, g), (x + 60, g)], fill=40)
            ray = ray.filter(ImageFilter.GaussianBlur(30))
            img.paste((224, 242, 254), (0, 0, w, h), ray)
        p.part(_hills(w, g - 60, 35, 1.3, h), "#FDE68A", outline=None, depth=0.25)
        for x, col in ((w * 0.08, "#F472B6"), (w * 0.9, "#FB923C"), (w * 0.75, "#A78BFA")):  # mercanlar
            br = [RE(x + dx, g - 150 - abs(dx) * 0.4, 34, 150, dx / 300) for dx in (-90, 0, 90)]
            p.part(Multi(*br), col, outline=_shade(col, 0.5), width=6, depth=0.6, ao=0.2)
        for x in (w * 0.25, w * 0.6, w * 0.97):  # yosunlar
            for k in range(3):
                pts = [(x + k * 40 + 30 * math.sin(yy / 90.0), yy) for yy in range(int(g - 700 + k * 60), g + 20, 30)]
                d.line(pts, fill="#15803D", width=26, joint="curve")
        for _ in range(8):
            cx, cy = rnd.uniform(0, w), rnd.uniform(g + 100, h)
            p.part(E(cx, cy, rnd.uniform(60, 110), rnd.uniform(35, 55)), "#78716C", outline=None, depth=0.7)

    elif setting == "sunset":
        _vgrad(img, "#4C1D95", "#F97316", 0, int(g * 0.75))
        _vgrad(img, "#F97316", "#FDBA74", int(g * 0.75), g - 80)
        _paste_glow(img, 260, "#FDE68A", 0.9, w * 0.5, g * 0.72)
        p.part(E(w * 0.5, g * 0.72, 220, 220), "#FDBA74", outline=None, depth=0.3, spec=0.1)
        _vgrad(img, "#7C2D12", "#431407", g - 80, h)
        for y in range(g - 60, h, 60):  # suda yansıma
            ww = 300 * (1 - (y - g) / (h - g + 1)) + 60
            d.line([(w * 0.5 - ww, y), (w * 0.5 + ww, y)], fill="#FDBA74", width=10)
        for cx, cy, sc in ((w * 0.2, h * 0.18, 1.6), (w * 0.8, h * 0.28, 1.2)):
            p.part(Multi(E(cx, cy, 160 * sc, 50 * sc), E(cx + 120 * sc, cy - 20 * sc, 110 * sc, 45 * sc)),
                   "#F9A8D4", outline=None, depth=0.5, spec=0)
        p.part(Poly([(0, g - 80), (w * 0.12, g - 260), (w * 0.24, g - 80)]), "#2E1065", outline=None, depth=0.2)
        p.part(Poly([(w * 0.7, g - 80), (w * 0.86, g - 330), (w, g - 150), (w, g - 80)]), "#2E1065",
               outline=None, depth=0.2)

    elif setting == "kitchen":
        _vgrad(img, "#ECFEFF", "#CFFAFE", 0, g)
        for y in range(0, g, 160):
            for x in range((y // 160) % 2 * 80, w, 160):
                d.rectangle([x, y, x + 150, y + 150], fill="#E0F2FE", outline="#BAE6FD", width=6)
        p.part(lambda dd, f, o, ww: dd.rounded_rectangle([w * 0.06, h * 0.06, w * 0.38, h * 0.62], 40, fill=f,
                                                         outline=o, width=ww), "#F1F5F9", outline=_shade("#F1F5F9", 0.6),
               width=10, depth=0.25, ao=0.3)  # buzdolabı
        d.line([(w * 0.06, h * 0.25), (w * 0.38, h * 0.25)], fill="#94A3B8", width=10)
        d.rounded_rectangle([w * 0.33, h * 0.12, w * 0.35, h * 0.2], 10, fill="#64748B")
        d.rounded_rectangle([w * 0.33, h * 0.3, w * 0.35, h * 0.42], 10, fill="#64748B")
        p.part(lambda dd, f, o, ww: dd.rounded_rectangle([w * 0.5, h * 0.08, w * 0.92, h * 0.3], 20, fill=f,
                                                         outline=o, width=ww), "#7DD3FC", outline="#0E7490", width=20,
               depth=0.15)
        p.part(lambda dd, f, o, ww: dd.rectangle([w * 0.42, h * 0.5, w, h * 0.62], fill=f, outline=o, width=ww),
               "#F59E0B", outline=_shade("#F59E0B", 0.5), width=8, depth=0.2, ao=0.3)  # tezgah
        for x, col in ((w * 0.55, "#EF4444"), (w * 0.7, "#22C55E"), (w * 0.84, "#FACC15")):  # meyveler
            p.part(E(x, h * 0.48, 55, 55), col, depth=1.0)
        d.rectangle([0, g - 40, w, h], fill="#E5E7EB")
        for y in range(g - 40, h, 180):
            for x in range(((y - g) // 180) % 2 * 180, w, 360):
                d.rectangle([x, y, x + 180, y + 180], fill="#9CA3AF")

    elif setting == "pizzeria":
        _vgrad(img, "#B45309", "#7C2D12", 0, g)
        bw, bh = 150, 62  # tuğla duvar
        for row, y in enumerate(range(0, g, bh)):
            for x in range(-(row % 2) * bw // 2, w, bw):
                shade = rnd.uniform(0.85, 1.12)
                d.rectangle([x + 5, y + 5, x + bw - 5, y + bh - 5], fill=_shade("#C2410C", shade))
        # odun fırını
        ox, oy = w * 0.5, g - 330
        p.part(lambda dd, f, o, ww: dd.chord([ox - 520, oy - 560, ox + 520, oy + 480], 180, 360, fill=f, outline=o,
                                             width=ww), "#D6D3D1", outline="#57534E", width=12, depth=0.6, ao=0.3)
        p.part(lambda dd, f, o, ww: dd.rectangle([ox - 560, oy - 40, ox + 560, oy + 300], fill=f, outline=o,
                                                 width=ww), "#A8A29E", outline="#57534E", width=12, depth=0.3)
        p.part(lambda dd, f, o, ww: dd.chord([ox - 230, oy - 330, ox + 230, oy + 130], 180, 360, fill=f, outline=o,
                                             width=ww), "#1C1917", outline="#44403C", width=14, depth=0.2)
        _paste_glow(img, 260, "#FB923C", 0.95, ox, oy - 60)
        d = ImageDraw.Draw(img)
        for k, (dx, hh, col) in enumerate(((-90, 120, "#F97316"), (0, 170, "#FACC15"), (90, 110, "#EF4444"),
                                           (-40, 90, "#FDE047"), (45, 130, "#FB923C"))):
            d.polygon([(ox + dx - 55, oy - 30), (ox + dx, oy - 30 - hh), (ox + dx + 55, oy - 30)], fill=col)
        for k in range(5):  # odunlar
            d.rounded_rectangle([ox - 150 + k * 60, oy - 40, ox - 100 + k * 60, oy - 15], 10, fill="#78350F")
        # tezgah
        p.part(lambda dd, f, o, ww: dd.rectangle([0, g - 210, w, g - 40], fill=f, outline=o, width=ww),
               "#92400E", outline="#451A03", width=10, depth=0.25, ao=0.3)
        d.rectangle([0, g - 225, w, g - 205], fill="#78350F")
        # zemin: kırmızı-beyaz damalı
        d.rectangle([0, g - 40, w, h], fill="#F5F5F4")
        for y in range(g - 40, h, 170):
            for x in range(((y - g) // 170) % 2 * 170, w, 340):
                d.rectangle([x, y, x + 170, y + 170], fill="#DC2626")

    elif setting == "classroom":
        _vgrad(img, "#FEF3C7", "#FDE68A", 0, g)
        p.part(lambda dd, f, o, ww: dd.rounded_rectangle([w * 0.08, h * 0.08, w * 0.92, h * 0.4], 30, fill=f,
                                                         outline=o, width=ww), "#166534", outline="#92400E", width=36,
               depth=0.12)
        font = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 150)
        d.text((w * 0.18, h * 0.13), "2 + 3 = 5", font=font, fill=(240, 253, 244))
        d.text((w * 0.72, h * 0.25), "?", font=ImageFont.truetype(
            "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 260), fill=(254, 249, 195))
        d.arc([w * 0.15, h * 0.26, w * 0.45, h * 0.38], 200, 340, fill=(240, 253, 244), width=14)
        d.rectangle([w * 0.1, h * 0.4, w * 0.9, h * 0.415], fill="#92400E")
        for x in (w * 0.05, w * 0.95):  # kitap rafı / saksı
            p.part(lambda dd, f, o, ww, x=x: dd.rounded_rectangle([x - 90, g - 330, x + 90, g - 140], 30, fill=f,
                                                                  outline=o, width=ww), "#EA580C", depth=0.5, ao=0.3)
            p.part(Multi(E(x, g - 420, 120, 110), E(x - 80, g - 360, 80, 70), E(x + 80, g - 360, 80, 70)), "#16A34A",
                   outline=_shade("#16A34A", 0.5), width=6, depth=0.6)
        d.rectangle([0, g - 40, w, h], fill="#B45309")
        for x in range(0, w, 220):
            d.line([(x, g - 40), (x, h)], fill="#92400E", width=8)

    elif setting == "lab":
        _vgrad(img, "#E0E7FF", "#C7D2FE", 0, g)
        for row, sy in enumerate((h * 0.24, h * 0.46)):  # raflar ve şişeler
            d.rectangle([w * 0.04, sy, w * 0.96, sy + 30], fill="#64748B")
            for k, col in enumerate(("#22C55E", "#3B82F6", "#EC4899", "#F59E0B")):
                x = w * (0.15 + 0.235 * k)
                f = 1.9
                if (k + row) % 2:
                    p.part(Multi(E(x, sy - 80 * f, 75 * f, 80 * f), lambda dd, ff, o, ww, x=x, sy=sy: dd.rectangle(
                        [x - 25 * f, sy - 230 * f, x + 25 * f, sy - 140 * f], fill=ff, outline=o, width=ww)),
                        "#E0F2FE", outline="#64748B", width=8, depth=0.5, spec=0.9)
                    p.part(E(x, sy - 60 * f, 62 * f, 55 * f), col, outline=None, depth=0.6, spec=0.9)
                else:
                    p.part(Poly([(x - 30 * f, sy - 230 * f), (x + 30 * f, sy - 230 * f), (x + 85 * f, sy),
                                 (x - 85 * f, sy)]), "#E0F2FE", outline="#64748B", width=8, depth=0.4, spec=0.9)
                    p.part(Poly([(x - 55 * f, sy - 80 * f), (x + 55 * f, sy - 80 * f), (x + 82 * f, sy - 6),
                                 (x - 82 * f, sy - 6)]), col, outline=None, depth=0.4, spec=0.9)
        d.rectangle([0, g - 40, w, h], fill="#CBD5E1")
        for y in range(g - 40, h, 160):
            for x in range(0, w, 160):
                d.rectangle([x, y, x + 156, y + 156], fill="#E2E8F0")

    else:  # room
        _vgrad(img, "#FEF3C7", "#FDE68A", 0, g)
        for x in range(0, w, 120):
            d.line([(x, 0), (x, g)], fill="#FCD34D", width=10)
        p.part(lambda dd, f, o, ww: dd.rounded_rectangle([w * 0.3, h * 0.08, w * 0.7, h * 0.3], 20, fill=f,
                                                         outline=o, width=ww), "#7DD3FC", outline="#92400E",
               width=24, shade=0.15)
        d.line([(w * 0.5, h * 0.08), (w * 0.5, h * 0.3)], fill="#92400E", width=18)
        d.line([(w * 0.3, h * 0.19), (w * 0.7, h * 0.19)], fill="#92400E", width=18)
        # raf ve kitaplar
        d.rectangle([w * 0.05, h * 0.36, w * 0.3, h * 0.37], fill="#92400E")
        bx = w * 0.06
        for col in ("#EF4444", "#3B82F6", "#22C55E", "#A855F7", "#F59E0B"):
            bh = rnd.randint(120, 170)
            d.rectangle([bx, h * 0.36 - bh, bx + 40, h * 0.36], fill=col, outline=OL, width=4)
            bx += 48
        d.rectangle([0, g - 40, w, h], fill="#B45309")
        for x in range(0, w, 260):
            d.line([(x, g - 40), (x, h)], fill="#92400E", width=8)
        p.part(E(w * 0.5, g + 330, 700, 160), "#F87171", outline=None, depth=0.35)

    img = img.resize((W, H), Image.LANCZOS)
    # alan derinliği: uzak plan hafif bulanık, ön plan keskin
    far = img.filter(ImageFilter.GaussianBlur(2.6))
    yy = np.arange(H, dtype=np.float32)[:, None]
    mask = np.clip((GROUND_Y + 120 - yy) / 260, 0, 1) * 255
    img = Image.composite(far, img, Image.fromarray(np.repeat(mask, W, 1).astype(np.uint8), "L"))
    # ışık: güneş/ay yönünden sıcak/soğuk yumuşak aydınlatma
    night = setting in ("night", "space", "underwater")
    lx, ly = {"beach": (0.2 * W, 0.12 * H), "sunset": (0.5 * W, 0.5 * H)}.get(setting, (0.78 * W, 0.12 * H))
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    dist = np.sqrt(((xx - lx) / W) ** 2 + ((yy - ly) / H) ** 2)
    a = np.clip(1 - dist / 0.9, 0, 1) ** 2 * (40 if night else 55)
    tint = (140, 160, 255) if night else (255, 225, 170)
    glow = Image.new("RGB", (W, H), tint)
    img = Image.composite(glow, img, Image.fromarray(a.astype(np.uint8), "L"))
    return img


@lru_cache(maxsize=8)
def _cloud_sprite(seed: int, tint=(255, 255, 255)) -> Image.Image:
    rnd = random.Random(seed)
    s = rnd.uniform(0.8, 1.3)
    cw, ch = int(520 * s) * SS, int(260 * s) * SS
    img = Image.new("RGBA", (cw, ch), (0, 0, 0, 0))
    blobs = [(0.30, 0.62, 0.22), (0.52, 0.45, 0.28), (0.73, 0.62, 0.21), (0.5, 0.7, 0.25)]
    shapes = [E(cw * x, ch * y, cw * r, cw * r * 0.75) for x, y, r in blobs]
    Painter(img, rim_color=(255, 255, 255)).part(Multi(*shapes), tint, outline=None, depth=0.7, spec=0.0)
    return img.resize((cw // SS, ch // SS), Image.LANCZOS)


@lru_cache(maxsize=4)
def _vignette() -> Image.Image:
    y, x = np.mgrid[0:H, 0:W]
    r = np.sqrt(((x - W / 2) / (W * 0.62)) ** 2 + ((y - H * 0.48) / (H * 0.62)) ** 2)
    a = np.clip((r - 0.62) / 0.55, 0, 1) * 105
    return Image.fromarray(a.astype(np.uint8), "L")


def _ambient(frame: Image.Image, setting: str, t: float, seed: int) -> None:
    """Hareketli arka plan katmanları: bulutlar, ışıldayan yıldızlar, ateş böcekleri."""
    rnd = random.Random(seed)
    if setting in ("meadow", "forest", "beach", "city", "sunset"):
        for k in range(3 if setting != "sunset" else 1):
            spr = _cloud_sprite(seed * 10 + k)
            span = W + spr.width
            x = (rnd.uniform(0, span) + t * rnd.uniform(18, 35)) % span - spr.width
            y = int(rnd.uniform(120, 620))
            frame.paste(spr, (int(x), y), spr)
    if setting in ("night", "space"):
        d = ImageDraw.Draw(frame)
        for k in range(28):
            x, y, ph = rnd.uniform(0, W), rnd.uniform(0, GROUND_Y * 0.75), rnd.uniform(0, 6.28)
            b = 0.5 + 0.5 * math.sin(t * rnd.uniform(2, 4) + ph)
            r = 2 + 4 * b
            c = int(180 + 75 * b)
            d.ellipse([x - r, y - r, x + r, y + r], fill=(c, c, 255))
            if b > 0.85:
                d.line([(x - 12, y), (x + 12, y)], fill=(255, 255, 255), width=2)
                d.line([(x, y - 12), (x, y + 12)], fill=(255, 255, 255), width=2)
    if setting == "underwater":
        d = ImageDraw.Draw(frame)
        for k in range(26):
            x0, ph, r = rnd.uniform(0, W), rnd.uniform(0, 1), rnd.uniform(6, 22)
            y = H - ((t * rnd.uniform(0.08, 0.16) + ph) % 1.0) * H
            x = x0 + 14 * math.sin(t * 2 + k)
            d.ellipse([x - r, y - r, x + r, y + r], outline=(224, 242, 254), width=3)
            d.ellipse([x - r * 0.4, y - r * 0.6, x - r * 0.05, y - r * 0.25], fill=(255, 255, 255))
        rnd2 = random.Random(seed + 5)
        for k in range(3):  # yüzen balıklar
            yy = rnd2.uniform(300, 900)
            sp = rnd2.uniform(60, 110)
            x = (rnd2.uniform(0, W + 200) + t * sp) % (W + 200) - 100
            col = rnd2.choice([(250, 204, 21), (251, 113, 133), (56, 189, 248)])
            d.ellipse([x - 40, yy - 22, x + 40, yy + 22], fill=col, outline=OL, width=3)
            d.polygon([(x - 38, yy), (x - 70, yy - 22), (x - 70, yy + 22)], fill=col, outline=OL, width=3)
            d.ellipse([x + 18, yy - 9, x + 28, yy + 1], fill=OL)
    if setting in ("night", "forest"):
        gl = _glow(14, "#FDE68A", 1.0)
        for k in range(12):
            ax, ay = rnd.uniform(80, W - 80), rnd.uniform(GROUND_Y - 600, GROUND_Y + 150)
            ph = rnd.uniform(0, 6.28)
            x = ax + 60 * math.sin(t * 0.8 + ph)
            y = ay + 40 * math.sin(t * 1.3 + ph * 2)
            if math.sin(t * 3 + ph) > -0.3:
                frame.paste(gl, (int(x - gl.width / 2), int(y - gl.height / 2)), gl)


# =============== karakterler ===============

CW, CH = 440, 620  # karakter kutusu (nihai piksel)
OY = 60  # tasarım koordinatlarına üst boşluk

FACE = {  # göz y'si, göz aralığı, göz boyu, ağız uzaklığı
    "default": dict(ey=200, ex=62, eye=(40, 46), my=95),
    "owl": dict(ey=200, ex=64, eye=(44, 46), my=95),
    "penguin": dict(ey=205, ex=55, eye=(34, 40), my=90),
    "frog": dict(ey=95, ex=72, eye=(40, 42), my=170),
    "blob": dict(ey=290, ex=62, eye=(42, 48), my=95),
    "child": dict(ey=228, ex=56, eye=(31, 37), my=78),
    "adult": dict(ey=222, ex=56, eye=(29, 33), my=80),
}

# Yetişkinde kafa, çocuk kafası koordinatlarında çizilip küçültülür.
ADULT_HEAD_SCALE = 0.7
CHILD_HEAD_C = 212   # çocuk kafa merkezi (tasarım y)
ADULT_HEAD_C = 140   # yetişkin kafa merkezi (tasarım y)


def _scaled_layer(img: Image.Image, draw, scale: float = ADULT_HEAD_SCALE) -> None:
    """`draw(layer)` çocuk-kafa koordinatlarında çizer; sonuç küçültülüp yetişkin kafa yerine konur."""
    layer = Image.new("RGBA", img.size, (0, 0, 0, 0))
    draw(layer)
    w, h = img.size
    small = layer.resize((max(1, round(w * scale)), max(1, round(h * scale))), Image.LANCZOS)
    cx, cy_src, cy_dst = w / 2, _Y(CHILD_HEAD_C), _Y(ADULT_HEAD_C)
    off = (round(cx - cx * scale), round(cy_dst - cy_src * scale))
    img.alpha_composite(small, off) if off[0] >= 0 and off[1] >= 0 else img.paste(small, off, small)


def _X(x):
    return CW * SS / 2 + x * SS


def _Y(y):
    return (y + OY) * SS


def _R(r):
    return r * SS


ACCESSORIES = ("chef_hat", "scarf", "bowtie", "glasses", "hat", "bow", "crown", "cape", "mask", "headband", "backpack",
               "badge")
ACC_COLORS = {"chef_hat": "#FFFFFF", "scarf": "#3B82F6", "bowtie": "#EF4444", "hat": "#1F2937", "bow": "#EC4899", "crown": "#FACC15",
              "cape": "#DC2626", "mask": "#1E293B", "headband": "#DC2626", "backpack": "#16A34A",
              "badge": "#FACC15"}


def _accs(accessory: str) -> dict[str, tuple[int, int, int]]:
    """"cape:#2563EB+mask+badge" -> {"cape": renk, "mask": renk, "badge": renk}"""
    out = {}
    for tok in filter(None, (accessory or "").split("+")):
        name, _, col = tok.strip().partition(":")
        out[name] = _rgb(col or ACC_COLORS.get(name, "#64748B"))
    return out


def _arm_shape(side: int, angle_deg: float, rx=30, ry=62, shoulder=(110, 380), length=100):
    a = math.radians(angle_deg)
    dx, dy = side * math.sin(a), math.cos(a)
    sx, sy = side * shoulder[0], shoulder[1]
    cx, cy = sx + dx * length / 2, sy + dy * length / 2
    hand = (sx + dx * length, sy + dy * length)
    return RE(_X(cx), _Y(cy), _R(rx), _R(ry), -side * a), hand


@lru_cache(maxsize=256)
def _body(kind: str, color: str, accessory: str, arms: tuple[int, int], night: bool = False,
          extra: tuple = ()) -> Image.Image:
    img = Image.new("RGBA", (CW * SS, CH * SS), (0, 0, 0, 0))
    p = Painter(img, depth=1.0, ao=0.38, rim_color=(130, 160, 255) if night else (255, 236, 200),
                auto_outline=True)
    if kind == "child":
        _child_body(p, _rgb(color), _accs(accessory), arms, {**CHILD_DEFAULTS, **dict(extra)})
        return img
    if kind == "adult":
        _adult_body(img, p, _rgb(color), _accs(accessory), arms, {**ADULT_DEFAULTS, **dict(extra)}, night)
        return img
    base = _rgb(color)
    dark, light = _shade(base, 0.62), _shade(base, 1.55)
    belly = {"penguin": (248, 250, 252), "frog": (220, 252, 200), "rabbit": (255, 228, 236)}.get(kind, light)

    acc = _accs(accessory)

    # --- pelerin (her şeyin arkasında) ---
    if "cape" in acc:
        cc = acc["cape"]
        p.part(Poly([(_X(-95), _Y(335)), (_X(95), _Y(335)), (_X(185), _Y(560)), (_X(120), _Y(540)),
                     (_X(60), _Y(568)), (_X(0), _Y(545)), (_X(-60), _Y(568)), (_X(-120), _Y(540)),
                     (_X(-185), _Y(560))]), cc, ao=0)

    # --- kuyruk ---
    if kind == "fox":
        p.part(RE(_X(122), _Y(405), _R(44), _R(95), math.radians(-130)), base)
        p.part(RE(_X(122 + 0.766 * 72), _Y(405 - 0.643 * 72), _R(28), _R(34), math.radians(-130)), (255, 255, 255))
    elif kind == "cat":
        p.part(RE(_X(150), _Y(360), _R(20), _R(105), math.radians(-160)), dark)
    elif kind == "dog":
        p.part(RE(_X(130), _Y(405), _R(20), _R(55), math.radians(-125)), base)
    elif kind == "rabbit":
        p.part(E(_X(118), _Y(470), _R(40), _R(40)), (255, 255, 255))

    # --- ayaklar ---
    foot = (245, 158, 11) if kind in ("owl", "penguin") else dark
    for fx in (-60, 60):
        p.part(E(_X(fx), _Y(525), _R(52), _R(28)), foot, shade=0.3)

    # --- gövde ---
    if kind == "blob":
        p.part(E(_X(0), _Y(340), _R(170), _R(200)), base, shade=0.38)
    else:
        p.part(E(_X(0), _Y(400), _R(122), _R(138)), base)
        if kind == "penguin":
            p.part(E(_X(0), _Y(415), _R(92), _R(118)), belly, outline=None, shade=0.2)
        else:
            p.part(E(_X(0), _Y(425), _R(76), _R(96)), belly, outline=None, shade=0.2)

    # --- kulaklar (kafanın arkası) ---
    if kind in ("fox", "cat"):
        for fx in (-1, 1):
            p.part(Poly([(_X(fx * 55), _Y(120)), (_X(fx * 152), _Y(25)), (_X(fx * 150), _Y(165))]), base)
            inner = (255, 205, 215) if kind == "cat" else (60, 40, 40)
            p.part(Poly([(_X(fx * 88), _Y(122)), (_X(fx * 140), _Y(62)), (_X(fx * 140), _Y(145))]), inner,
                   outline=None, shade=0.2, rim=0)
    elif kind == "bear":
        for fx in (-1, 1):
            p.part(E(_X(fx * 115), _Y(105), _R(54), _R(54)), base)
            p.part(E(_X(fx * 115), _Y(105), _R(27), _R(27)), light, outline=None, shade=0.2)
    elif kind == "rabbit":
        for fx, tilt in ((-1, -10), (1, 14)):
            p.part(RE(_X(fx * 62 + tilt), _Y(30), _R(40), _R(120), math.radians(tilt * 0.6)), base)
            p.part(RE(_X(fx * 62 + tilt), _Y(38), _R(19), _R(88), math.radians(tilt * 0.6)), (255, 200, 212),
                   outline=None, shade=0.15)
    elif kind == "owl":
        for fx in (-1, 1):
            p.part(Poly([(_X(fx * 80), _Y(120)), (_X(fx * 152), _Y(50)), (_X(fx * 140), _Y(150))]), dark)
    elif kind == "frog":
        for fx in (-1, 1):
            p.part(E(_X(fx * 72), _Y(110), _R(62), _R(58)), base)

    # --- kafa ---
    if kind == "frog":
        p.part(E(_X(0), _Y(215), _R(178), _R(120)), base)
        for fx in (-1, 1):  # göz tümsekleri kafanın önünde
            p.part(E(_X(fx * 72), _Y(108), _R(58), _R(54)), base, outline=None, shade=0.15)
    elif kind != "blob":
        p.part(E(_X(0), _Y(215), _R(160), _R(142)), base)
        if kind == "fox":
            p.part(Poly([(_X(-152), _Y(235)), (_X(0), _Y(350)), (_X(152), _Y(235)), (_X(0), _Y(272))]),
                   (255, 255, 255), outline=None, shade=0.18)
        elif kind == "owl":
            for fx in (-1, 1):
                p.part(E(_X(fx * 64), _Y(205), _R(72), _R(72)), light, outline=None, shade=0.2)
        elif kind == "penguin":
            p.part(Multi(E(_X(-55), _Y(225), _R(78), _R(95)), E(_X(55), _Y(225), _R(78), _R(95))), belly,
                   outline=None, shade=0.15)
        elif kind in ("bear", "cat", "dog"):
            p.part(E(_X(0), _Y(275), _R(72), _R(52)), light, outline=None, shade=0.2)
        elif kind == "rabbit":
            p.part(E(_X(0), _Y(275), _R(62), _R(44)), (255, 255, 255), outline=None, shade=0.15)
    if kind == "dog":  # sarkık kulaklar kafanın önünde
        for fx in (-1, 1):
            p.part(RE(_X(fx * 148), _Y(215), _R(42), _R(92), math.radians(fx * 18)), dark)

    # --- aksesuarlar ---
    if "scarf" in acc:
        p.part(lambda d, f, o, w: d.rounded_rectangle([_X(-118), _Y(330), _X(118), _Y(374)], _R(20), fill=f,
                                                      outline=o, width=w), acc["scarf"])
        p.part(lambda d, f, o, w: d.rounded_rectangle([_X(40), _Y(352), _X(88), _Y(455)], _R(14), fill=f,
                                                      outline=o, width=w), acc["scarf"])
    if "bowtie" in acc:
        p.part(Poly([(_X(0), _Y(350)), (_X(-58), _Y(322)), (_X(-58), _Y(380))]), acc["bowtie"])
        p.part(Poly([(_X(0), _Y(350)), (_X(58), _Y(322)), (_X(58), _Y(380))]), acc["bowtie"])
        p.part(E(_X(0), _Y(350), _R(15), _R(15)), "#B91C1C")
    if "hat" in acc:
        p.part(lambda d, f, o, w: d.rounded_rectangle([_X(-125), _Y(72), _X(125), _Y(100)], _R(10), fill=f,
                                                      outline=o, width=w), acc["hat"])
        p.part(lambda d, f, o, w: d.rounded_rectangle([_X(-78), _Y(-25), _X(78), _Y(85)], _R(12), fill=f,
                                                      outline=o, width=w), acc["hat"])
        p.part(lambda d, f, o, w: d.rectangle([_X(-78), _Y(52), _X(78), _Y(74)], fill=f), "#EF4444",
               outline=None, shade=0)
    if "bow" in acc:
        p.part(Poly([(_X(62), _Y(95)), (_X(18), _Y(58)), (_X(18), _Y(132))]), acc["bow"])
        p.part(Poly([(_X(62), _Y(95)), (_X(106), _Y(58)), (_X(106), _Y(132))]), acc["bow"])
        p.part(E(_X(62), _Y(95), _R(14), _R(14)), "#BE185D")
    if "crown" in acc:
        pts = [(-80, 90), (-80, 20), (-45, 55), (0, 5), (45, 55), (80, 20), (80, 90)]
        p.part(Poly([(_X(x), _Y(y)) for x, y in pts]), acc["crown"], spec=0.9)

    if "mask" in acc:  # göz bandı (gözler yüz çiziminde üstüne gelir)
        p.part(Multi(RE(_X(-62), _Y(198), _R(66), _R(52), 0.12), RE(_X(62), _Y(198), _R(66), _R(52), -0.12),
                     lambda d, f, o, w: d.rectangle([_X(-70), _Y(180), _X(70), _Y(214)], fill=f, outline=o, width=w)),
               acc["mask"], ao=0.3)
        for side in (-1, 1):
            p.part(RE(_X(side * 172), _Y(215), _R(12), _R(40), side * 0.9), acc["mask"])
    if "headband" in acc:
        p.part(lambda d, f, o, w: d.rounded_rectangle([_X(-150), _Y(112), _X(150), _Y(146)], _R(12), fill=f,
                                                      outline=o, width=w), acc["headband"])
        p.part(RE(_X(-170), _Y(150), _R(14), _R(46), -0.6), acc["headband"])
        p.part(RE(_X(-185), _Y(165), _R(12), _R(40), -1.1), acc["headband"])
    if "backpack" in acc:
        for side in (-1, 1):
            p.part(lambda d, f, o, w, side=side: d.rounded_rectangle(
                [_X(side * 70 - 14), _Y(345), _X(side * 70 + 14), _Y(470)], _R(10), fill=f, outline=o, width=w),
                _shade(acc["backpack"], 0.8))
        p.part(lambda d, f, o, w: d.rounded_rectangle([_X(-150), _Y(330), _X(-108), _Y(430)], _R(14), fill=f,
                                                      outline=o, width=w), acc["backpack"])
    if "cape" in acc:  # pelerin bağı
        p.part(E(_X(-80), _Y(348), _R(22), _R(18)), _shade(acc["cape"], 0.8))
        p.part(E(_X(80), _Y(348), _R(22), _R(18)), _shade(acc["cape"], 0.8))
    if "badge" in acc:  # göğüste yıldız
        pts = []
        for k in range(10):
            r = 44 if k % 2 == 0 else 19
            ang = -math.pi / 2 + k * math.pi / 5
            pts.append((_X(r * math.cos(ang)), _Y(430 + r * math.sin(ang))))
        p.part(Poly(pts), acc["badge"], depth=0.6, spec=0.9)

    # --- kollar / kanatlar ---
    wing = kind in ("owl", "penguin")
    for side, ang in ((-1, arms[0]), (1, arms[1])):
        shape, hand = _arm_shape(side, ang, rx=34 if wing else 30, ry=78 if wing else 62,
                                 shoulder=(112, 385) if kind != "blob" else (165, 360))
        p.part(shape, dark if wing else base)
        if not wing:
            p.part(E(_X(hand[0]), _Y(hand[1]), _R(26), _R(26)), light if kind != "frog" else base)
    return img



def _hair_cap(style: str):
    """Saçın kafanın üstünü örten kısmı (alın perçemiyle)."""
    fringe = [(-175, 265), (-150, 200), (-118, 168), (-80, 140), (-40, 158), (0, 128), (40, 150), (82, 132),
              (120, 160), (152, 205), (175, 265), (200, 420), (-200, 420)]
    cut = [(_X(x), _Y(y)) for x, y in fringe]

    def f(d, fill, o, w):
        d.ellipse([_X(-166), _Y(42), _X(166), _Y(330)], fill=fill)
        if style == "curly":
            for k in range(11):
                a = math.radians(195 + k * 15)
                cx, cy = 150 * math.cos(a), 185 + 140 * math.sin(a)
                d.ellipse([_X(cx - 40), _Y(cy - 40), _X(cx + 40), _Y(cy + 40)], fill=fill)
        elif style == "spiky":
            for k in range(7):
                a = math.radians(205 + k * 22)
                bx, by = 150 * math.cos(a), 185 + 140 * math.sin(a)
                tx, ty = 205 * math.cos(a), 185 + 195 * math.sin(a)
                nx, ny = -math.sin(a) * 40, math.cos(a) * 40
                d.polygon([(_X(bx - nx), _Y(by - ny)), (_X(tx), _Y(ty)), (_X(bx + nx), _Y(by + ny))], fill=fill)
        if fill:
            d.polygon(cut, fill=0)
    f.union = True
    return f


def _child_body(p: Painter, skin, acc: dict, arms: tuple[int, int], o: dict) -> None:
    hair, shirt, pants, shoes = _rgb(o["hair"]), _rgb(o["shirt"]), _rgb(o["pants"]), _rgb(o["shoes"])
    style, outfit = o["hair_style"], o["outfit"]
    rr = lambda box, r: (lambda d, f, oo, w: d.rounded_rectangle([_X(box[0]), _Y(box[1]), _X(box[2]), _Y(box[3])],  # noqa: E731
                                                                   _R(r), fill=f, outline=oo, width=w))

    # --- arka saç ---
    if style == "bob":
        p.part(rr((-180, 120, 180, 330), 90), hair)
    elif style == "long":
        p.part(rr((-172, 130, 172, 450), 80), hair)
    elif style == "ponytail":
        p.part(RE(_X(175), _Y(210), _R(45), _R(110), math.radians(-20)), hair)
    elif style == "pigtails":
        for side in (-1, 1):
            p.part(RE(_X(side * 190), _Y(250), _R(48), _R(95), math.radians(side * 15)), hair)

    # --- bacaklar ve ayakkabılar ---
    if outfit == "dress":
        for x0 in (-50, 18):
            p.part(rr((x0, 470, x0 + 32, 528), 14), skin, spec=0.12, sss=1.0)
    else:
        p.part(rr((-64, 450, -10, 525), 18), pants)
        p.part(rr((10, 450, 64, 525), 18), pants)
    for fx in (-40, 40):
        p.part(E(_X(fx), _Y(530), _R(46), _R(24)), shoes)

    # --- gövde ---
    p.part(rr((-26, 315, 26, 360), 12), skin, spec=0.12, sss=1.0)  # boyun
    if outfit == "dress":
        p.part(Poly([(_X(-88), _Y(345)), (_X(88), _Y(345)), (_X(132), _Y(500)), (_X(-132), _Y(500))]), shirt)
        p.part(rr((-88, 338, 88, 405), 40), shirt)
    else:
        p.part(rr((-102, 338, 102, 482), 48), shirt)
        if outfit == "hoodie":
            p.part(rr((-62, 420, 62, 470), 18), _shade(shirt, 0.85), ao=0.2)  # cep
            for side in (-1, 1):
                p.part(rr((side * 22 - 5, 350, side * 22 + 5, 410), 5), (250, 250, 250))
        else:
            p.part(rr((-102, 455, 102, 482), 20), pants, ao=0.2)  # bel

    # --- kulaklar, kafa, saç ---
    for side in (-1, 1):
        p.part(E(_X(side * 148), _Y(232), _R(26), _R(34)), skin, spec=0.12, sss=1.0)
    if outfit == "hoodie":  # kapüşon kafanın arkasında
        pass
    p.part(E(_X(0), _Y(212), _R(150), _R(148)), skin, spec=0.12, sss=1.0)
    p.part(_hair_cap(style), hair, width=4 * SS)
    if style == "ponytail":
        p.part(E(_X(150), _Y(120), _R(20), _R(20)), (236, 72, 153))
    elif style == "pigtails":
        for side in (-1, 1):
            p.part(E(_X(side * 168), _Y(180), _R(18), _R(18)), (236, 72, 153))

    # --- aksesuarlar ---
    if "backpack" in acc:
        for side in (-1, 1):
            p.part(rr((side * 65 - 13, 345, side * 65 + 13, 470), 10), _shade(acc["backpack"], 0.8))
        p.part(rr((-150, 335, -108, 435), 14), acc["backpack"])
    if "scarf" in acc:
        p.part(rr((-95, 322, 95, 362), 20), acc["scarf"])
        p.part(rr((32, 345, 76, 440), 14), acc["scarf"])
    if "cape" in acc:
        p.part(E(_X(-70), _Y(345), _R(20), _R(16)), _shade(acc["cape"], 0.8))
        p.part(E(_X(70), _Y(345), _R(20), _R(16)), _shade(acc["cape"], 0.8))
    if "bow" in acc:
        p.part(Poly([(_X(70), _Y(80)), (_X(28), _Y(46)), (_X(28), _Y(114))]), acc["bow"])
        p.part(Poly([(_X(70), _Y(80)), (_X(112), _Y(46)), (_X(112), _Y(114))]), acc["bow"])
        p.part(E(_X(70), _Y(80), _R(13), _R(13)), _shade(acc["bow"], 0.75))
    if "hat" in acc:  # kasket
        p.part(Multi(E(_X(0), _Y(115), _R(158), _R(85))), acc["hat"])
        p.part(RE(_X(95), _Y(150), _R(95), _R(22), -0.12), _shade(acc["hat"], 0.85))
    if "headband" in acc:
        p.part(rr((-150, 112, 150, 140), 12), acc["headband"])
    if "crown" in acc:
        pts = [(-70, 75), (-70, 15), (-38, 45), (0, 0), (38, 45), (70, 15), (70, 75)]
        p.part(Poly([(_X(x), _Y(y)) for x, y in pts]), acc["crown"], spec=0.9)

    # --- kollar (kol = kıyafet, el = ten) ---
    sleeve = skin if outfit == "dress" else shirt
    for side, ang in ((-1, arms[0]), (1, arms[1])):
        shape, hand = _arm_shape(side, ang, rx=25, ry=58, shoulder=(96, 372))
        p.part(shape, sleeve)
        p.part(E(_X(hand[0]), _Y(hand[1]), _R(23), _R(23)), skin, spec=0.12, sss=1.0)


def _adult_body(img: Image.Image, p: Painter, skin, acc: dict, arms: tuple[int, int], o: dict, night: bool) -> None:
    hair, shirt, pants, shoes = _rgb(o["hair"]), _rgb(o["shirt"]), _rgb(o["pants"]), _rgb(o["shoes"])
    style, outfit = o["hair_style"], o["outfit"]
    rr = lambda box, r: (lambda d, f, oo, w: d.rounded_rectangle([_X(box[0]), _Y(box[1]), _X(box[2]), _Y(box[3])],  # noqa: E731
                                                                   _R(r), fill=f, outline=oo, width=w))
    rim = (130, 160, 255) if night else (255, 236, 200)

    def head_painter(layer):
        return Painter(layer, depth=1.0, ao=0.38, rim_color=rim, auto_outline=True)

    # --- arka saç (gövdenin arkasında) ---
    if style in ("long", "bob", "ponytail"):
        def back(layer):
            hp = head_painter(layer)
            if style == "long":
                hp.part(rr((-168, 130, 168, 470), 80), hair)
            elif style == "bob":
                hp.part(rr((-176, 120, 176, 335), 90), hair)
            else:
                hp.part(RE(_X(172), _Y(225), _R(42), _R(120), math.radians(-18)), hair)
        _scaled_layer(img, back)

    # --- bacaklar, ayakkabılar ---
    if outfit == "dress":
        for x0 in (-48, 16):
            p.part(rr((x0, 470, x0 + 32, 528), 14), skin, spec=0.12, sss=1.0)
    else:
        p.part(rr((-64, 408, -8, 528), 20), pants)
        p.part(rr((8, 408, 64, 528), 20), pants)
    for fx in (-38, 38):
        p.part(E(_X(fx + (-6 if fx < 0 else 6)), _Y(532), _R(46), _R(22)), shoes)

    # --- gövde ---
    p.part(rr((-24, 222, 24, 262), 10), skin, spec=0.12, sss=1.0)  # boyun
    belly = bool(o.get("belly"))
    if outfit == "dress":
        p.part(Poly([(_X(-80), _Y(250)), (_X(80), _Y(250)), (_X(140), _Y(495)), (_X(-140), _Y(495))]), shirt)
        p.part(rr((-86, 246, 86, 340), 38), shirt)
    else:
        jacket = _shade(shirt, 1.0)
        p.part(rr((-98, 246, 98, 420), 46), jacket)
        if belly:
            p.part(E(_X(0), _Y(372), _R(116), _R(72)), jacket)
        if outfit == "suit":  # ceket: içte beyaz gömlek + kravat
            p.part(Poly([(_X(-40), _Y(250)), (_X(40), _Y(250)), (_X(0), _Y(345))]), (248, 250, 252), ao=0.1)
            tie = _rgb(o.get("tie", "#DC2626"))
            p.part(Poly([(_X(-11), _Y(258)), (_X(11), _Y(258)), (_X(16), _Y(325)), (_X(0), _Y(348)),
                         (_X(-16), _Y(325))]), tie, ao=0.1)
            for by in (370, 400):
                p.part(E(_X(0), _Y(by), _R(7), _R(7)), _shade(shirt, 0.6), outline=None)
        elif outfit == "shirt":  # yakalı gömlek
            for side in (-1, 1):
                p.part(Poly([(_X(0), _Y(262)), (_X(side * 40), _Y(246)), (_X(side * 30), _Y(292))]),
                       _shade(shirt, 1.25), ao=0.1)
            for by in (300, 335, 370):
                p.part(E(_X(0), _Y(by), _R(6), _R(6)), _shade(shirt, 1.5), outline=None)
        elif outfit == "hoodie":
            p.part(rr((-60, 345, 60, 395), 18), _shade(shirt, 0.85), ao=0.2)
            for side in (-1, 1):
                p.part(rr((side * 20 - 5, 255, side * 20 + 5, 320), 5), (250, 250, 250))
        elif outfit == "chef":  # beyaz şef ceketi + önlük
            for side in (-1, 1):
                for by in (285, 320, 355):
                    p.part(E(_X(side * 32), _Y(by), _R(7), _R(7)), (148, 163, 184), outline=None)
            apron = _rgb(o.get("tie", "#DC2626"))
            p.part(rr((-74, 370, 74, 500), 16), apron, ao=0.15)
        if outfit != "dress" and not belly:
            p.part(rr((-98, 402, 98, 424), 14), _shade(pants, 0.7), ao=0.2)  # kemer
        if outfit == "dress" or belly:
            pass

    # --- kafa (çocuk kafa koordinatlarında, sonra küçültülür) ---
    def head(layer):
        hp = head_painter(layer)
        for side in (-1, 1):
            hp.part(E(_X(side * 140), _Y(228), _R(26), _R(36)), skin, spec=0.12, sss=1.0)
        hp.part(E(_X(0), _Y(208), _R(142), _R(158)), skin, spec=0.12, sss=1.0)
        if o.get("beard"):
            hp.part(Multi(E(_X(0), _Y(325), _R(112), _R(58)), RE(_X(-112), _Y(282), _R(30), _R(48), 0.25),
                          RE(_X(112), _Y(282), _R(30), _R(48), -0.25)), hair, ao=0.1)
            hp.part(E(_X(0), _Y(304), _R(52), _R(24)), skin, outline=None, spec=0.12, sss=1.0)
        if style == "bald":
            for side in (-1, 1):
                hp.part(RE(_X(side * 126), _Y(168), _R(20), _R(44), side * 0.35), hair)
        else:
            cap = "short" if style in ("bun", "long", "bob", "ponytail") else style
            hp.part(_hair_cap(cap), hair, width=4 * SS)
            if style == "bun":
                hp.part(E(_X(0), _Y(40), _R(62), _R(55)), hair)
    _scaled_layer(img, head)

    # --- aksesuarlar ---
    if "scarf" in acc:
        p.part(rr((-90, 236, 90, 270), 18), acc["scarf"])
        p.part(rr((28, 252, 70, 340), 14), acc["scarf"])
    if "backpack" in acc:
        for side in (-1, 1):
            p.part(rr((side * 62 - 12, 252, side * 62 + 12, 400), 10), _shade(acc["backpack"], 0.8))
    if "chef_hat" in acc:
        def chef(layer):
            hp = head_painter(layer)
            hp.part(Multi(E(_X(-80), _Y(-20), _R(85), _R(80)), E(_X(80), _Y(-20), _R(85), _R(80)),
                          E(_X(0), _Y(-55), _R(100), _R(90)),
                          lambda d, f, o, w: d.rounded_rectangle([_X(-130), _Y(0), _X(130), _Y(95)], _R(20), fill=f,
                                                                 outline=o, width=w)), acc["chef_hat"])
        _scaled_layer(img, chef)
    if "hat" in acc:
        def hat(layer):
            hp = head_painter(layer)
            hp.part(Multi(E(_X(0), _Y(110), _R(152), _R(80))), acc["hat"])
            hp.part(RE(_X(92), _Y(142), _R(92), _R(20), -0.12), _shade(acc["hat"], 0.85))
        _scaled_layer(img, hat)

    # --- kollar ---
    sleeve = skin if outfit == "dress" else shirt
    bw = 112 if belly else 96
    for side, ang in ((-1, arms[0]), (1, arms[1])):
        shape, hand = _arm_shape(side, ang, rx=24, ry=72, shoulder=(bw - 8, 272), length=128)
        p.part(shape, sleeve)
        p.part(E(_X(hand[0]), _Y(hand[1]), _R(22), _R(22)), skin, spec=0.12, sss=1.0)


def _face(img: Image.Image, kind: str, color: str, accessory: str, mood: str, mouth: int, blink: bool,
          look: int, extra: tuple = ()) -> None:
    d = ImageDraw.Draw(img)
    f = FACE.get(kind, FACE["default"])
    base = _rgb(color)
    ey, exd, (erx, ery) = f["ey"], f["ex"], f["eye"]
    lid = (248, 250, 252) if kind == "penguin" else base
    brow = _shade(base, 0.4) if _lum(base) > 45 else (235, 235, 240)
    if kind in ("penguin",):
        brow = OL
    if kind == "child":
        brow = _shade({**CHILD_DEFAULTS, **dict(extra)}["hair"], 0.8)
    if kind == "adult":
        hcol = {**ADULT_DEFAULTS, **dict(extra)}["hair"]
        brow = _shade(hcol, 0.75) if _lum(_rgb(hcol)) > 60 else _rgb(hcol)
    lw = 5 * SS

    for side in (-1, 1):
        ex = _X(side * exd)
        cy = _Y(ey)
        box = [ex - _R(erx), cy - _R(ery), ex + _R(erx), cy + _R(ery)]
        if blink:
            d.arc([ex - _R(erx * 0.9), cy - _R(10), ex + _R(erx * 0.9), cy + _R(28)], 200, 340, fill=OL,
                  width=8 * SS)
        else:
            ep = Painter(img, depth=0.8, rim_color=(255, 255, 255))
            ep.part(E(ex, cy, _R(erx), _R(ery)), (250, 250, 252), outline=_shade(base, 0.35), width=4 * SS,
                    ao=0.3, spec=0.3)
            pr = 0.62 if mood == "surprised" else 1.0
            px = ex + _R(look * 11)
            py = cy + _R(14 if mood == "sad" else 6)
            ep.part(E(px, py, _R(22 * pr), _R(26 * pr)), (52, 36, 30), outline=None, depth=0.9, spec=0.0)
            d.ellipse([px - _R(11 * pr), py - _R(13 * pr), px + _R(11 * pr), py + _R(13 * pr)], fill=(18, 12, 20))
            d.ellipse([px + _R(3), py - _R(16), px + _R(15), py - _R(4)], fill=(255, 255, 255))
            d.ellipse([px - _R(12), py + _R(8), px - _R(6), py + _R(14)], fill=(255, 255, 255))
            if mood == "sleepy":
                d.chord(box, 180, 360, fill=_shade(lid, 0.85), outline=_shade(base, 0.35), width=4 * SS)
            elif mood in ("angry", "sad"):
                inner = ex - side * _R(erx)
                outer = ex + side * _R(erx)
                if mood == "angry":
                    low, high = inner, outer
                else:
                    low, high = outer, inner
                tri = [(low, cy - _R(ery) - 8), (low, cy - _R(4)), (high, cy - _R(ery) + _R(6)),
                       (high, cy - _R(ery) - 8)]
                em = Image.new("L", img.size, 0)
                ImageDraw.Draw(em).ellipse(box, fill=255)
                tm = Image.new("L", img.size, 0)
                ImageDraw.Draw(tm).polygon(tri, fill=255)
                img.paste(_shade(lid, 0.85) + (255,), (0, 0) + img.size, ImageChops.multiply(em, tm))
                d.line([(low, cy - _R(4)), (high, cy - _R(ery) + _R(6))], fill=OL, width=lw)
                d.ellipse(box, outline=_shade(base, 0.35), width=4 * SS)
        # kaşlar
        di, do = {"neutral": (0, 0), "happy": (-4, 2), "excited": (-16, -8), "surprised": (-28, -26),
                  "sad": (-16, 8), "angry": (14, -10), "sleepy": (6, 6)}.get(mood, (0, 0))
        by = cy - _R(ery + 22)
        if kind == "frog":
            by = cy - _R(ery + 30)
        xi, xo = ex - side * _R(erx * 0.75), ex + side * _R(erx * 0.85)
        if kind == "frog":
            continue
        bw = 14 if kind == "adult" else 9
        d.line([(xi, by + _R(di)), ((xi + xo) / 2, by + _R(min(di, do) - 5)), (xo, by + _R(do))],
               fill=brow, width=bw * SS, joint="curve")
        d.ellipse([xi - 4 * SS, by + _R(di) - 4 * SS, xi + 4 * SS, by + _R(di) + 4 * SS], fill=brow)
        d.ellipse([xo - 4 * SS, by + _R(do) - 4 * SS, xo + 4 * SS, by + _R(do) + 4 * SS], fill=brow)

    if "glasses" in _accs(accessory):
        for side in (-1, 1):
            ex = _X(side * exd)
            d.ellipse([ex - _R(54), _Y(ey) - _R(54), ex + _R(54), _Y(ey) + _R(54)], outline=OL, width=8 * SS)
        d.line([(_X(-12), _Y(ey)), (_X(12), _Y(ey))], fill=OL, width=8 * SS)

    # yanaklar
    if mood in ("happy", "excited", "neutral", "surprised") and kind not in ("penguin", "adult"):
        cy = _Y(ey + {"frog": 120, "child": 62}.get(kind, 70))
        for side in (-1, 1):
            cx = _X(side * {"frog": 130, "child": 98}.get(kind, 112))
            d.ellipse([cx - _R(26), cy - _R(15), cx + _R(26), cy + _R(15)], fill=(251, 146, 160))

    # burun / gaga ve ağız
    mx, my = _X(0), _Y(ey + f["my"])
    beak = kind in ("owl", "penguin")
    if beak:
        by = _Y(ey + 55)
        op = mouth * 9
        d.polygon([(_X(-26), by - _R(12)), (_X(26), by - _R(12)), (_X(0), by + _R(18))], fill="#F59E0B",
                  outline=OL, width=4 * SS)
        if mouth or mood in ("excited", "surprised"):
            o = op or 10
            d.polygon([(_X(-20), by + _R(6)), (_X(20), by + _R(6)), (_X(0), by + _R(24 + o))], fill="#D97706",
                      outline=OL, width=4 * SS)
        return
    if kind == "adult":
        ny = _Y(ey + 42)
        d.ellipse([_X(-26), ny - _R(16), _X(26), ny + _R(16)], fill=_shade(base, 0.9))
        d.arc([_X(-26), ny - _R(16), _X(26), ny + _R(16)], 10, 170, fill=_shade(base, 0.55), width=5 * SS)
        if mood == "angry":  # kızgın yetişkin: alında damar
            vx, vy = _X(95), _Y(ey - 95)
            for a in (0, 90, 180, 270):
                r = math.radians(a + 45)
                d.arc([vx - _R(22) + _R(14) * math.cos(r), vy - _R(22) + _R(14) * math.sin(r),
                       vx + _R(22) + _R(14) * math.cos(r), vy + _R(22) + _R(14) * math.sin(r)],
                      a + 180, a + 270, fill=(220, 38, 38), width=6 * SS)
    elif kind == "child":
        ny = _Y(ey + 45)
        d.arc([_X(-16), ny - _R(14), _X(16), ny + _R(10)], 20, 160, fill=_shade(base, 0.6), width=5 * SS)
        if dict(extra).get("freckles"):
            for side in (-1, 1):
                for fx, fy in ((70, 52), (88, 62), (60, 66), (80, 76)):
                    x, y = _X(side * fx), _Y(ey + fy)
                    d.ellipse([x - 5, y - 5, x + 5, y + 5], fill=_shade(base, 0.7))
    elif kind not in ("frog", "blob"):
        ny = _Y(ey + 55)
        d.ellipse([_X(-21), ny - _R(15), _X(21), ny + _R(13)], fill=OL)
        d.ellipse([_X(-9), ny - _R(10), _X(1), ny - _R(4)], fill=(120, 110, 140))
    wide = 1.6 if kind == "frog" else 1.0
    if mouth > 0:
        mh, mw = _R(10 + mouth * 13), _R((30 + mouth * 5) * wide)
        d.ellipse([mx - mw, my - mh, mx + mw, my + mh], fill=(120, 20, 40), outline=OL, width=lw)
        d.chord([mx - mw * 0.6, my, mx + mw * 0.6, my + mh * 0.95], 0, 180, fill=(244, 114, 130))
        if mouth >= 2:
            d.rectangle([mx - _R(14), my - mh + 3 * SS, mx + _R(14), my - mh + _R(12)], fill="white")
    elif mood == "excited":
        mw, mh = _R(44 * wide), _R(40)
        d.chord([mx - mw, my - mh, mx + mw, my + mh], 0, 180, fill=(120, 20, 40), outline=OL, width=lw)
        d.chord([mx - mw * 0.55, my + mh * 0.2, mx + mw * 0.55, my + mh * 0.95], 0, 180, fill=(244, 114, 130))
    elif mood == "surprised":
        d.ellipse([mx - _R(16), my - _R(8), mx + _R(16), my + _R(26)], fill=(120, 20, 40), outline=OL, width=lw)
    elif mood == "sad":
        d.arc([mx - _R(36 * wide), my + _R(5), mx + _R(36 * wide), my + _R(50)], 200, 340, fill=OL, width=7 * SS)
    elif mood == "angry":
        d.arc([mx - _R(32 * wide), my + _R(8), mx + _R(32 * wide), my + _R(40)], 210, 330, fill=OL, width=7 * SS)
    elif mood == "sleepy":
        d.ellipse([mx - _R(10), my, mx + _R(10), my + _R(16)], fill=(120, 20, 40), outline=OL, width=4 * SS)
    else:
        d.arc([mx - _R(42 * wide), my - _R(30), mx + _R(42 * wide), my + _R(16)], 20, 160, fill=OL, width=7 * SS)


@lru_cache(maxsize=2048)
def character(kind: str, color: str, accessory: str, arms: tuple[int, int], mouth: int, blink: bool,
              look: int, mood: str, flip: bool, night: bool = False, extra: tuple = ()) -> Image.Image:
    """`extra`: insan çocuk için (("hair", "#..."), ("hair_style", "curly"), ("shirt", ...), ...)."""
    img = _body(kind, color, accessory, arms, night, extra).copy()
    if kind == "adult":
        o = {**ADULT_DEFAULTS, **dict(extra)}

        def face(layer):
            _face(layer, kind, color, accessory, mood, mouth, blink, -look if flip else look, extra)
            if o.get("mustache"):
                hp = Painter(layer, depth=1.0, ao=0.2, rim_color=(255, 236, 200), auto_outline=True)
                hp.part(Multi(RE(_X(-34), _Y(282), _R(42), _R(17), 0.18), RE(_X(34), _Y(282), _R(42), _R(17), -0.18)),
                        _rgb(o["hair"]))
        _scaled_layer(img, face)
    else:
        _face(img, kind, color, accessory, mood, mouth, blink, -look if flip else look, extra)
    img = img.resize((CW, CH), Image.LANCZOS)
    return img.transpose(Image.FLIP_LEFT_RIGHT) if flip else img


@lru_cache(maxsize=256)
def _shadow(width: int) -> Image.Image:
    w, h = width + 40, 70
    m = Image.new("L", (w, h), 0)
    ImageDraw.Draw(m).ellipse([20, 18, w - 20, h - 18], fill=110)
    m = m.filter(ImageFilter.GaussianBlur(8))
    img = Image.new("RGBA", (w, h), (20, 20, 40, 0))
    img.putalpha(m)
    return img


# =============== efektler ===============

def _star(d, x, y, r, col="#FDE047", outline="#F59E0B"):
    pts = []
    for i in range(10):
        rr = r if i % 2 == 0 else r * 0.45
        a = -math.pi / 2 + i * math.pi / 5
        pts.append((x + rr * math.cos(a), y + rr * math.sin(a)))
    d.polygon(pts, fill=col, outline=outline, width=3)


def _heart(d, x, y, r, col="#F43F5E"):
    d.ellipse([x - r * 1.05, y - r * 0.55, x + r * 0.05, y + r * 0.55], fill=col)
    d.ellipse([x - r * 0.05, y - r * 0.55, x + r * 1.05, y + r * 0.55], fill=col)
    d.polygon([(x - r * 1.02, y + r * 0.15), (x + r * 1.02, y + r * 0.15), (x, y + r * 1.25)], fill=col)


def draw_props(frame: Image.Image, props: list[str], t: float, dur: float, seed: int) -> None:
    d = ImageDraw.Draw(frame)
    rnd = random.Random(seed)
    for prop in props:
        if prop == "star":
            y = 560 + 25 * math.sin(t * 2.5)
            gl = _glow(90, "#FDE68A", 0.9)
            frame.paste(gl, (int(W / 2 - gl.width / 2), int(y - gl.height / 2)), gl)
            d = ImageDraw.Draw(frame)
            _star(d, W / 2, y, 90 + 10 * math.sin(t * 6))
            d.ellipse([W / 2 - 30, y - 10, W / 2 - 18, y + 6], fill=OL)
            d.ellipse([W / 2 + 18, y - 10, W / 2 + 30, y + 6], fill=OL)
            d.arc([W / 2 - 20, y, W / 2 + 20, y + 28], 20, 160, fill=OL, width=5)
        elif prop == "shooting_star":
            pr = min(1.0, t / max(0.5, dur * 0.6))
            x, y = W * (0.95 - 0.8 * pr), 220 + 650 * pr
            for k in range(16):
                r = 16 - k
                d.ellipse([x + k * 22 - r, y - k * 18 - r, x + k * 22 + r, y - k * 18 + r], fill=(255, 250, 200))
            gl = _glow(40, "#FEF08A", 0.9)
            frame.paste(gl, (int(x - gl.width / 2), int(y - gl.height / 2)), gl)
            d = ImageDraw.Draw(frame)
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
                xx = x + 20 * math.sin(t + ph * 9)
                d.ellipse([xx - 8, y - 8, xx + 8, y + 8], fill="white")
        elif prop == "confetti":
            cols = ["#F43F5E", "#FDE047", "#22C55E", "#3B82F6", "#A855F7"]
            for i in range(80):
                x, ph = rnd.uniform(0, W), rnd.uniform(0, 1)
                y = ((t * 0.5 + ph) % 1.0) * H
                a = t * 5 + i
                dx, dy = 14 * math.cos(a), 8
                d.polygon([(x - dx, y - dy), (x + dx, y - dy), (x + dx, y + dy), (x - dx, y + dy)],
                          fill=cols[i % len(cols)])
        elif prop == "zzz":
            for i in range(3):
                ph = (t * 0.5 + i / 3) % 1.0
                font = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", int(50 + 40 * ph))
                d.text((W * 0.62 + ph * 120, 700 - ph * 300), "Z", fill=(255, 255, 255), font=font,
                       stroke_width=4, stroke_fill=OL)
        elif prop == "music_notes":
            for i in range(5):
                ph = (t * 0.4 + i / 5) % 1.0
                x = W * (0.2 + 0.15 * i) + 25 * math.sin(t * 3 + i)
                y = 1150 - ph * 700
                d.ellipse([x - 18, y - 13, x + 18, y + 13], fill=OL)
                d.line([(x + 15, y), (x + 15, y - 75)], fill=OL, width=6)
                d.line([(x + 15, y - 75), (x + 40, y - 55)], fill=OL, width=6)


# =============== ses -> ağız ===============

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


# =============== sahne çizimi ===============

def _ease(x: float) -> float:
    x = min(1.0, max(0.0, x))
    return x * x * (3 - 2 * x)


def _arms_for(pose: str, f: int, talking: bool, t: float, i: int) -> tuple[int, int]:
    q = lambda a: int(round(a / 5.0) * 5)  # noqa: E731  (önbellek için 5°'lik adımlar)
    if pose == "wave":
        return (20, 150 if (f // 6) % 2 else 120)
    if pose == "cheer":
        up = 160 if (f // 8) % 2 else 140
        return (up, up)
    if pose == "point":
        return (20, 100)
    if talking:  # konuşurken el jestleri
        return (q(22 + 14 * math.sin(t * 3.1 + i)), q(30 + 26 * max(0.0, math.sin(t * 2.3 + i))))
    return (q(20 + 4 * math.sin(t * 1.5 + i)), q(20 + 4 * math.sin(t * 1.5 + i + 1)))


def render_scene(out: str, *, duration: float, audio: str, setting: str, cast: list[dict],
                 speaker: str | None, props: list[str], seed: int, fake_audio: bool = False,
                 extra: float = 0.0, objects: list | None = None, card: dict | None = None) -> str:
    """`cast` öğeleri: {name, kind, color, accessory, mood, action, pose}.

    `extra`: sahne geçişi için sona eklenecek ek süre (karakterler hareket etmeye devam eder).
    """
    frames = max(1, round((duration + extra) * FPS))
    setting = setting if setting in SETTINGS else "meadow"
    bg = background(setting, seed % 3)
    mouths = mouth_levels(audio, frames, fake=fake_audio)
    vig = _vignette()

    n = max(1, len(cast))
    xs = {1: [0.5], 2: [0.29, 0.71], 3: [0.18, 0.5, 0.82]}.get(n, [(i + 0.5) / n for i in range(n)])
    rnd = random.Random(seed)
    blink_at = [[rnd.uniform(0.3, 2.5) + k * rnd.uniform(2.5, 4.0) for k in range(int(duration / 2) + 4)]
                for _ in cast]
    names = [c["name"] for c in cast]
    spk_idx = names.index(speaker) if speaker in names else None
    scale = 1.0 if n <= 2 else 0.82

    proc = subprocess.Popen(
        ["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24",
         "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-", "-c:v", "libx264", "-preset", "medium",
         "-crf", "19", "-pix_fmt", "yuv420p", out],
        stdin=subprocess.PIPE)
    assert proc.stdin
    night = setting in ("night", "space", "underwater")
    zoom_amt = 0.09
    for f in range(frames):
        t = f / FPS
        states = []
        for i, c in enumerate(cast):
            talking = spk_idx == i
            mouth = mouths[f] if talking else 0
            blink = any(0 <= t - b < 0.12 for b in blink_at[i])
            mood = c.get("mood") or ("happy" if talking else "neutral")
            action = c.get("action") or "idle"
            pose = c.get("pose") or "idle"

            # kime bakıyor?
            if talking:
                others = [xs[j] for j in range(n) if j != i]
                target = others[0] if others else 0.5
            elif spk_idx is not None:
                target = xs[spk_idx]
            else:
                target = 0.5 if n > 1 else xs[i]
            look = 0 if abs(target - xs[i]) < 0.05 else (1 if target > xs[i] else -1)
            flip = xs[i] < 0.45
            sprite = character(c["kind"], c["color"], c.get("accessory", ""), _arms_for(pose, f, talking, t, i),
                               mouth, blink, look, mood, flip, night, c.get("extra", ()))

            # hareket
            x = W * xs[i]
            lift, rot, sq = 0.0, 0.0, 1.0
            if talking and mouth:
                lift += abs(math.sin(t * 7 + i)) * 16
                sq = 1 + 0.03 * math.sin(t * 14)
            else:
                lift += abs(math.sin(t * 2 + i)) * 6
            if action == "jump":
                ph = (t * 1.4 + i * 0.3) % 1.0
                lift += math.sin(ph * math.pi) * 170 if ph < 0.75 else 0
                sq = 1.1 if 0.75 <= ph < 0.85 else sq
            elif action in ("walk_in", "walk_out"):
                side = -1 if xs[i] < 0.5 else 1
                k = 1 - _ease(t / 1.3) if action == "walk_in" else _ease((t - (duration - 1.3)) / 1.3)
                x += side * k * (W * 0.75)
                if 0 < k < 1:
                    rot = 7 * math.sin(t * 14)
                    lift += abs(math.sin(t * 14)) * 18
            elif action == "dance":
                rot = 9 * math.sin(t * 6 + i)
                x += 25 * math.sin(t * 3 + i)
                lift += abs(math.sin(t * 6 + i)) * 30
            elif action == "shiver":
                x += 6 * math.sin(t * 70)
            states.append((sprite, x, lift, rot, sq))

        # kamera: yavaş yakınlaşma, konuşana doğru kayma
        z = 1.0 + zoom_amt * _ease(t / max(0.1, duration))
        fx = W / 2 + ((states[spk_idx][1] - W / 2) * 0.35 if spk_idx is not None else 0)
        fy = H * 0.58

        def cam(zz: float, par: float):
            cw_, ch_ = W / zz, H / zz
            cx = W / 2 + (fx - W / 2) * par
            x0 = min(max(0.0, cx - cw_ / 2), W - cw_)
            y0 = min(max(0.0, fy - ch_ / 2), H - ch_)
            return x0, y0, cw_, ch_

        # arka plan: daha az yakınlaşır ve kayar (parallax)
        frame = bg.copy()
        _ambient(frame, setting, t, seed)
        zb = 1.0 + (z - 1.0) * 0.35
        bx0, by0, bcw, bch = cam(zb, 0.35)
        if zb > 1.0005:
            frame = frame.resize((W, H), Image.BILINEAR, box=(bx0, by0, bx0 + bcw, by0 + bch))

        # ön plan: tam yakınlaşma; karakter konumları kameraya göre dönüştürülür
        x0, y0, _, _ = cam(z, 1.0)
        gy = (GROUND_Y - y0) * z
        for sprite, x, lift, rot, sq in states:
            sx = (x - x0) * z
            sw, sh = int(CW * scale * sq * z), int(CH * scale / sq * z)
            spr = sprite.resize((sw, sh), Image.BILINEAR) if (sw, sh) != sprite.size else sprite
            if rot:
                spr = spr.rotate(rot, resample=Image.BICUBIC, expand=True)
            shadow = _shadow(int(CW * scale * 0.55 * z))
            sk = max(0.5, 1 - lift / 400)
            shd = shadow.resize((max(1, int(shadow.width * sk)), shadow.height)) if sk != 1 else shadow
            frame.paste(shd, (int(sx - shd.width / 2), int(gy - shd.height / 2 - 4)), shd)
            frame.paste(spr, (int(sx - spr.width / 2),
                              int(gy + 6 * z - spr.height - lift * z - (spr.height - sh) / 2)), spr)
        draw_props(frame, props, t, duration, seed)
        if objects or card:
            from .objects import draw_objects
            draw_objects(frame, objects or [], card, t, duration)
        frame.paste((10, 8, 30), (0, 0, W, H), vig)
        proc.stdin.write(frame.tobytes())
    proc.stdin.close()
    if proc.wait() != 0:
        raise RuntimeError("Çizgi film sahnesi kodlanamadı.")
    return out
