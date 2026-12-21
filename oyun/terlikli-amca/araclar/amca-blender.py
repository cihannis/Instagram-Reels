# Terlikli Amca karakteri: Blender (ücretsiz, açık kaynak) ile koddan modellenir, GLB olarak dışa aktarılır.
# Çalıştırma:  python -m venv blend && blend/bin/pip install bpy && blend/bin/python araclar/amca-blender.py [cikti.glb] [onizleme.png]
# Karakter -Y yönüne bakar (glTF'de +Z), ayakları z=0'da. Eklem düğümleri: torso (kalça), head (boyun),
# arm-left (+x omuz), arm-right (-x omuz); el uçları hand-left/hand-right, göz/ağız yerleri eye-left/eye-right/mouth.
# Bacak parçaları ayrı: leg-thigh, leg-shin (dikey, ortalanmış), slipper (ayak bileği merkezli, +x ileri).
import bpy, bmesh, math, sys, os
from mathutils import Vector, Matrix

OUT = sys.argv[-2] if len(sys.argv) > 2 and sys.argv[-2].endswith('.glb') else os.path.join(os.path.dirname(__file__), '..', 'modeller', 'amca.glb')
PREVIEW = sys.argv[-1] if sys.argv[-1].endswith('.png') else None

bpy.ops.wm.read_factory_settings(use_empty=True)
scn = bpy.context.scene

# ---------- malzemeler ----------
MATS = {}
def mat(name, color, rough=0.75):
    if name in MATS: return MATS[name]
    m = bpy.data.materials.new(name); m.use_nodes = True
    b = m.node_tree.nodes['Principled BSDF']
    c = tuple(int(color[i:i + 2], 16) / 255 for i in (1, 3, 5))
    lin = tuple(x / 12.92 if x <= 0.04045 else ((x + 0.055) / 1.055) ** 2.4 for x in c)
    b.inputs['Base Color'].default_value = (*lin, 1); b.inputs['Roughness'].default_value = rough
    MATS[name] = m; return m

SKIN = mat('ten', '#dc9367', 0.6)
NOSE = mat('burun', '#e2896a', 0.55)
LIP = mat('dudak', '#b8655a', 0.6)
HAIR = mat('kir-sac', '#d8d4cc', 0.9)
SHIRT = mat('gomlek', '#f2efe6', 0.8)
VEST = mat('yelek', '#6b4a32', 0.95)
VEST_D = mat('yelek-kenar', '#4f3524', 0.95)
BTN = mat('dugme', '#2a2018', 0.4)
CAP = mat('kasket', '#5c5853', 0.95)
CAP_D = mat('kasket-koyu', '#45423e', 0.95)
PANT = mat('pantolon', '#6f6455', 0.9)
BELT = mat('kemer', '#2e2119', 0.5)
BUCKLE = mat('toka', '#c9a55a', 0.35)
SOCK = mat('corap', '#e3d9c4', 0.95)
SOLE = mat('taban', '#3a2416', 0.7)
LEATHER = mat('deri', '#8a4f26', 0.55)

# ---------- yardımcılar ----------
def link(o):
    scn.collection.objects.link(o); return o

def empty(name, loc, parent=None):
    e = bpy.data.objects.new(name, None); link(e)
    e.empty_display_size = 0.03
    if parent: e.parent = parent
    e.location = loc
    bpy.context.view_layer.update()
    return e

def finish(o, m, parent, sub=1, smooth=True):
    o.data.materials.clear(); o.data.materials.append(m)
    if smooth:
        for p in o.data.polygons: p.use_smooth = True
    if sub:
        md = o.modifiers.new('sub', 'SUBSURF'); md.levels = sub; md.render_levels = sub
    if parent:
        wm = o.matrix_world.copy(); o.parent = parent; o.matrix_world = wm
    return o

def sphere(name, loc, scale, m, parent=None, seg=14, rings=8, rot=(0, 0, 0), sub=0):
    me = bpy.data.meshes.new(name); bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=seg, v_segments=rings, radius=1)
    bmesh.ops.scale(bm, vec=scale, verts=bm.verts)
    bmesh.ops.rotate(bm, cent=(0, 0, 0), matrix=Matrix.Rotation(rot[0], 3, 'X') @ Matrix.Rotation(rot[1], 3, 'Y') @ Matrix.Rotation(rot[2], 3, 'Z'), verts=bm.verts)
    bm.to_mesh(me); bm.free()
    o = link(bpy.data.objects.new(name, me)); o.matrix_world = Matrix.Translation(loc)
    return finish(o, m, parent, sub)

def tube(name, a, b, r1, r2, m, parent=None, seg=16, rings=6, sub=1, cap_ends=True, bulge=0.0):
    """a'dan b'ye konik boru (uçları yuvarlak)"""
    a, b = Vector(a), Vector(b); d = b - a; L = d.length
    me = bpy.data.meshes.new(name); bm = bmesh.new()
    rows = []
    for i in range(rings + 1):
        t = i / rings; r = r1 + (r2 - r1) * t; r *= 1 + bulge * math.sin(t * math.pi)
        row = [bm.verts.new((r * math.cos(2 * math.pi * k / seg), r * math.sin(2 * math.pi * k / seg), L * t)) for k in range(seg)]
        rows.append(row)
    for i in range(rings):
        for k in range(seg):
            bm.faces.new((rows[i][k], rows[i][(k + 1) % seg], rows[i + 1][(k + 1) % seg], rows[i + 1][k]))
    if cap_ends:
        for row, z, r, sgn in ((rows[0], 0, r1, -1), (rows[-1], L, r2, 1)):
            c = bm.verts.new((0, 0, z + sgn * r * 0.5))
            for k in range(seg): bm.faces.new((row[k], row[(k + 1) % seg], c) if sgn > 0 else (row[(k + 1) % seg], row[k], c))
    bm.to_mesh(me); bm.free()
    o = link(bpy.data.objects.new(name, me))
    o.matrix_world = Matrix.Translation(a) @ d.to_track_quat('Z', 'Y').to_matrix().to_4x4()
    return finish(o, m, parent, sub)

def blob(name, balls, m, parent=None, res=0.012, sub=0, cut=None, smooth_it=6, ratio=0.3, cut_planes=None):
    """kaynaşmış organik şekil: elipsoid kürelerin birleşimi voksel ağla tek yüzeye çevrilir.
    balls: (merkez, yarıçap, (sx,sy,sz)) ya da (merkez, yarıçap, ölçek, (rx,ry,rz))"""
    bm = bmesh.new()
    for bl in balls:
        loc, r, sc = bl[0], bl[1], bl[2]; rot = bl[3] if len(bl) > 3 else (0, 0, 0)
        tmp = bmesh.new(); bmesh.ops.create_uvsphere(tmp, u_segments=24, v_segments=14, radius=r)
        bmesh.ops.scale(tmp, vec=sc, verts=tmp.verts)
        bmesh.ops.rotate(tmp, cent=(0, 0, 0), matrix=Matrix.Rotation(rot[0], 3, 'X') @ Matrix.Rotation(rot[1], 3, 'Y') @ Matrix.Rotation(rot[2], 3, 'Z'), verts=tmp.verts)
        bmesh.ops.translate(tmp, vec=loc, verts=tmp.verts)
        me_t = bpy.data.meshes.new('t'); tmp.to_mesh(me_t); tmp.free(); bm.from_mesh(me_t); bpy.data.meshes.remove(me_t)
    me = bpy.data.meshes.new(name + '-src'); bm.to_mesh(me); bm.free()
    o = link(bpy.data.objects.new(name + '-src', me))
    rm = o.modifiers.new('rm', 'REMESH'); rm.mode = 'VOXEL'; rm.voxel_size = res
    sm = o.modifiers.new('sm', 'SMOOTH'); sm.factor = 0.6; sm.iterations = smooth_it
    dc = o.modifiers.new('dc', 'DECIMATE'); dc.ratio = ratio
    bpy.context.view_layer.update()
    me2 = bpy.data.meshes.new_from_object(o.evaluated_get(bpy.context.evaluated_depsgraph_get()))
    bpy.data.objects.remove(o); bpy.data.meshes.remove(me)
    if cut:   # yüz silme (yelek önü gibi): önce kesim düzlemleriyle böl, kenarlar düz olsun
        bm = bmesh.new(); bm.from_mesh(me2)
        for co, no in (cut_planes or []):
            g = bm.verts[:] + bm.edges[:] + bm.faces[:]
            bmesh.ops.bisect_plane(bm, geom=g, plane_co=co, plane_no=no)
        bmesh.ops.delete(bm, geom=[f for f in bm.faces if cut(f.calc_center_median())], context='FACES')
        bm.to_mesh(me2); bm.free()
    me2.name = name
    o = link(bpy.data.objects.new(name, me2))
    return finish(o, m, parent, sub)

# ---------- iskelet düğümleri ----------
HIP = 0.9
root = empty('amca', (0, 0, 0))
torso = empty('torso', (0, 0, HIP), root)
NECK = 1.37
head = empty('head', (0, 0, NECK - HIP), torso)
SH = (0.215, 0.0, 1.27)
armL = empty('arm-left', (SH[0], SH[1], SH[2] - HIP), torso)
armR = empty('arm-right', (-SH[0], SH[1], SH[2] - HIP), torso)
bpy.context.view_layer.update()
W = lambda o, p: (o.matrix_world @ Vector(p))   # yerelden dünyaya

# ---------- gövde: gömlek + göbek ----------
torso_balls = [
    ((0, 0, 1.17), 0.2, (1.15, 0.85, 1.05)),     # göğüs
    ((0, -0.045, 1.03), 0.19, (1.05, 1.0, 0.95)),  # göbek
    ((0, 0, 0.96), 0.17, (1.15, 0.85, 0.7)),     # bel
    ((0, 0, 1.3), 0.11, (1.6, 0.85, 0.5)),       # omuz hattı
]
blob('shirt', torso_balls, SHIRT, torso, ratio=0.12)
# yelek: aynı şekil biraz büyük, önü V açık
vest_balls = [(l, r * 1.06, s) for l, r, s in torso_balls]
VK, VA = 0.42, 0.028
def vest_cut(c):
    if c.y < -0.04 and abs(c.x) < VA + max(0, c.z - 1.0) * VK: return True   # V yaka ve ön açıklık
    if c.z > 1.33: return True                       # boyun
    if c.z < 0.915: return True                      # etek
    if abs(c.x) > 0.2 and c.z > 1.2: return True     # kol oyuğu
    return False
nv = Vector((1, 0, -VK)).normalized()
vest_planes = [((VA, 0, 1.0), Vector((1, 0, -VK)).normalized()), ((-VA, 0, 1.0), Vector((1, 0, VK)).normalized()),
               ((0, 0, VA), (1, 0, 0)), ((0, 0, 0.915), (0, 0, 1)), ((0, 0, 1.33), (0, 0, 1)), ((0.2, 0, 0), (1, 0, 0)), ((-0.2, 0, 0), (1, 0, 0)), ((0, 0, 1.2), (0, 0, 1))]
blob('vest', vest_balls, VEST, torso, cut=vest_cut, cut_planes=vest_planes, smooth_it=8, ratio=0.2)
# yelek düğmeleri (sol kenarda)
for k, z in enumerate((1.13, 1.05, 0.98)):
    x = 0.03 + max(0, z - 1.0) * 0.42 + 0.012
    sphere('vest-btn%d' % k, (x, -0.215 + (z - 1.05) ** 2 * 0.6, z), (0.013, 0.008, 0.013), BTN, torso)
# gömlek yakası
for s in (-1, 1):
    sphere('collar%d' % (s > 0), (s * 0.045, -0.085, 1.355), (0.055, 0.03, 0.022), SHIRT, torso, rot=(0.5, 0, s * 0.5))
# gömlek düğmeleri
for k, z in enumerate((1.25, 1.17, 1.09)):
    sphere('shirt-btn%d' % k, (0, -0.2 - max(0, 1.17 - z) * 0.3 + max(0, z - 1.2) * 0.4, z), (0.009, 0.006, 0.009), mat('sedef', '#d8d2c4', 0.3), torso)
# kemer + pantolon belden yukarısı
tube('pant-top', (0, 0, 0.84), (0, 0, 0.94), 0.175, 0.18, PANT, torso, seg=24, rings=2, sub=1)
bt = tube('belt', (0, 0, 0.915), (0, 0, 0.95), 0.187, 0.19, BELT, torso, seg=28, rings=1, sub=1, cap_ends=False)
sphere('buckle', (0, -0.192, 0.932), (0.03, 0.01, 0.022), BUCKLE, torso)
# boyun
tube('neck', (0, 0, 1.3), (0, -0.01, 1.42), 0.065, 0.062, SKIN, torso, seg=14, rings=2)

# ---------- kafa ----------
head_balls = [
    ((0, 0.005, 1.56), 0.165, (1.0, 1.0, 1.1)),     # kafatası
    ((0, -0.025, 1.47), 0.15, (1.12, 0.92, 0.75)),  # yanaklar / gıdı
    ((0, -0.06, 1.43), 0.08, (1.0, 1.0, 0.8)),      # çene
]
blob('head-mesh', head_balls, SKIN, head)
sphere('nose', (0, -0.178, 1.505), (0.045, 0.046, 0.05), NOSE, head, sub=1)
for s in (-1, 1):
    sphere('nostril%d' % (s > 0), (s * 0.02, -0.19, 1.478), (0.014, 0.01, 0.01), mat('burun-ici', '#7a3d32', 0.8), head)
    sphere('ear%d' % (s > 0), (s * 0.168, 0.0, 1.53), (0.022, 0.038, 0.052), SKIN, head, rot=(0, 0, s * -0.3), sub=1)
# pala bıyık: ortası kalın, uçları aşağı sarkık
mus = []
for i in range(-6, 7):
    t = i / 6; at = abs(t)
    mus.append(((0.105 * t, -0.168 + 0.045 * at ** 1.6, 1.462 - 0.045 * at ** 2.2), 0.036 * (1 - 0.45 * at) + 0.008, (1, 0.8, 0.75)))
blob('mustache', mus, HAIR, head, res=0.006)
# gür kaşlar
for s in (-1, 1):
    blob('brow%d' % (s > 0), [((s * (0.03 + 0.022 * k), -0.158 + 0.004 * k, 1.615 + 0.006 * k - 0.004 * k * k), 0.022, (1.2, 0.8, 0.75)) for k in range(4)], HAIR, head, res=0.005)
# kır saç: kasket altında yanlar ve ense
hair = []
for k in range(15):
    a = math.radians(-120 + k * (240 / 14))
    hair.append(((0.155 * math.sin(a), 0.145 * math.cos(a) + 0.01, 1.575 - 0.03 * math.cos(a)), 0.034, (0.9, 1, 1.15)))
blob('hair', hair, HAIR, head, res=0.008, ratio=0.15)
# ağız (bıyık altında hafif dudak)
sphere('lip', (0, -0.165, 1.425), (0.035, 0.012, 0.009), LIP, head)

# kasket: yuvarlak yassı tepe öne uzar, siperlik
CAP_Z = 1.68
capg = sphere('cap-crown', (0, -0.025, CAP_Z), (0.188, 0.205, 0.075), CAP, head, seg=22, rings=10, rot=(-0.12, 0, 0), sub=1)
tube('cap-band', (0, 0.005, CAP_Z - 0.065), (0, -0.003, CAP_Z - 0.01), 0.172, 0.178, CAP_D, head, seg=28, rings=1, sub=1, cap_ends=False)
sphere('cap-brim', (0, -0.175, CAP_Z - 0.052), (0.15, 0.095, 0.014), CAP_D, head, seg=18, rings=8, rot=(0.22, 0, 0), sub=1)
sphere('cap-button', (0, -0.04, CAP_Z + 0.07), (0.018, 0.018, 0.01), CAP_D, head)

# göz ve ağız yerleri (oyun burada canlı göz çizer)
empty('eye-left', Vector((0.062, -0.158, 1.565)) - Vector((0, 0, NECK)), head)
empty('eye-right', Vector((-0.062, -0.158, 1.565)) - Vector((0, 0, NECK)), head)
empty('mouth', Vector((0, -0.175, 1.42)) - Vector((0, 0, NECK)), head)

# ---------- kollar (T duruşu, ±x) ----------
for arm, s in ((armL, 1), (armR, -1)):
    o = Vector((s * SH[0], SH[1], SH[2]))
    tube('sleeve%d' % (s > 0), o + Vector((s * -0.02, 0, 0)), o + Vector((s * 0.29, 0, 0)), 0.068, 0.058, SHIRT, arm, bulge=0.08)
    tube('cuff%d' % (s > 0), o + Vector((s * 0.27, 0, 0)), o + Vector((s * 0.315, 0, 0)), 0.062, 0.062, SHIRT, arm, rings=1)
    tube('wrist%d' % (s > 0), o + Vector((s * 0.3, 0, 0)), o + Vector((s * 0.36, 0, 0)), 0.04, 0.042, SKIN, arm, rings=2)
    hc = o + Vector((s * 0.41, -0.005, 0))
    sphere('palm%d' % (s > 0), hc, (0.06, 0.042, 0.055), SKIN, arm, sub=1)
    sphere('fingers%d' % (s > 0), hc + Vector((s * 0.045, 0, -0.012)), (0.04, 0.038, 0.045), SKIN, arm, sub=1)
    sphere('thumb%d' % (s > 0), hc + Vector((s * 0.005, -0.048, 0.01)), (0.028, 0.02, 0.02), SKIN, arm, rot=(0, 0, s * 0.6), sub=1)
    empty('hand-left' if s > 0 else 'hand-right', Vector((s * 0.42, 0, 0)), arm)

# ---------- bacak parçaları (oyunun kendi bacak hareketi bunları uzatır) ----------
LEG_L = 0.49
legs = empty('legs', (3, 0, 0))   # ayrı grup
tube('leg-thigh', (3, 0, -LEG_L / 2), (3, 0, LEG_L / 2), 0.098, 0.112, PANT, legs, seg=18, rings=4, bulge=0.04)
tube('leg-shin', (3.4, 0, -LEG_L / 2), (3.4, 0, LEG_L / 2), 0.104, 0.096, PANT, legs, seg=18, rings=4, bulge=0.03)
tube('leg-hem', (3.4, 0, -LEG_L / 2 - 0.02), (3.4, 0, -LEG_L / 2 + 0.035), 0.108, 0.106, mat('pantolon-paca', '#62584a', 0.9), legs, seg=18, rings=1)
# terlik: ayak bileği (0,0,0), +x ileri
sl = empty('slipper', (0.8, 0, 0), legs)   # ebeveyne göre (dünyada 3.8)
def SL(p): return Vector((3.8 + p[0], p[1], p[2]))
tube('sock', SL((0, 0, -0.04)), SL((0, 0, 0.09)), 0.068, 0.072, SOCK, sl, rings=2)
sphere('foot', SL((0.05, 0, -0.05)), (0.115, 0.06, 0.04), SOCK, sl, sub=1)
sphere('sole', SL((0.07, 0, -0.088)), (0.17, 0.085, 0.02), SOLE, sl, seg=18, rings=6, sub=1)
# deri yüz: ayağın önünü saran geniş bant (klasik kösele terlik)
sphere('strap', SL((0.11, 0, -0.06)), (0.085, 0.078, 0.052), LEATHER, sl, seg=18, rings=10, sub=1)
tube('strap-edge', SL((0.045, -0.079, -0.06)), SL((0.045, 0.079, -0.06)), 0.014, 0.014, mat('deri-koyu', '#6a3a1a', 0.55), sl, seg=10, rings=4)

head.scale = (1.22, 1.22, 1.22)
bpy.context.view_layer.update()

# ---------- dışa aktar ----------
for o in scn.objects: o.select_set(True)
bpy.ops.export_scene.gltf(filepath=os.path.abspath(OUT), export_format='GLB', export_apply=True, export_yup=True,
                          export_materials='EXPORT', export_normals=True, export_texcoords=False)
print('yazıldı', os.path.abspath(OUT), os.path.getsize(OUT))

# ---------- önizleme ----------
if PREVIEW:
    # önizleme için bacak parçalarının kopyalarını ayakta duruşa yerleştir
    def place(names, src, dst, rotz=0.0, sz=1.0):
        for n in names:
            o = scn.objects[n]; c = o.copy(); c.data = o.data; c.parent = None; link(c)
            c.matrix_world = Matrix.Translation(dst) @ Matrix.Rotation(rotz, 4, 'Z') @ Matrix.Diagonal((1, 1, sz, 1)) @ Matrix.Translation(-Vector(src)) @ o.matrix_world
    for s_ in (-1, 1):
        place(['leg-thigh'], (3, 0, 0), (s_ * 0.1, 0, 0.7), sz=0.82)
        place(['leg-shin', 'leg-hem'], (3.4, 0, 0), (s_ * 0.1, 0, 0.32), sz=0.82)
        place(['sock', 'foot', 'sole', 'strap', 'strap-edge'], (3.8, 0, 0), (s_ * 0.1, -0.02, 0.1), rotz=-math.pi / 2)
    legs.location = (30, 0, 0)
    # önizleme gözleri (oyunda gözleri oyun çizer)
    for s_ in (-1, 1):
        e = scn.objects['eye-left' if s_ > 0 else 'eye-right'].matrix_world.translation
        sphere('pv-eye', e + Vector((0, -0.004, 0)), (0.026, 0.012, 0.03), mat('pv-beyaz', '#fbfbf6', 0.3))
        sphere('pv-pupil', e + Vector((0, -0.014, 0)), (0.015, 0.008, 0.017), mat('pv-siyah', '#1c1714', 0.3))
    scn.render.engine = 'CYCLES'; scn.cycles.samples = 48; scn.cycles.device = 'CPU'
    scn.render.resolution_x, scn.render.resolution_y = 700, 900
    w = bpy.data.worlds.new('w'); scn.world = w; w.use_nodes = True
    w.node_tree.nodes['Background'].inputs[0].default_value = (0.82, 0.88, 0.95, 1); w.node_tree.nodes['Background'].inputs[1].default_value = 0.9
    sun = bpy.data.objects.new('sun', bpy.data.lights.new('sun', 'SUN')); link(sun); sun.data.energy = 3.5
    sun.rotation_euler = (math.radians(50), math.radians(10), math.radians(-35))
    cam = bpy.data.objects.new('cam', bpy.data.cameras.new('cam')); link(cam); scn.camera = cam
    cam.data.lens = 60
    for k, (loc, rz) in enumerate((((1.45, -4.1, 1.0), 19), ((-0.0, -4.3, 1.0), 0))):
        cam.location = loc; cam.rotation_euler = (math.radians(90), 0, math.radians(rz))
        scn.render.filepath = os.path.abspath(PREVIEW.replace('.png', '-%d.png' % k))
        bpy.ops.render.render(write_still=True)
    print('önizleme', PREVIEW)
