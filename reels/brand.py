"""Seri kimliği: köşe logosu, kullanıcı adı, sondaki "Takip et" kartı ve kapak görseli.

Ayarlar depo kökündeki `kanal.json` dosyasından okunur:
    {"series": "Can Merak Ediyor", "username": "kullaniciadi"}
"""
from __future__ import annotations

import json
import textwrap
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

from . import cartoon
from .cartoon import OL, SS, H, Painter, W

FONT_BOLD = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"


def load_channel(start: Path) -> dict:
    for folder in [start.resolve(), *start.resolve().parents]:
        f = folder / "kanal.json"
        if f.exists():
            return json.loads(f.read_text(encoding="utf-8"))
    return {}


def _pill(text: str, size: int, fill, fg="white", pad=(34, 16), icon: str | None = "?") -> Image.Image:
    font = ImageFont.truetype(FONT_BOLD, size * SS)
    tw = ImageDraw.Draw(Image.new("L", (1, 1))).textlength(text, font=font)
    ih = int(size * 1.35) * SS
    iw = ih if icon else 0
    w = int(tw + iw + pad[0] * 2 * SS + (12 * SS if icon else 0))
    h = int(size * SS + pad[1] * 2 * SS + 8 * SS)
    img = Image.new("RGBA", (w + 16 * SS, h + 16 * SS), (0, 0, 0, 0))
    Painter(img, depth=0.3).part(lambda d, f, o, ww: d.rounded_rectangle([8 * SS, 8 * SS, 8 * SS + w, 8 * SS + h],
                                                                         h // 2, fill=f, outline=o, width=ww),
                                 fill, outline=OL, width=5 * SS, spec=0.3)
    d = ImageDraw.Draw(img)
    x = 8 * SS + pad[0] * SS
    if icon:
        cy = 8 * SS + h / 2
        d.ellipse([x, cy - ih / 2, x + ih, cy + ih / 2], fill=(250, 204, 21), outline=OL, width=4 * SS)
        d.text((x + ih / 2, cy + SS), icon, font=ImageFont.truetype(FONT_BOLD, int(size * 1.0) * SS), anchor="mm",
               fill=OL)
        x += ih + 12 * SS
    d.text((x, 8 * SS + h / 2), text, font=font, anchor="lm", fill=fg, stroke_width=4 * SS, stroke_fill=OL)
    return img.resize((img.width // SS, img.height // SS), Image.LANCZOS)


ASSETS = Path(__file__).resolve().parent.parent / "assets" / "fonts"
PAPER, INK, MUTED = (244, 236, 220), (31, 42, 55), (107, 98, 86)


def _hex(c: str, default=(200, 16, 46)):
    try:
        c = c.lstrip("#")
        return tuple(int(c[i:i + 2], 16) for i in (0, 2, 4))
    except Exception:  # noqa: BLE001
        return default


def _luggage_tag(text: str, accent, sub: str = "IST ✈ DÜNYA") -> Image.Image:
    """Valiz etiketi biçiminde kanal rozeti: kâğıt etiket, metal halka, burgulu ip, serif yazı, hafif eğim."""
    from PIL import ImageFilter
    import math, random
    k = 3
    font = ImageFont.truetype(str(ASSETS / "DMSerifDisplay-Regular.ttf"), 46 * k)
    fsub = ImageFont.truetype(str(ASSETS / "SpaceMono-Bold.ttf"), 15 * k)
    fpl = ImageFont.truetype(FONT_BOLD, 15 * k)
    meas = ImageDraw.Draw(Image.new("L", (1, 1)))
    tw = meas.textlength(text, font=font)
    h, cut, hole = 96 * k, 30 * k, 12 * k
    w = int(tw + 160 * k)
    img = Image.new("RGBA", (w + 90 * k, h + 60 * k), (0, 0, 0, 0))
    ox, oy = 70 * k, 18 * k
    poly = [(ox + cut, oy), (ox + w, oy), (ox + w, oy + h), (ox + cut, oy + h), (ox, oy + h - cut), (ox, oy + cut)]
    # gölge (temas + ortam)
    sh = Image.new("RGBA", img.size, (0, 0, 0, 0))
    sd = ImageDraw.Draw(sh)
    sd.polygon([(x + 5 * k, y + 12 * k) for x, y in poly], fill=(0, 0, 0, 120))
    img = Image.alpha_composite(img, sh.filter(ImageFilter.GaussianBlur(10 * k)))
    sh2 = Image.new("RGBA", img.size, (0, 0, 0, 0))
    ImageDraw.Draw(sh2).polygon([(x + 1 * k, y + 2 * k) for x, y in poly], fill=(0, 0, 0, 90))
    img = Image.alpha_composite(img, sh2.filter(ImageFilter.GaussianBlur(2 * k)))
    # kâğıt: dikey ışık geçişi + gren
    paper = Image.new("RGBA", img.size, (0, 0, 0, 0))
    pd = ImageDraw.Draw(paper)
    for y in range(oy, oy + h):
        f = (y - oy) / h
        c = tuple(int(a - 18 * f) for a in (250, 244, 230))
        pd.line([(ox, y), (ox + w, y)], fill=c + (255,))
    rnd = random.Random(7)
    for _ in range(int(w * h / (60 * k))):
        x, y = rnd.randrange(ox, ox + w), rnd.randrange(oy, oy + h)
        v = rnd.randint(-14, 10)
        pd.point((x, y), fill=(max(0, 236 + v), max(0, 226 + v), max(0, 204 + v), 255))
    m = Image.new("L", img.size, 0)
    ImageDraw.Draw(m).polygon(poly, fill=255)
    img.paste(paper, (0, 0), m)
    d = ImageDraw.Draw(img)
    d.line(poly + [poly[0]], fill=(210, 196, 168, 255), width=2 * k)
    # renkli şerit ve üzerinde küçük uçak
    d.rectangle([ox + w - 34 * k, oy, ox + w, oy + h], fill=accent + (255,))
    d.text((ox + w - 17 * k, oy + h // 2), "✈", font=ImageFont.truetype(FONT_BOLD, 22 * k), anchor="mm", fill=(255, 255, 255, 235))
    # burgulu ip (iki tel), halkadan sola dışarı
    cx, cy = ox + 38 * k, oy + h // 2
    pts = [(cx - (cx + 10 * k) * t, cy - 44 * k * math.sin(t * 2.2)) for t in [i / 40 for i in range(41)]]
    for off, col in ((-2.5, (214, 198, 160)), (2.5, (240, 228, 196))):
        d.line([(x, y + off * k) for x, y in pts], fill=col + (255,), width=4 * k, joint="curve")
    for i in range(0, 40, 2):  # bükülme izleri
        x, y = pts[i]
        d.line([(x - 2 * k, y - 4 * k), (x + 2 * k, y + 4 * k)], fill=(180, 160, 120, 255), width=k)
    # metal halka (perçin)
    for r, col in ((hole + 9 * k, (120, 120, 125)), (hole + 7 * k, (215, 215, 220)), (hole + 4 * k, (160, 160, 168))):
        d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=col + (255,))
    d.ellipse([cx - hole, cy - hole, cx + hole, cy + hole], fill=(0, 0, 0, 0))
    d.arc([cx - hole - 7 * k, cy - hole - 7 * k, cx + hole + 7 * k, cy + hole + 7 * k], 200, 290, fill=(255, 255, 255, 220), width=2 * k)
    # yazılar
    tx = ox + 72 * k
    d.text((tx, oy + 20 * k), sub.replace("✈", " "), font=fsub, anchor="lt", fill=(150, 120, 80, 255))
    pw = meas.textlength(sub.split("✈")[0], font=fsub)
    if "✈" in sub:
        d.text((tx + pw + 1 * k, oy + 20 * k), "✈", font=fpl, anchor="lt", fill=accent + (255,))
    d.text((tx, oy + 60 * k), text, font=font, anchor="lm", fill=INK + (255,))
    img = img.rotate(3, resample=Image.BICUBIC, expand=True)
    return img.resize((img.width // k, img.height // k), Image.LANCZOS)


def _ticket_cta(title: str, sub: str, accent) -> Image.Image:
    """Bilet biçiminde "Takip et" kartı."""
    k = 2
    f1 = ImageFont.truetype(str(ASSETS / "SpaceMono-Bold.ttf"), 64 * k)
    f2 = ImageFont.truetype(str(ASSETS / "Caveat-Variable.ttf"), 58 * k)
    try:
        f2.set_variation_by_axes([700])
    except Exception:  # noqa: BLE001
        pass
    meas = ImageDraw.Draw(Image.new("L", (1, 1)))
    stub = 150 * k
    w = int(max(meas.textlength(title, font=f1), meas.textlength(sub, font=f2)) + stub + 110 * k)
    h = 200 * k
    pad = 30 * k
    img = Image.new("RGBA", (w + 2 * pad, h + 2 * pad), (0, 0, 0, 0))
    from PIL import ImageFilter
    sh = Image.new("RGBA", img.size, (0, 0, 0, 0))
    ImageDraw.Draw(sh).rounded_rectangle([pad + 6 * k, pad + 14 * k, pad + w, pad + h + 10 * k], 24 * k, fill=(0, 0, 0, 120))
    img = Image.alpha_composite(img, sh.filter(ImageFilter.GaussianBlur(12 * k)))
    d = ImageDraw.Draw(img)
    d.rounded_rectangle([pad, pad, pad + w, pad + h], 24 * k, fill=PAPER + (255,))
    d.rounded_rectangle([pad, pad, pad + stub, pad + h], 24 * k, fill=accent + (255,))
    d.rectangle([pad + stub - 30 * k, pad, pad + stub, pad + h], fill=accent + (255,))
    for y in range(pad + 18 * k, pad + h - 10 * k, 22 * k):  # delikli çizgi
        d.rectangle([pad + stub - 3 * k, y, pad + stub + 3 * k, y + 11 * k], fill=PAPER + (255,))
    for cy in (pad, pad + h):  # çentikler
        d.ellipse([pad + stub - 22 * k, cy - 22 * k, pad + stub + 22 * k, cy + 22 * k], fill=(0, 0, 0, 0))
    d.text((pad + stub // 2, pad + h // 2), "✈", font=ImageFont.truetype(FONT_BOLD, 100 * k),
           anchor="mm", fill=(255, 255, 255, 255))
    tx = pad + stub + 50 * k
    d.text((tx, pad + 70 * k), title, font=f1, anchor="lm", fill=INK + (255,))
    d.text((tx, pad + 145 * k), sub, font=f2, anchor="lm", fill=accent + (255,))
    return img.resize((img.width // k, img.height // k), Image.LANCZOS)


def overlay(channel: dict, out: str) -> str:
    """Video boyunca görünen köşe logosu ve kullanıcı adı (şeffaf PNG)."""
    img = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    if channel.get("style") == "travel":
        tag = _luggage_tag(channel.get("series", ""), _hex(channel.get("accent", "")), channel.get("tag_sub", "IST ✈ DÜNYA"))
        img.paste(tag, (-30, 74), tag)
        user = (channel.get("username") or "").lstrip("@")
        if user:
            f = ImageFont.truetype(str(ASSETS / "SpaceMono-Bold.ttf"), 28)
            ImageDraw.Draw(img).text((60, 96 + tag.height + 4), f"@{user}", font=f, fill=(255, 255, 255, 235),
                                     stroke_width=3, stroke_fill=(20, 20, 20, 180))
        img.save(out)
        return out
    series = channel.get("series", "Can Merak Ediyor")
    badge = _pill(series, 34, (239, 68, 68), icon=channel.get("badge_icon", "?"))
    img.paste(badge, (36, 150), badge)
    user = (channel.get("username") or "").lstrip("@")
    if user:
        font = ImageFont.truetype(FONT_BOLD, 30)
        d = ImageDraw.Draw(img)
        d.text((60, 150 + badge.height + 10), f"@{user}", font=font, fill=(255, 255, 255, 230),
               stroke_width=3, stroke_fill=(30, 25, 45, 200))
    img.save(out)
    return out


def endcard(channel: dict, out: str) -> str:
    """Son saniyelerde beliren "Takip et" kartı (şeffaf PNG, gökyüzü bölgesinde)."""
    img = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    user = (channel.get("username") or "").lstrip("@")
    if channel.get("style") == "travel":
        # Seyahat temasında sondaki hatırlatıcı videonun içinde animasyonlu çizilir (mograph "social");
        # burada yalnızca "ticket_endcard": true istenirse durağan bilet kartı basılır.
        if channel.get("ticket_endcard"):
            sub = channel.get("cta_sub") or (f"@{user}" if user else channel.get("tagline", ""))
            card = _ticket_cta(channel.get("cta", "TAKİP ET"), sub, _hex(channel.get("accent", "")))
            img.paste(card, (W // 2 - card.width // 2, 300), card)
        img.save(out)
        return out
    big = _pill(channel.get("cta", "TAKİP ET!"), 70, (239, 68, 68), icon=channel.get("cta_icon", "+"))
    img.paste(big, (W // 2 - big.width // 2, 380), big)
    sub = channel.get("cta_sub") or (f"@{user}" if user else channel.get("tagline", "Her gün yeni bir merak!"))
    small = _pill(sub, 40, (59, 130, 246), icon=None)
    img.paste(small, (W // 2 - small.width // 2, 380 + big.height + 14), small)
    img.save(out)
    return out


def cover(proj, channel: dict, out: str) -> str:
    """Reels kapağı: büyük başlık, şaşkın Can, konu nesnesi."""
    first = proj.scenes[0]
    setting = first.setting or "meadow"
    frame = cartoon.background(setting if setting in cartoon.SETTINGS else "meadow", 1).copy()
    # konu nesnesi (varsa ilki)
    obj = channel.get("cover_object") or next((o for sc in proj.scenes for o in (sc.objects or [])), None)
    if obj:
        from .objects import sprite
        kind = obj if isinstance(obj, str) else obj["type"]
        sp = sprite(kind).resize((560, 560))
        frame.paste(sp, (W - 560 - 10, 820), sp)
    # başrol
    hero = next(iter(proj.characters.items()), (None, {}))
    name, c = hero
    for nm, cc in proj.characters.items():
        if cc.get("kind") == "child":
            name, c = nm, cc
            break
    if name:
        kind = c.get("kind", "blob")
        extra = tuple(sorted((k, v) for k, v in c.items() if k in cartoon.CHILD_DEFAULTS))
        spr = cartoon.character(kind, c.get("color", cartoon.DEFAULT_COLORS.get(kind, "#22C55E")),
                                c.get("accessory", ""), (150, 150), 3, False, 0, "surprised", False, False, extra)
        spr = spr.resize((int(spr.width * 1.55), int(spr.height * 1.55)), Image.LANCZOS)
        sh = cartoon._shadow(420)
        frame.paste(sh, (W // 2 - 120 - sh.width // 2, 1560 - sh.height // 2), sh)
        frame.paste(spr, (W // 2 - 120 - spr.width // 2, 1570 - spr.height), spr)
    # başlık
    title = (proj.hook or first.text).upper()
    lines = textwrap.wrap(title, 14)[:3]
    d = ImageDraw.Draw(frame)
    size = 118 if max(len(x) for x in lines) <= 12 else 100
    font = ImageFont.truetype(FONT_BOLD, size)
    y = 430
    for ln in lines:
        d.text((W // 2, y), ln, font=font, anchor="mm", fill=(255, 255, 255), stroke_width=12,
               stroke_fill=OL)
        y += int(size * 1.12)
    badge = _pill(channel.get("series", "Can Merak Ediyor"), 40, (239, 68, 68), icon=channel.get("badge_icon", "?"))
    frame.paste(badge, (W // 2 - badge.width // 2, 250), badge)
    frame.save(out)
    return out

