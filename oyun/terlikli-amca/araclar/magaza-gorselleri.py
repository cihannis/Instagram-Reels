# Play Store ve Android simgeleri: simge-blender.py çizimlerinden arka plan ve yazı ekleyerek üretir (Pillow + fontTools).
# Çalıştırma:  python3 araclar/magaza-gorselleri.py <simge-blender-ciktisi>
# Yazar:  android-uygulama/assets/ (icon-only, icon-foreground, icon-background, splash, splash-dark)
#         magaza/ (simge-512.png, tanitim-1024x500.png)
import io, os, sys
from PIL import Image, ImageDraw, ImageFilter, ImageFont
from fontTools.ttLib import TTFont

SRC = os.path.abspath(sys.argv[1])
here = os.path.dirname(os.path.abspath(__file__))
oyun = os.path.join(here, '..')
ASSETS = os.path.join(oyun, 'android-uygulama', 'assets')
MAGAZA = os.path.join(oyun, 'magaza')
os.makedirs(ASSETS, exist_ok=True); os.makedirs(MAGAZA, exist_ok=True)

# Fredoka (OFL, Türkçe harfler eklenmiş: yazi-tipi-turkce.py): woff2 → ttf bellekte
FONTS = []
for f in ('fredoka-tr-700.woff2',):
    t = TTFont(os.path.join(oyun, 'fonts', f)); t.flavor = None
    b = io.BytesIO(); t.save(b); FONTS.append((b.getvalue(), set(t.getBestCmap().keys())))
def font_for(ch, size):
    for data, cmap in FONTS:
        if ord(ch) in cmap: return ImageFont.truetype(io.BytesIO(data), size)
    return ImageFont.truetype(io.BytesIO(FONTS[0][0]), size)

def yazi(img, text, cx, cy, size, fill, stroke=(34, 26, 30), sw=None, shadow=True):
    sw = sw or max(2, size // 9)
    d = ImageDraw.Draw(img)
    parts = [(ch, font_for(ch, size)) for ch in text]
    widths = [d.textlength(ch, font=f) for ch, f in parts]
    x = cx - sum(widths) / 2
    for (ch, f), w in zip(parts, widths):
        if shadow: d.text((x + size * 0.06, cy + size * 0.08), ch, font=f, fill=stroke, anchor='lm', stroke_width=sw, stroke_fill=stroke)
        d.text((x, cy), ch, font=f, fill=fill, anchor='lm', stroke_width=sw, stroke_fill=stroke)
        x += w

def gok(w, h, top=(86, 174, 240), bot=(255, 236, 196)):
    g = Image.new('RGB', (1, h))
    for y in range(h):
        t = y / max(1, h - 1); g.putpixel((0, y), tuple(int(top[i] + (bot[i] - top[i]) * t) for i in range(3)))
    return g.resize((w, h)).convert('RGBA')

def gunes(img, cx, cy, r):
    o = Image.new('RGBA', img.size, (0, 0, 0, 0)); d = ImageDraw.Draw(o)
    for k in range(6, 0, -1):
        rr = r * (1 + k * 0.18); d.ellipse((cx - rr, cy - rr, cx + rr, cy + rr), fill=(255, 245, 200, 22))
    d.ellipse((cx - r, cy - r, cx + r, cy + r), fill=(255, 236, 160, 255))
    img.alpha_composite(o)

kafa = Image.open(os.path.join(SRC, 'simge-kafa.png')).convert('RGBA')
kare = kafa   # simge-blender kafayı kareye ortalı çizer

def simge(n, pad=0.0, bg=True):
    img = gok(n, n, (92, 180, 240), (255, 226, 170)) if bg else Image.new('RGBA', (n, n), (0, 0, 0, 0))
    if bg: gunes(img, int(n * 0.8), int(n * 0.2), int(n * 0.1))
    s = int(n * (1 - 2 * pad)); k = kare.resize((s, s), Image.LANCZOS)
    img.alpha_composite(k, ((n - s) // 2, n - s if not pad else (n - s) // 2 + int(n * pad * 0.6)))
    return img

simge(1024).convert('RGB').save(os.path.join(ASSETS, 'icon-only.png'))
simge(1024, pad=0.17, bg=False).save(os.path.join(ASSETS, 'icon-foreground.png'))
gok(1024, 1024, (92, 180, 240), (255, 226, 170)).convert('RGB').save(os.path.join(ASSETS, 'icon-background.png'))
simge(512).convert('RGB').save(os.path.join(MAGAZA, 'simge-512.png'))

# açılış ekranı: gökyüzü, ortada amca simgesi ve oyun adı
for fn, top, bot in (('splash.png', (92, 180, 240), (255, 226, 170)), ('splash-dark.png', (28, 36, 72), (92, 74, 120))):
    n = 2732; sp = gok(n, n, top, bot)
    k = kare.resize((900, 900), Image.LANCZOS)
    m = Image.new('L', (900, 900), 0); ImageDraw.Draw(m).ellipse((0, 0, 899, 899), fill=255)
    disk = Image.new('RGBA', (900, 900), (255, 246, 220, 255)); disk.alpha_composite(k); disk.putalpha(m)
    sp.alpha_composite(disk, ((n - 900) // 2, (n - 900) // 2 - 180))
    yazi(sp, 'TERLİKLİ AMCA', n // 2, n // 2 + 420, 170, (255, 210, 31))
    sp.convert('RGB').save(os.path.join(ASSETS, fn))

# tanıtım görseli 1024×500: gökyüzü, kaldırım, sağda el sallayan amca, solda ad ve slogan
W, H = 1024, 500
t = gok(W, H, (86, 174, 240), (255, 230, 186))
gunes(t, 120, 90, 46)
d = ImageDraw.Draw(t)
for i, (x, w, h, c) in enumerate(((0, 180, 210, (242, 184, 128)), (170, 150, 250, (167, 196, 160)), (310, 170, 200, (242, 167, 162)), (470, 160, 260, (203, 185, 220)), (620, 190, 220, (240, 215, 140)), (800, 230, 240, (159, 197, 216)))):
    d.rectangle((x, H - 80 - h, x + w, H - 80), fill=c + (255,))
    for wx in range(x + 22, x + w - 30, 48):
        for wy in range(H - 80 - h + 26, H - 130, 62): d.rectangle((wx, wy, wx + 26, wy + 34), fill=(79, 111, 143, 255), outline=(251, 241, 220, 255), width=4)
d.rectangle((0, H - 84, W, H), fill=(214, 204, 185, 255))
for x in range(0, W, 64): d.line((x, H - 84, x - 30, H), fill=(190, 180, 160, 255), width=3)
d.line((0, H - 50, W, H - 50), fill=(190, 180, 160, 255), width=3)
yer = Image.new('RGBA', (W, H), (0, 0, 0, 0)); ImageDraw.Draw(yer).rectangle((0, 0, W, H), fill=(255, 255, 255, 60))
t = Image.alpha_composite(t, yer.filter(ImageFilter.GaussianBlur(2)))
amca = Image.open(os.path.join(SRC, 'tanitim-amca.png')).convert('RGBA'); amca = amca.crop(amca.getbbox())
ah = 470; amca = amca.resize((int(amca.width * ah / amca.height), ah), Image.LANCZOS)
t.alpha_composite(amca, (W - amca.width - 70, H - ah - 12))
yazi(t, 'TERLİKLİ', 330, 150, 104, (255, 210, 31))
yazi(t, 'AMCA', 330, 262, 120, (255, 210, 31))
yazi(t, 'Bas, uzat, düşme!', 330, 370, 46, (255, 255, 255), sw=6)
t.convert('RGB').save(os.path.join(MAGAZA, 'tanitim-1024x500.png'))
print('yazıldı:', ASSETS, MAGAZA)
