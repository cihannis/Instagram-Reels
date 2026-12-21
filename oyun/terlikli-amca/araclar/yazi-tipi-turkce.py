# Fredoka'da (OFL) Türkçe İ Ş ş Ğ ğ yok: bu betik yazı tipinin 600 ve 700 kalınlıklarını sabitler, eksik harfleri
# Fredoka'nın kendi parçalarından (I/S/s/G/g + nokta/çengel/kısa işareti) birleşik glif olarak ekler ve oyunun
# kullandığı karakterlere indirip woff2 yazar.  Kaynak: github.com/google/fonts ofl/fredoka/Fredoka[wdth,wght].ttf
# Çalıştırma:  python3 araclar/yazi-tipi-turkce.py Fredoka[wdth,wght].ttf
# Değiştirilmiş yazı tipi OFL gereği aynı lisansla dağıtılır (fonts/FREDOKA-OFL.txt); ayrılmış ad "Fredoka" dosya içinde
# korunmaz, ad tablosu "Fredoka TR (Terlikli Amca)" olarak değiştirilir.
import io, os, sys
from fontTools.ttLib import TTFont
from fontTools.ttLib.tables._g_l_y_f import Glyph, GlyphComponent
from fontTools.varLib import instancer
from fontTools import subset

SRC = sys.argv[1]
here = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(here, '..', 'fonts')

def ekle(f, ad, kod, taban, isaret, dx, dy):
    gl = f['glyf']; hm = f['hmtx']
    g = Glyph(); g.numberOfContours = -1; g.components = []
    for n, x, y in ((taban, 0, 0), (isaret, dx, dy)):
        c = GlyphComponent(); c.glyphName = n; c.x = x; c.y = y; c.flags = 0x0004 if n == taban else 0; g.components.append(c)
    order = f.getGlyphOrder() + [ad]
    f.setGlyphOrder(order); gl.glyphOrder = order
    gl[ad] = g
    g.recalcBounds(gl)
    hm[ad] = (hm[taban][0], g.xMin)
    for t in f['cmap'].tables:
        if t.isUnicode(): t.cmap[kod] = ad

def merkez(gl, n):
    g = gl[n]; g.recalcBounds(gl); return (g.xMin + g.xMax) / 2, g.yMin, g.yMax

for w in (600, 700):
    f = instancer.instantiateVariableFont(TTFont(SRC), {'wght': w, 'wdth': 100})
    gl = f['glyf']
    m = lambda n: merkez(gl, n)
    # İ: büyük I üstüne nokta (i'nin noktası büyük harf yüksekliğine kaldırılır)
    ix, _, iy = m('I'); dx_, dy0, _ = m('uni0307')
    ekle(f, 'Idotaccent', 0x130, 'I', 'uni0307', round(ix - dx_), round(iy + 62 - dy0))
    # Ş ş: ç/Ç'deki çengel yerleşimi örnek alınır (biraz sağa kayık)
    cx_, _, _ = m('uni0327')
    for ad, kod, b, k in (('Scedilla', 0x15E, 'S', 16), ('scedilla', 0x15F, 's', 0)):
        bx, by, _ = m(b); ekle(f, ad, kod, b, 'uni0327', round(bx + 35 - cx_), k + round(by + 11))
    # Ğ ğ: kısa işareti; büyükte Í'daki gibi ~190 birim yukarı
    bx_, by0, _ = m('uni0306')
    for ad, kod, b, up in (('Gbreve', 0x11E, 'G', 190), ('gbreve', 0x11F, 'g', 0)):
        gx, _, _ = m(b); ekle(f, ad, kod, b, 'uni0306', round(gx - bx_), up)
    for rec in f['name'].names:
        if rec.nameID in (1, 3, 4, 6, 16):
            rec.string = {1: 'Fredoka TR', 3: 'FredokaTR-%d' % w, 4: 'Fredoka TR %d' % w, 6: 'FredokaTR-%d' % w, 16: 'Fredoka TR'}[rec.nameID]
    b = io.BytesIO(); f.save(b); b.seek(0); f = TTFont(b)   # glif sırası/ters harita tazelensin
    opt = subset.Options(); opt.flavor = 'woff2'; opt.layout_features = ['*']; opt.name_IDs = ['*']; opt.notdef_outline = True
    s = subset.Subsetter(opt)
    kodlar = list(range(0x20, 0x7F)) + list(range(0xA0, 0x100)) + [0x130, 0x131, 0x15E, 0x15F, 0x11E, 0x11F, 0x2013, 0x2014, 0x2018, 0x2019, 0x201C, 0x201D, 0x2026, 0x2022, 0x20BA, 0x2191, 0x2193, 0x2192]
    s.populate(unicodes=kodlar); s.subset(f)
    out = os.path.join(OUT, 'fredoka-tr-%d.woff2' % w)
    f.flavor = 'woff2'; f.save(out); print('yazıldı', out, os.path.getsize(out))
