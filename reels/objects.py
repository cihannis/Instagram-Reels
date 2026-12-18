"""Konu nesneleri ve bilgi kartları (2.5D, tamamen yerel çizim).

Sahnede:
    "objects": [{"type": "octopus", "pos": "center", "size": 1.0, "anim": "float", "at": 0.0}]
    "card": {"text": "3 KALP!", "sub": "Ahtapotun", "color": "#FDE047", "at": 0.5}

Yeni bir nesne eklemek için `_draw_<ad>` fonksiyonu yazıp OBJECTS sözlüğüne ekleyin.
"""
from __future__ import annotations

import math
import random
from functools import lru_cache

from PIL import Image, ImageDraw, ImageFont

from .cartoon import OL, RE, SS, E, Multi, Painter, Poly, W, _rgb, _shade, _star

S = 500  # nesne tasarım alanı (nihai piksel)
FONT_BOLD = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"


def _c(v):  # tasarım birimi -> süper örneklenmiş piksel
    return v * SS


def _face(d: ImageDraw.ImageDraw, cx, cy, r, mood="happy"):
    """Nesnelere sevimli yüz."""
    for side in (-1, 1):
        ex = cx + side * r * 0.38
        d.ellipse([_c(ex - r * 0.16), _c(cy - r * 0.2), _c(ex + r * 0.16), _c(cy + r * 0.16)], fill="white",
                  outline=OL, width=_c(3))
        d.ellipse([_c(ex - r * 0.08), _c(cy - r * 0.1), _c(ex + r * 0.08), _c(cy + r * 0.1)], fill=OL)
        d.ellipse([_c(ex - r * 0.02), _c(cy - r * 0.08), _c(ex + r * 0.05), _c(cy - r * 0.01)], fill="white")
    if mood == "happy":
        d.arc([_c(cx - r * 0.25), _c(cy + r * 0.05), _c(cx + r * 0.25), _c(cy + r * 0.4)], 20, 160, fill=OL,
              width=_c(4))
    for side in (-1, 1):
        d.ellipse([_c(cx + side * r * 0.62 - r * 0.12), _c(cy + r * 0.12), _c(cx + side * r * 0.62 + r * 0.12),
                   _c(cy + r * 0.3)], fill=(251, 146, 160))


def _canvas():
    img = Image.new("RGBA", (S * SS, S * SS), (0, 0, 0, 0))
    return img, Painter(img, depth=1.0, ao=0.3, auto_outline=True)


def _draw_octopus(p, d):
    col = (168, 85, 247)
    for k in range(8):  # dokunaçlar: aşağı doğru, uçları kıvrık
        bx = 140 + k * 31
        sway = (k - 3.5) * 14
        segs = [(bx, 300), (bx + sway * 0.6, 370), (bx + sway, 430), (bx + sway * 1.6 + (12 if k % 2 else -12), 478)]
        for j in range(3):
            (x1, y1), (x2, y2) = segs[j], segs[j + 1]
            ang = math.atan2(y2 - y1, x2 - x1) - math.pi / 2
            r = 30 - j * 7
            p.part(RE(_c((x1 + x2) / 2), _c((y1 + y2) / 2), _c(r), _c(math.hypot(x2 - x1, y2 - y1) / 2 + r * 0.8),
                      ang), col, ao=0.15)
        for j in (1, 2):
            sx, sy = segs[j]
            d.ellipse([_c(sx - 6), _c(sy - 6), _c(sx + 6), _c(sy + 6)], fill=(233, 213, 255))
    p.part(E(_c(250), _c(200), _c(155), _c(145)), col)
    _face(d, 250, 225, 130)


def _draw_bee(p, d):
    for side in (-1, 1):  # kanatlar
        p.part(RE(_c(250 + side * 70), _c(150), _c(70), _c(95), side * 0.5), (224, 242, 254), depth=0.4,
               spec=0.9)
    p.part(RE(_c(410), _c(270), _c(14), _c(40), 1.2), (30, 27, 40))  # iğne
    body = E(_c(250), _c(270), _c(170), _c(120))
    p.part(body, (250, 204, 21))
    for x in (215, 290, 360):  # çizgiler (gövde içine kırpılır)
        m = Image.new("L", p.img.size, 0)
        body(ImageDraw.Draw(m), 255, None, 0)
        st = Image.new("L", p.img.size, 0)
        ImageDraw.Draw(st).ellipse([_c(x - 24), _c(140), _c(x + 24), _c(400)], fill=255)
        from PIL import ImageChops
        p.img.paste((40, 32, 40, 255), (0, 0) + p.img.size, ImageChops.multiply(m, st))
    for side in (-1, 1):  # antenler
        d.line([(_c(150 + side * 20), _c(180)), (_c(120 + side * 30), _c(90))], fill=OL, width=_c(6))
        d.ellipse([_c(110 + side * 30), _c(80), _c(130 + side * 30), _c(100)], fill=OL)
    _face(d, 140, 265, 85)


def _draw_honey(p, d):
    p.part(lambda dd, f, o, w: dd.rounded_rectangle([_c(130), _c(170), _c(370), _c(440)], _c(60), fill=f,
                                                     outline=o, width=w), (245, 158, 11), spec=0.9)
    p.part(lambda dd, f, o, w: dd.rounded_rectangle([_c(150), _c(120), _c(350), _c(185)], _c(20), fill=f,
                                                     outline=o, width=w), (161, 98, 7))
    p.part(lambda dd, f, o, w: dd.rounded_rectangle([_c(175), _c(260), _c(325), _c(350)], _c(18), fill=f,
                                                     outline=o, width=w), (254, 243, 199), depth=0.3)
    font = ImageFont.truetype(FONT_BOLD, _c(46))
    d.text((_c(250), _c(305)), "BAL", font=font, anchor="mm", fill=(146, 64, 14))
    p.part(Multi(E(_c(200), _c(190), _c(30), _c(40)), E(_c(270), _c(200), _c(24), _c(48))), (245, 158, 11),
           outline=None)


def _draw_volcano(p, d):
    p.part(Poly([(_c(40), _c(470)), (_c(200), _c(170)), (_c(300), _c(170)), (_c(460), _c(470))]), (120, 72, 40))
    p.part(Poly([(_c(200), _c(170)), (_c(300), _c(170)), (_c(330), _c(250)), (_c(280), _c(230)),
                 (_c(250), _c(290)), (_c(215), _c(235)), (_c(170), _c(250))]), (249, 115, 22), spec=0.6)
    p.part(E(_c(250), _c(170), _c(55), _c(18)), (220, 38, 38), outline=None)


def _draw_moon_phases(p, d):
    """Hilal, yarım ay, şişkin ay, dolunay."""
    from PIL import ImageChops
    dark = (40, 50, 90, 255)
    for k in range(4):
        cx, cy, r = 70 + k * 120, 250, 52
        p.part(E(_c(cx), _c(cy), _c(r), _c(r)), (254, 249, 195), ao=0, spec=0.1)
        m = Image.new("L", p.img.size, 0)
        ImageDraw.Draw(m).ellipse([_c(cx - r), _c(cy - r), _c(cx + r), _c(cy + r)], fill=255)
        sh = Image.new("L", p.img.size, 0)
        sd = ImageDraw.Draw(sh)
        if k == 0:  # hilal: sağda ince aydınlık
            sd.ellipse([_c(cx - r - 30), _c(cy - r), _c(cx + r - 30), _c(cy + r)], fill=235)
        elif k == 1:  # yarım: sol yarı karanlık
            sd.rectangle([_c(cx - r), _c(cy - r), _c(cx), _c(cy + r)], fill=235)
        elif k == 2:  # şişkin: solda ince karanlık
            sd.rectangle([_c(cx - r), _c(cy - r), _c(cx - r * 0.55), _c(cy + r)], fill=235)
        if k < 3:
            p.img.paste(dark, (0, 0) + p.img.size, ImageChops.multiply(m, sh))
        d.ellipse([_c(cx - r), _c(cy - r), _c(cx + r), _c(cy + r)], outline=(110, 100, 60), width=_c(3))


def _draw_rainbow(p, d):
    cols = [(239, 68, 68), (249, 115, 22), (250, 204, 21), (34, 197, 94), (59, 130, 246), (99, 102, 241),
            (168, 85, 247)]
    for k, col in enumerate(cols):
        r = 220 - k * 22
        d.arc([_c(250 - r), _c(360 - r), _c(250 + r), _c(360 + r)], 180, 360, fill=col, width=_c(23))
    for cx in (70, 430):
        p.part(Multi(E(_c(cx - 40), _c(370), _c(50), _c(40)), E(_c(cx + 30), _c(370), _c(55), _c(42)),
                     E(_c(cx), _c(340), _c(55), _c(50))), (255, 255, 255), outline=None, depth=0.7, spec=0)


def _draw_earth(p, d):
    from PIL import ImageChops
    p.part(E(_c(250), _c(250), _c(200), _c(200)), (37, 99, 235), spec=0.7)
    m = Image.new("L", p.img.size, 0)
    ImageDraw.Draw(m).ellipse([_c(50), _c(50), _c(450), _c(450)], fill=255)
    land = Image.new("L", p.img.size, 0)
    ld = ImageDraw.Draw(land)
    for x, y, rx, ry in ((170, 170, 80, 60), (140, 260, 50, 90), (320, 190, 70, 50), (330, 320, 60, 70),
                         (250, 420, 90, 25)):
        ld.ellipse([_c(x - rx), _c(y - ry), _c(x + rx), _c(y + ry)], fill=255)
    p.img.paste((34, 197, 94, 255), (0, 0) + p.img.size, ImageChops.multiply(m, land))
    _face(d, 250, 250, 140)


def _draw_heart(p, d):
    shape = Multi(E(_c(175), _c(200), _c(100), _c(100)), E(_c(325), _c(200), _c(100), _c(100)),
                  Poly([(_c(85), _c(240)), (_c(415), _c(240)), (_c(250), _c(440))]))
    p.part(shape, (239, 68, 68), spec=0.9)
    _face(d, 250, 250, 120)


def _draw_snowflake(p, d):
    col = (59, 130, 246)
    for k in range(6):
        a = math.radians(k * 60)
        x2, y2 = 250 + 200 * math.cos(a), 250 + 200 * math.sin(a)
        d.line([(_c(250), _c(250)), (_c(x2), _c(y2))], fill=col, width=_c(22))
        for f in (0.45, 0.72):
            bx, by = 250 + 200 * f * math.cos(a), 250 + 200 * f * math.sin(a)
            for s in (-1, 1):
                b = a + s * math.radians(45)
                d.line([(_c(bx), _c(by)), (_c(bx + 60 * math.cos(b)), _c(by + 60 * math.sin(b)))], fill=col,
                       width=_c(14))
    p.part(E(_c(250), _c(250), _c(45), _c(45)), (147, 197, 253))


def _draw_storm_cloud(p, d):
    p.part(Poly([(_c(260), _c(250)), (_c(200), _c(380)), (_c(250), _c(375)), (_c(210), _c(490)),
                 (_c(330), _c(330)), (_c(275), _c(335)), (_c(320), _c(250))]), (250, 204, 21), spec=0.8)
    p.part(Multi(E(_c(150), _c(210), _c(100), _c(80)), E(_c(260), _c(170), _c(120), _c(105)),
                 E(_c(360), _c(215), _c(100), _c(80)), E(_c(250), _c(250), _c(170), _c(60))), (100, 116, 139),
           depth=0.7)


def _draw_fish(p, d):
    p.part(Poly([(_c(110), _c(250)), (_c(20), _c(170)), (_c(40), _c(250)), (_c(20), _c(330))]), (234, 88, 12))
    p.part(E(_c(270), _c(250), _c(180), _c(120)), (249, 115, 22))
    p.part(Poly([(_c(230), _c(140)), (_c(320), _c(70)), (_c(330), _c(145))]), (234, 88, 12))
    for x in (200, 260):
        d.arc([_c(x - 40), _c(160), _c(x + 40), _c(340)], 300, 60, fill=(194, 65, 12), width=_c(5))
    d.ellipse([_c(360), _c(200), _c(410), _c(250)], fill="white", outline=OL, width=_c(3))
    d.ellipse([_c(378), _c(212), _c(402), _c(240)], fill=OL)
    d.arc([_c(390), _c(255), _c(430), _c(290)], 100, 200, fill=OL, width=_c(4))


def _draw_magnet(p, d):
    col = (220, 38, 38)
    p.part(lambda dd, f, o, w: dd.arc([_c(110), _c(90), _c(390), _c(370)], 180, 360, fill=f, width=_c(80))
           if f else dd.arc([_c(110), _c(90), _c(390), _c(370)], 180, 360, fill=o, width=w), col)
    for x in (110, 310):
        p.part(lambda dd, f, o, w, x=x: dd.rectangle([_c(x), _c(230), _c(x + 80), _c(350)], fill=f, outline=o,
                                                    width=w), col)
        p.part(lambda dd, f, o, w, x=x: dd.rectangle([_c(x), _c(350), _c(x + 80), _c(420)], fill=f, outline=o,
                                                    width=w), (203, 213, 225), spec=0.9)


def _draw_sun(p, d):
    for k in range(12):
        a = math.radians(k * 30)
        pts = [(250 + 150 * math.cos(a - 0.15), 250 + 150 * math.sin(a - 0.15)),
               (250 + 235 * math.cos(a), 250 + 235 * math.sin(a)),
               (250 + 150 * math.cos(a + 0.15), 250 + 150 * math.sin(a + 0.15))]
        p.part(Poly([(_c(x), _c(y)) for x, y in pts]), (251, 146, 60))
    p.part(E(_c(250), _c(250), _c(160), _c(160)), (250, 204, 21))
    _face(d, 250, 250, 140)


def _draw_question(p, d):
    p.part(lambda dd, f, o, w: dd.arc([_c(130), _c(40), _c(370), _c(280)], 180, 90, fill=f, width=_c(70))
           if f else dd.arc([_c(130), _c(40), _c(370), _c(280)], 180, 90, fill=o, width=w), (250, 204, 21))
    p.part(lambda dd, f, o, w: dd.rectangle([_c(215), _c(250), _c(285), _c(350)], fill=f, outline=o, width=w),
           (250, 204, 21))
    p.part(E(_c(250), _c(430), _c(45), _c(45)), (250, 204, 21))


def _draw_lightbulb(p, d):
    p.part(lambda dd, f, o, w: dd.rounded_rectangle([_c(195), _c(340), _c(305), _c(440)], _c(16), fill=f,
                                                     outline=o, width=w), (148, 163, 184), spec=0.9)
    p.part(E(_c(250), _c(220), _c(150), _c(150)), (253, 224, 71), spec=0.9)
    d.line([(_c(220), _c(300)), (_c(235), _c(220)), (_c(250), _c(290)), (_c(265), _c(220)), (_c(280), _c(300))],
           fill=(217, 119, 6), width=_c(8), joint="curve")


# ---------------- işletme / yemek nesneleri ----------------

def _pizza_top(p, d, cx, cy, r, rnd_seed=4):
    import random as _r
    rnd = _r.Random(rnd_seed)
    p.part(E(_c(cx), _c(cy), _c(r), _c(r)), (217, 145, 66), spec=0.3)              # hamur kenarı
    p.part(E(_c(cx), _c(cy), _c(r * 0.86), _c(r * 0.86)), (220, 60, 40), outline=None, depth=0.4)  # sos
    p.part(Multi(*[E(_c(cx + r * 0.42 * math.cos(a)), _c(cy + r * 0.42 * math.sin(a)), _c(r * 0.42), _c(r * 0.38))
                   for a in [k * math.pi / 3 for k in range(6)]], E(_c(cx), _c(cy), _c(r * 0.5), _c(r * 0.5))),
           (254, 215, 120), outline=None, depth=0.5, spec=0.5)                           # peynir
    for k in range(7):  # sucuk
        a, rr = rnd.uniform(0, 6.28), rnd.uniform(0.15, 0.62) * r
        x, y = cx + rr * math.cos(a), cy + rr * math.sin(a)
        p.part(E(_c(x), _c(y), _c(r * 0.12), _c(r * 0.12)), (185, 28, 28), width=_c(3), spec=0.6)
    for k in range(6):  # zeytin
        a, rr = rnd.uniform(0, 6.28), rnd.uniform(0.2, 0.7) * r
        x, y = cx + rr * math.cos(a), cy + rr * math.sin(a)
        d.ellipse([_c(x - r * 0.05), _c(y - r * 0.05), _c(x + r * 0.05), _c(y + r * 0.05)], fill=(30, 30, 35))
        d.ellipse([_c(x - r * 0.02), _c(y - r * 0.02), _c(x + r * 0.02), _c(y + r * 0.02)], fill=(254, 215, 120))
    for k in range(5):  # fesleğen
        a, rr = rnd.uniform(0, 6.28), rnd.uniform(0.2, 0.7) * r
        x, y = cx + rr * math.cos(a), cy + rr * math.sin(a)
        p.part(RE(_c(x), _c(y), _c(r * 0.09), _c(r * 0.05), a), (34, 150, 70), width=_c(2))
    for k in range(6):  # dilim çizgileri
        a = k * math.pi / 3 + 0.3
        d.line([(_c(cx), _c(cy)), (_c(cx + r * 0.86 * math.cos(a)), _c(cy + r * 0.86 * math.sin(a)))],
               fill=(150, 70, 30), width=_c(3))


def _draw_pizza(p, d):
    _pizza_top(p, d, 250, 250, 225)


def _draw_pizza_slice(p, d):
    tip, l, r_ = (250, 470), (95, 95), (405, 95)
    p.part(Poly([(_c(x), _c(y)) for x, y in (tip, l, r_)]), (254, 205, 100), spec=0.5)
    p.part(lambda dd, f, o, w: dd.rounded_rectangle([_c(80), _c(55), _c(420), _c(120)], _c(30), fill=f, outline=o,
                                                    width=w), (217, 145, 66), spec=0.3)  # kenar
    for x, y in ((210, 190), (290, 230), (240, 310), (300, 150)):
        p.part(E(_c(x), _c(y), _c(30), _c(30)), (185, 28, 28), width=_c(3), spec=0.6)
    for x in (160, 330):  # akan peynir
        p.part(lambda dd, f, o, w, x=x: dd.rounded_rectangle([_c(x - 14), _c(110), _c(x + 14), _c(210)], _c(14),
                                                             fill=f, outline=o, width=w), (254, 215, 120), spec=0.5)


def _draw_pizza_box(p, d):
    p.part(Poly([(_c(40), _c(250)), (_c(250), _c(170)), (_c(460), _c(250)), (_c(250), _c(330))]), (214, 170, 110))
    p.part(Poly([(_c(40), _c(250)), (_c(250), _c(330)), (_c(250), _c(420)), (_c(40), _c(340))]), (190, 140, 85))
    p.part(Poly([(_c(460), _c(250)), (_c(250), _c(330)), (_c(250), _c(420)), (_c(460), _c(340))]), (170, 120, 70))
    d.ellipse([_c(170), _c(215), _c(330), _c(285)], outline=(185, 28, 28), width=_c(8))
    for k, x in enumerate((190, 250, 310)):  # buhar
        d.arc([_c(x - 25), _c(60 + k * 8), _c(x + 25), _c(120 + k * 8)], 90, 270, fill=(255, 255, 255), width=_c(9))
        d.arc([_c(x - 25), _c(110 + k * 8), _c(x + 25), _c(170 + k * 8)], 270, 90, fill=(255, 255, 255), width=_c(9))


def _draw_phone(p, d):
    p.part(lambda dd, f, o, w: dd.rounded_rectangle([_c(160), _c(60), _c(340), _c(440)], _c(36), fill=f, outline=o,
                                                    width=w), (30, 41, 59), spec=0.8)
    p.part(lambda dd, f, o, w: dd.rounded_rectangle([_c(178), _c(100), _c(322), _c(400)], _c(14), fill=f, outline=o,
                                                    width=w), (34, 197, 94), outline=None, depth=0.3)
    # ahize simgesi
    d.arc([_c(205), _c(195), _c(295), _c(305)], 100, 260, fill="white", width=_c(18))
    d.rounded_rectangle([_c(210), _c(186), _c(236), _c(218)], _c(6), fill="white")
    d.rounded_rectangle([_c(210), _c(282), _c(236), _c(314)], _c(6), fill="white")
    for k in (1, 2):  # çalma dalgaları
        d.arc([_c(250 - 60 * k - 120), _c(250 - 60 * k - 120), _c(250 + 60 * k + 120), _c(250 + 60 * k + 120)],
              -40, 40, fill=(250, 204, 21), width=_c(10))
        d.arc([_c(250 - 60 * k - 120), _c(250 - 60 * k - 120), _c(250 + 60 * k + 120), _c(250 + 60 * k + 120)],
              140, 220, fill=(250, 204, 21), width=_c(10))


def _draw_location_pin(p, d):
    p.part(Multi(E(_c(250), _c(190), _c(140), _c(140)),
                 Poly([(_c(130), _c(250)), (_c(370), _c(250)), (_c(250), _c(470))])), (239, 68, 68), spec=0.9)
    p.part(E(_c(250), _c(190), _c(60), _c(60)), (255, 255, 255), depth=0.6)


def _draw_scooter(p, d):
    for x in (130, 380):
        p.part(E(_c(x), _c(380), _c(62), _c(62)), (30, 41, 59), spec=0.4)
        p.part(E(_c(x), _c(380), _c(26), _c(26)), (148, 163, 184), outline=None)
    p.part(Poly([(_c(120), _c(330)), (_c(330), _c(330)), (_c(420), _c(250)), (_c(440), _c(330)),
                 (_c(420), _c(370)), (_c(110), _c(370))]), (239, 68, 68), spec=0.8)
    p.part(lambda dd, f, o, w: dd.rounded_rectangle([_c(60), _c(170), _c(230), _c(320)], _c(20), fill=f, outline=o,
                                                    width=w), (250, 204, 21))   # sıcak kutu
    d.text((_c(145), _c(245)), "PİZZA", font=ImageFont.truetype(FONT_BOLD, _c(40)), anchor="mm", fill=OL)
    d.line([(_c(400), _c(260)), (_c(370), _c(150))], fill=OL, width=_c(14))
    d.line([(_c(340), _c(150)), (_c(410), _c(150))], fill=OL, width=_c(14))


OBJECTS = {
    "octopus": _draw_octopus, "bee": _draw_bee, "honey": _draw_honey, "volcano": _draw_volcano,
    "moon_phases": _draw_moon_phases, "rainbow": _draw_rainbow, "earth": _draw_earth, "heart": _draw_heart,
    "snowflake": _draw_snowflake, "storm_cloud": _draw_storm_cloud, "fish": _draw_fish, "magnet": _draw_magnet,
    "sun": _draw_sun, "question": _draw_question, "lightbulb": _draw_lightbulb,
    "pizza": _draw_pizza, "pizza_slice": _draw_pizza_slice, "pizza_box": _draw_pizza_box, "phone": _draw_phone,
    "location_pin": _draw_location_pin, "scooter": _draw_scooter,
}


@lru_cache(maxsize=64)
def sprite(kind: str) -> Image.Image:
    if kind not in OBJECTS:
        raise ValueError(f"Bilinmeyen nesne: {kind}. Mevcut: {', '.join(OBJECTS)}")
    img, p = _canvas()
    OBJECTS[kind](p, ImageDraw.Draw(img))
    return img.resize((S, S), Image.LANCZOS)


# ---------------- bilgi kartı ----------------

@lru_cache(maxsize=32)
def card_sprite(text: str, sub: str = "", color: str = "#FDE047") -> Image.Image:
    f1 = ImageFont.truetype(FONT_BOLD, 120 * SS)
    f2 = ImageFont.truetype(FONT_BOLD, 52 * SS)
    tmp = ImageDraw.Draw(Image.new("L", (1, 1)))
    if "\n" in text:
        return _multiline_card(text, sub, color)
    tw = tmp.textlength(text, font=f1)
    sw = tmp.textlength(sub, font=f2) if sub else 0
    w = int(max(tw, sw) + 120 * SS)
    w = min(w, (W - 80) * SS)
    h = (250 if sub else 190) * SS
    img = Image.new("RGBA", (w + 40 * SS, h + 40 * SS), (0, 0, 0, 0))
    p = Painter(img, depth=0.35, ao=0.0, auto_outline=False)
    p.part(lambda d, f, o, ww: d.rounded_rectangle([20 * SS, 20 * SS, 20 * SS + w, 20 * SS + h], 50 * SS, fill=f,
                                                   outline=o, width=ww), _rgb(color), outline=OL, width=8 * SS,
           spec=0.4)
    d = ImageDraw.Draw(img)
    cx = 20 * SS + w / 2
    if sub:
        d.text((cx, 20 * SS + 70 * SS), sub, font=f2, anchor="mm", fill=_shade(color, 0.35))
        y = 20 * SS + 165 * SS
    else:
        y = 20 * SS + h / 2
    size = 120 * SS
    while d.textlength(text, font=f1) > w - 60 * SS and size > 40 * SS:  # sığmazsa küçült
        size -= 6 * SS
        f1 = ImageFont.truetype(FONT_BOLD, size)
    d.text((cx, y), text, font=f1, anchor="mm", fill="white", stroke_width=9 * SS, stroke_fill=OL)
    return img.resize((img.width // SS, img.height // SS), Image.LANCZOS)


def _multiline_card(text: str, sub: str, color: str) -> Image.Image:
    """Çok satırlı kart (atasözü gibi uzun sözler için). Satırlar "\n" ile ayrılır."""
    lines = text.split("\n")
    tmp = ImageDraw.Draw(Image.new("L", (1, 1)))
    maxw = (W - 120) * SS
    size = 92 * SS
    while size > 36 * SS:
        f1 = ImageFont.truetype(FONT_BOLD, size)
        if max(tmp.textlength(ln, font=f1) for ln in lines) <= maxw - 80 * SS:
            break
        size -= 4 * SS
    f2 = ImageFont.truetype(FONT_BOLD, 46 * SS)
    lh = int(size * 1.18)
    top = 80 * SS if sub else 45 * SS
    w = int(min(maxw, max(tmp.textlength(ln, font=f1) for ln in lines) + 110 * SS))
    if sub:
        w = max(w, int(tmp.textlength(sub, font=f2) + 110 * SS))
    h = top + lh * len(lines) + 40 * SS
    img = Image.new("RGBA", (w + 40 * SS, h + 40 * SS), (0, 0, 0, 0))
    p = Painter(img, depth=0.35, ao=0.0, auto_outline=False)
    p.part(lambda d, f, o, ww: d.rounded_rectangle([20 * SS, 20 * SS, 20 * SS + w, 20 * SS + h], 46 * SS, fill=f,
                                                   outline=o, width=ww), _rgb(color), outline=OL, width=8 * SS,
           spec=0.4)
    d = ImageDraw.Draw(img)
    cx = 20 * SS + w / 2
    if sub:
        d.text((cx, 20 * SS + 52 * SS), sub, font=f2, anchor="mm", fill=_shade(color, 0.35))
    for k, ln in enumerate(lines):
        y = 20 * SS + top + lh * k + lh / 2
        d.text((cx, y), ln, font=f1, anchor="mm", fill="white", stroke_width=8 * SS, stroke_fill=OL)
    return img.resize((img.width // SS, img.height // SS), Image.LANCZOS)


# ---------------- sahneye çizim ----------------

POSITIONS = {"center": (0.5, 0.33), "left": (0.27, 0.34), "right": (0.73, 0.34), "top": (0.5, 0.24),
             "low_left": (0.2, 0.55), "low_right": (0.8, 0.55)}


def _pop(t: float, at: float) -> float:
    """Belirme ölçeği: hızlı büyüme + hafif sekme."""
    x = (t - at) / 0.35
    if x < 0:
        return 0.0
    if x >= 1:
        return 1.0
    return 1 + 0.25 * math.sin(x * math.pi) * (1 - x) if x > 0.6 else x / 0.6 * 1.12


def draw_objects(frame: Image.Image, objects: list, card: dict | None, t: float, dur: float) -> None:
    for i, ob in enumerate(objects or []):
        ob = {"type": ob} if isinstance(ob, str) else ob
        spr = sprite(ob["type"])
        k = _pop(t, float(ob.get("at", 0.0)))
        if k <= 0:
            continue
        anim = ob.get("anim", "float")
        size = float(ob.get("size", 0.8)) * k
        rot = 0.0
        dy = 0.0
        if anim == "float":
            dy = 18 * math.sin(t * 2.2 + i)
            rot = 4 * math.sin(t * 1.6 + i)
        elif anim == "pulse":
            size *= 1 + 0.08 * abs(math.sin(t * 5))
        elif anim == "spin":
            rot = (t * 40) % 360
        elif anim == "shake":
            rot = 6 * math.sin(t * 25)
        elif anim == "flash":
            if int(t * 6) % 5 == 0:
                frame.paste((255, 255, 240), (0, 0) + frame.size,
                            Image.new("L", frame.size, 70))
        px, py = POSITIONS.get(ob.get("pos", "center"), POSITIONS["center"])
        s = max(2, int(spr.width * size))
        im = spr.resize((s, s), Image.BILINEAR)
        if rot:
            im = im.rotate(rot, resample=Image.BICUBIC, expand=True)
        x, y = int(W * px - im.width / 2), int(1920 * py - im.height / 2 + dy)
        frame.paste(im, (x, y), im)
        if ob["type"] == "volcano" and anim in ("erupt", "float"):  # lav parçacıkları
            rnd = random.Random(i)
            d = ImageDraw.Draw(frame)
            for j in range(14):
                ph = (t * 0.9 + rnd.random()) % 1.0
                vx = rnd.uniform(-1, 1) * 160 * size
                lx = W * px + vx * ph
                ly = y + im.height * 0.32 - (420 * ph - 520 * ph * ph) * size
                r = 14 * size * (1 - ph * 0.5)
                d.ellipse([lx - r, ly - r, lx + r, ly + r], fill=(249, 115 + int(80 * ph), 22))
    if card:
        k = _pop(t, float(card.get("at", 0.2)))
        if k > 0:
            spr = card_sprite(card["text"], card.get("sub", ""), card.get("color", "#FDE047"))
            w, h = int(spr.width * k), int(spr.height * k)
            if w > 2 and h > 2:
                im = spr.resize((w, h), Image.BILINEAR)
                im = im.rotate(-3 + 2 * math.sin(t * 2), resample=Image.BICUBIC, expand=True)
                y = int(1920 * float(card.get("y", 0.2)) - im.height / 2)
                frame.paste(im, (int(W / 2 - im.width / 2), y), im)


def preview_sheet(path: str) -> None:
    names = list(OBJECTS)
    cols = 5
    rows = math.ceil(len(names) / cols)
    sheet = Image.new("RGB", (cols * 300, rows * 300 + 300), (200, 225, 245))
    for i, n in enumerate(names):
        im = sprite(n).resize((260, 260))
        sheet.paste(im, ((i % cols) * 300 + 20, (i // cols) * 300 + 20), im)
    c = card_sprite("3 KALP!", "Ahtapotun")
    c = c.resize((int(c.width * 0.5), int(c.height * 0.5)))
    sheet.paste(c, (20, rows * 300 + 20), c)
    _star(ImageDraw.Draw(sheet), 1400, rows * 300 + 150, 60)
    sheet.save(path)
