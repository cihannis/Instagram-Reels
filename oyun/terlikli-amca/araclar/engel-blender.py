# Engel modelleri (güvercin, plastik top, kova + paspas): Blender ile koddan; yardımcılar esnaf-blender.py'den.
# Çalıştırma: blend/bin/python araclar/engel-blender.py [cikti-klasoru]
# Güvercin +X'e bakar; düğümler: govde, kafa (boyun ekseni), kanat-l / kanat-r (omuz ekseni, kanat dışa açık).
import bpy, bmesh, math, os, sys, importlib.util
from mathutils import Vector
HERE = os.path.dirname(os.path.abspath(__file__))
OUT = next((a for a in sys.argv[1:] if not a.startswith('--')), os.path.join(HERE, '..', 'modeller'))
sp = importlib.util.spec_from_file_location('esnaf', os.path.join(HERE, 'esnaf-blender.py')); E = importlib.util.module_from_spec(sp); sp.loader.exec_module(E)
mat, empty, sphere, tube, box, blob, finish, link = E.mat, E.empty, E.sphere, E.tube, E.box, E.blob, E.finish, E.link

def yeni(): bpy.ops.wm.read_factory_settings(use_empty=True); E.MATS.clear()
def yaz(ad):
    bpy.context.view_layer.update(); bpy.ops.object.select_all(action='SELECT')
    f = os.path.abspath(os.path.join(OUT, ad + '-ham.glb'))
    bpy.ops.export_scene.gltf(filepath=f, export_format='GLB', export_apply=True, export_yup=True, export_materials='EXPORT', export_normals=True, export_texcoords=False)
    print('yazıldı', f, os.path.getsize(f))

def guvercin():
    yeni()
    GR, KO, YE, AC = mat('gri', '#8f9bb3', .8), mat('koyu', '#4a5268', .8), mat('boyun', '#3f9a7c', .35, .3), mat('acik', '#b9c3d6', .8)
    MO, TU, GO, BY = mat('mor', '#8a5a9c', .35, .3), mat('turuncu', '#e2694a', .6), mat('goz', '#1a1a1a', .2), mat('beyaz', '#f7f7f2', .4)
    root = empty('guvercin', (0, 0, 0)); bd = empty('govde', (0, 0, 0), root)
    blob('gvd', [((0, 0, .1), .075, (1.35, 1, .98)), ((.055, 0, .115), .062, (1, 1.02, 1.05)), ((-.09, 0, .1), .045, (1.4, .9, .7))], GR, bd, res=.008, ratio=.3)
    blob('kuyruk', [((-.15, 0, .098), .03, (1.7, 1.2, .35)), ((-.19, 0, .094), .032, (1.3, 1.45, .28))], KO, bd, res=.006, ratio=.3)
    sphere('karin', (.03, 0, .075), (.07, .058, .05), AC, bd)
    hd = empty('kafa', (.075, 0, .145), bd)
    blob('boyun', [((.078, 0, .14), .044, (1, 1, 1.1)), ((.088, 0, .17), .034, (1, 1, 1))], YE, hd, res=.006, ratio=.35)
    sphere('yaka', (.09, 0, .128), (.036, .04, .016), MO, hd, rot=(0, -.4, 0))
    sphere('kf', (.1, 0, .212), (.042, .038, .038), GR, hd)
    tube('gaga', (.135, 0, .206), (.17, 0, .196), .012, .003, mat('gaga', '#3b3a3a', .5), hd, seg=8, rings=2)
    sphere('burun', (.139, 0, .214), (.011, .012, .007), BY, hd, seg=8, rings=5)
    for s in (-1, 1):
        sphere('ghal%d' % s, (.111, s * .033, .218), (.014, .007, .014), TU, hd, seg=10, rings=6)
        sphere('gz%d' % s, (.113, s * .038, .218), (.008, .005, .008), GO, hd, seg=8, rings=5)
        w = empty('kanat-l' if s > 0 else 'kanat-r', (.02, s * .055, .135), bd)
        blob('kn%d' % s, [((.02 - .028 * k, s * (.055 + .03 * k), .135), .045 - .003 * k, (1.35, .85, .22)) for k in range(5)], GR, w, res=.007, ratio=.3)
        for j in (0, 1):
            blob('bant%d%d' % (s, j), [((-.035 - j * .035 - .016 * k, s * (.055 + .035 * k), .137), .017, (.8, 1.2, .55)) for k in range(4)], KO, w, res=.006, ratio=.3)
        tube('bacak%d' % s, (0, s * .026, .05), (.004, s * .028, .006), .007, .006, TU, bd, seg=6, rings=1)
        for a in (-.5, 0, .5): tube('par%d%d' % (s, int(a * 10)), (.004, s * .028, .006), (.034, s * .028 + a * .035, .004), .005, .003, TU, bd, seg=5, rings=1)
    yaz('engel-guvercin')

def top():
    yeni()
    root = empty('top', (0, 0, 0)); me = bpy.data.meshes.new('top'); bm = bmesh.new()
    N, R = 48, 24
    bmesh.ops.create_uvsphere(bm, u_segments=N, v_segments=R, radius=1)
    for v in bm.verts:   # dilim dikişleri içe çökük
        a = (math.atan2(v.co.y, v.co.x) / (2 * math.pi) * 8) % 1; d = min(a, 1 - a); h = math.hypot(v.co.x, v.co.y)
        k = 1 - .035 * max(0, 1 - d / .06) * min(1, h * 1.4)
        v.co *= .13 * k
    o = link(bpy.data.objects.new('top-ag', me)); cols = [mat('kirmizi', '#e23a3f', .32), mat('beyaz', '#fbf7ee', .32), mat('mavi', '#2b6fd6', .32), mat('beyaz', '#fbf7ee', .32)]
    for m in (cols[0], cols[1], cols[2]): me.materials.append(m)
    for f in bm.faces:
        c = f.calc_center_median(); i = int(math.floor((math.atan2(c.y, c.x) / (2 * math.pi) % 1) * 8)) % 4
        f.material_index = 1 if abs(c.z) > .118 or i % 2 else (0 if i == 0 else 2); f.smooth = True
    bm.to_mesh(me); bm.free(); o.parent = root
    yaz('engel-top')

def kova():
    yeni()
    root = empty('kova', (0, 0, 0)); K, KD, SA, IP, SU = mat('kova', '#e2552f', .45), mat('kova-koyu', '#a83a1e', .5), mat('sap', '#d9a45c', .7), mat('ip', '#f1ead8', .95), mat('su', '#8ec6dd', .1)
    tube('govde', (0, 0, .0), (0, 0, .24), .095, .13, K, root, seg=24, rings=3)
    tube('agiz', (0, 0, .23), (0, 0, .255), .137, .137, KD, root, seg=24, rings=1, cap_ends=False)
    sphere('su', (0, 0, .25), (.127, .127, .01), SU, root, seg=20, rings=5)
    for k in range(12):   # kulp
        a, b = math.pi * k / 12, math.pi * (k + 1) / 12
        tube('kulp%d' % k, (.13 * math.cos(a), -.03 - .09 * math.sin(a), .24 + .02 * math.sin(a)), (.13 * math.cos(b), -.03 - .09 * math.sin(b), .24 + .02 * math.sin(b)), .007, .007, mat('tel', '#8d949c', .3, .6), root, seg=6, rings=1)
    tube('sap', (.03, 0, .3), (.2, .06, 1.02), .013, .013, SA, root, seg=8, rings=1)
    sphere('basl', (.03, 0, .29), (.045, .045, .025), KD, root)
    for k in range(14):
        a = k * 2.399; r = .02 + .055 * ((k * .618) % 1)
        tube('ip%d' % k, (.03 + r * .4 * math.cos(a), r * .4 * math.sin(a), .285), (.03 + r * 1.2 * math.cos(a), r * 1.2 * math.sin(a), .2), .014, .012, IP, root, seg=6, rings=2, bulge=.2)
    yaz('engel-kova')
guvercin(); top(); kova()
