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


def overlay(channel: dict, out: str) -> str:
    """Video boyunca görünen köşe logosu ve kullanıcı adı (şeffaf PNG)."""
    img = Image.new("RGBA", (W, H), (0, 0, 0, 0))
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

