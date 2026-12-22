# Sokak eşyaları (fener direği, bank, çöp kutusu) ve uyuyan sarman kedi: Blender ile koddan; yardımcılar esnaf-blender.py'den.
# Çalıştırma: blend/bin/python araclar/sokak-blender.py [cikti-klasoru]
# Kedi +X'e bakar; düğümler: govde, kafa (boyun ekseni), kuyruk, goz-kapali, goz-acik. Bank -Y'ye (glTF +Z) bakar.
import bpy, math, os, sys, importlib.util
HERE = os.path.dirname(os.path.abspath(__file__))
OUT = next((a for a in sys.argv[1:] if not a.startswith('--')), os.path.join(HERE, '..', 'modeller'))
sp = importlib.util.spec_from_file_location('esnaf', os.path.join(HERE, 'esnaf-blender.py')); E = importlib.util.module_from_spec(sp); sp.loader.exec_module(E)
mat, empty, sphere, tube, box, blob = E.mat, E.empty, E.sphere, E.tube, E.box, E.blob

def yeni(): bpy.ops.wm.read_factory_settings(use_empty=True); E.MATS.clear()
def yaz(ad):
    # aynı düğümün parçalarını tek ağda birleştir (telefonda az çizim çağrısı)
    bpy.context.view_layer.update(); gr = {}
    for o in bpy.data.objects:
        if o.type == 'MESH': gr.setdefault(o.parent.name, []).append(o)
    for ad2, l in gr.items():
        bpy.ops.object.select_all(action='DESELECT')
        for o in l: o.select_set(True)
        bpy.context.view_layer.objects.active = l[0]; bpy.ops.object.convert(target='MESH'); bpy.ops.object.join(); l[0].name = ad2 + '-ag'
    bpy.context.view_layer.update(); bpy.ops.object.select_all(action='SELECT')
    f = os.path.abspath(os.path.join(OUT, ad + '-ham.glb'))
    bpy.ops.export_scene.gltf(filepath=f, export_format='GLB', export_apply=True, export_yup=True, export_materials='EXPORT', export_normals=True, export_texcoords=False)
    print('yazıldı', f, os.path.getsize(f))

def direk():   # döküm demir sokak feneri
    yeni(); r = empty('direk', (0, 0, 0)); D, P, C = mat('demir', '#23493f', .5, .25), mat('pirinc', '#c79a3e', .35, .5), mat('cam', '#ffe9b0', .3)
    tube('taban', (0, 0, 0), (0, 0, .1), .17, .15, D, r, seg=8, rings=1); tube('kaide', (0, 0, .1), (0, 0, .42), .12, .075, D, r, seg=8, rings=3)
    tube('bilezik1', (0, 0, .42), (0, 0, .47), .095, .095, P, r, seg=14, rings=1)
    tube('govde', (0, 0, .47), (0, 0, 2.02), .055, .038, D, r, seg=12, rings=2)
    tube('bilezik2', (0, 0, 1.32), (0, 0, 1.36), .065, .065, P, r, seg=14, rings=1); tube('bilezik3', (0, 0, 2.0), (0, 0, 2.05), .07, .07, P, r, seg=14, rings=1)
    for s in (-1, 1):   # merdiven kolu
        tube('kol%d' % s, (0, 0, 1.92), (s * .2, 0, 1.92), .014, .014, D, r, seg=8, rings=1); sphere('kolu%d' % s, (s * .21, 0, 1.92), (.028, .028, .028), P, r, seg=10, rings=6)
    tube('yuva', (0, 0, 2.05), (0, 0, 2.14), .05, .11, D, r, seg=6, rings=1); tube('cam', (0, 0, 2.15), (0, 0, 2.46), .1, .155, C, r, seg=6, rings=1)
    for k in range(6):
        a = math.pi / 3 * k; c, s = math.cos(a), math.sin(a); tube('cita%d' % k, (.108 * c, .108 * s, 2.13), (.165 * c, .165 * s, 2.47), .011, .011, D, r, seg=6, rings=1)
    tube('sapka', (0, 0, 2.47), (0, 0, 2.62), .2, .05, D, r, seg=6, rings=1); sphere('tepe', (0, 0, 2.67), (.035, .035, .045), P, r, seg=10, rings=6); yaz('sokak-direk')

def bank():
    yeni(); r = empty('bank', (0, 0, 0)); A, A2, D = mat('ahsap', '#b06a35', .75), mat('ahsap2', '#9a5a2c', .75), mat('demir', '#23493f', .5, .25)
    for k in range(4): box('ot%d' % k, (0, -.2 + k * .115, .43), (1.16, .095, .04), A if k % 2 else A2, r)
    for k in range(3): box('sirt%d' % k, (0, .235 + k * .025, .55 + k * .125), (1.16, .035, .1), A2 if k % 2 else A, r, rot=(-.2, 0, 0))
    for s in (-1, 1):
        x = s * .46
        for i, (a, b) in enumerate([((x, -.2, .4), (x, -.24, .02)), ((x, .18, .4), (x, .27, .02)), ((x, -.22, .39), (x, .2, .39)), ((x, .19, .4), (x, .32, .88)), ((x, -.22, .4), (x, -.22, .6)), ((x, -.24, .6), (x, .24, .62))]):
            tube('d%d%d' % (s, i), a, b, .024, .024, D, r, seg=8, rings=1)
        for y in (-.24, .27): sphere('ayak%d%d' % (s, int(y * 100)), (x, y, .02), (.045, .045, .02), D, r, seg=10, rings=5)
    yaz('sokak-bank')

def cop():
    yeni(); r = empty('cop', (0, 0, 0)); Y, K, S = mat('yesil', '#2f7d4f', .55), mat('koyu', '#1f4f35', .55), mat('delik', '#101512', .9)
    tube('govde', (0, 0, .06), (0, 0, .6), .17, .21, Y, r, seg=20, rings=2); tube('alt', (0, 0, 0), (0, 0, .07), .16, .175, K, r, seg=20, rings=1)
    for k in range(10):
        a = math.pi / 5 * k; c, s = math.cos(a), math.sin(a); tube('n%d' % k, (.176 * c, .176 * s, .1), (.21 * c, .21 * s, .56), .012, .012, K, r, seg=6, rings=1)
    tube('kusak', (0, 0, .58), (0, 0, .64), .225, .225, K, r, seg=20, rings=1); sphere('kapak', (0, 0, .64), (.215, .215, .13), Y, r, seg=20, rings=10)
    sphere('agiz', (0, -.165, .7), (.1, .06, .035), S, r, seg=14, rings=8); sphere('tutma', (0, 0, .775), (.035, .035, .02), K, r, seg=10, rings=6); yaz('sokak-cop')

def kedi():   # kıvrılmış, uyuyan sarman
    yeni(); r = empty('kedi', (0, 0, 0)); T, K, B = mat('sarman', '#ee9440', .85), mat('cizgi', '#b95e1e', .85), mat('beyaz', '#fff3e0', .85)
    P, G, Y, I = mat('pembe', '#e8788f', .5), mat('goz', '#1b1512', .3), mat('yesil', '#8fce4a', .3), mat('biyik', '#fffaf0', .6)
    g = empty('govde', (0, 0, 0), r)
    blob('gvd', [((-.08, 0, .13), .135, (1.25, 1.05, .95)), ((.06, 0, .125), .115, (1.2, 1, 1)), ((-.12, .1, .07), .075, (1.2, .8, .9)), ((-.12, -.1, .07), .075, (1.2, .8, .9))], T, g, res=.011, ratio=.3)
    for k, (x, h, w) in enumerate([(-.17, .238, .085), (-.09, .262, .1), (-.01, .252, .095)]):   # sırt çizgileri: gövdeye yapışık yay
        blob('cz%d' % k, [((x, w * 1.05 * math.sin(a), .1 + (h - .1) * math.cos(a) - .004), .017, (1, 1, 1)) for a in [-1.05 + .15 * i for i in range(15)]], K, g, res=.008, ratio=.3)
    for s in (-1, 1): sphere('pati%d' % s, (.21, s * .065, .03), (.06, .035, .03), B, g)
    k = empty('kafa', (.15, 0, .16), g)
    blob('kf', [((.2, 0, .19), .108, (.95, 1.08, .92)), ((.25, .045, .16), .05, (1, 1, .85)), ((.25, -.045, .16), .05, (1, 1, .85))], T, k, res=.009, ratio=.35)
    for s in (-1, 1):
        tube('kl%d' % s, (.18, s * .068, .255), (.17, s * .088, .355), .046, .006, T, k, seg=10, rings=2); tube('ki%d' % s, (.2, s * .069, .265), (.188, s * .085, .335), .027, .004, P, k, seg=8, rings=1)
        sphere('yan%d' % s, (.292, s * .027, .15), (.026, .032, .025), B, k)
        for j in (-1, 1): tube('by%d%d' % (s, j), (.3, s * .045, .152 + j * .008), (.285, s * .165, .155 + j * .03), .0035, .002, I, k, seg=5, rings=1)
    for j in (-1, 0, 1): sphere('al%d' % j, (.262 - abs(j) * .004, j * .03, .272), (.028, .008, .022), K, k, seg=10, rings=6, rot=(0, .6, 0))
    sphere('burun', (.316, 0, .172), (.01, .015, .01), P, k, seg=10, rings=6)
    kp, ac = empty('goz-kapali', (.29, 0, .2), k), empty('goz-acik', (.29, 0, .2), k)
    for s in (-1, 1):
        for i in range(6):   # kapalı göz: aşağı yay
            f = lambda t: (.297 - .012 * abs(t), s * .052 + .024 * t, .2 - .012 * (1 - t * t))
            tube('kp%d%d' % (s, i), f(-1 + i / 3), f(-1 + (i + 1) / 3), .005, .005, G, kp, seg=6, rings=1)
        sphere('ga%d' % s, (.287, s * .052, .205), (.018, .03, .032), Y, ac, seg=14, rings=8); sphere('gb%d' % s, (.301, s * .052, .205), (.007, .011, .026), G, ac, seg=10, rings=6)
    q = empty('kuyruk', (-.2, .06, .05), g)
    ys = [(-.2, .06), (-.24, .13), (-.17, .19), (-.06, .205), (.05, .19), (.14, .155)]
    pts = [((ys[j][0] + (ys[j + 1][0] - ys[j][0]) * u / 4, ys[j][1] + (ys[j + 1][1] - ys[j][1]) * u / 4, .042), .036, (1, 1, 1)) for j in range(5) for u in range(4)]
    blob('kyr', pts, T, q, res=.009, ratio=.3); sphere('kuc', (.15, .15, .042), (.042, .036, .036), B, q)
    yaz('engel-kedi')
direk(); bank(); cop(); kedi()
