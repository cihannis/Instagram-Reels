# Esnaf karakterleri: amca ile aynı tarzda Blender (ücretsiz, açık kaynak) ile koddan modellenir.
# Çalıştırma:  blend/bin/python araclar/esnaf-blender.py [cikti-klasoru] [--onizleme]
# Her esnaf ayrı GLB: modeller/esnaf-<ad>.glb. Karakter -Y yönüne bakar (glTF'de +Z), ayakları z=0'da.
# Düğümler: torso (kalça), head (boyun), arm-left/right (omuz, kol ±x), hand-left/right, eye-left/right, mouth,
# leg-left/right (kalça eklemi, bacak aşağı) ve onların altında knee-left/right (diz; oturunca bükülür).
import bpy, bmesh, math, sys, os
from mathutils import Vector, Matrix

ARGS = [a for a in sys.argv[1:] if not a.endswith('.py')]
PREVIEW = '--onizleme' in ARGS
OUTDIR = next((a for a in ARGS if not a.startswith('--')), os.path.join(os.path.dirname(__file__), '..', 'modeller'))

# ---------- karakter tanımları ----------
ESNAF = {
    'bakkal': dict(skin='#e0a27a', hair='bald', hairCol='#3a302a', side=True, mustache='kalin', musCol='#3a302a', brow='#3a302a',
                   shirt='#7fa7cf', outer='onluk', outerCol='#f4f4f0', pants='#4a4f5c', shoe='#2a211b', belly=1.25, glasses=True),
    'manav': dict(skin='#c98a5c', hair='kivircik', hairCol='#231a14', mustache='ince', musCol='#231a14', brow='#231a14',
                  shirt='#e9e2d2', outer='peştamal', outerCol='#2a9d4a', pants='#3d405b', shoe='#3b2614', belly=1.0),
    'simit': dict(skin='#dba07a', hair='kisa', hairCol='#4a3a2c', mustache='pala', musCol='#4a3a2c', brow='#4a3a2c',
                  shirt='#f4f4f0', outer='ceket', outerCol='#f7f7f2', pants='#5b5f6b', shoe='#2a211b', belly=1.05, hat='tabla'),
    'berber': dict(skin='#e3ad84', hair='yatik', hairCol='#141010', mustache='ince', musCol='#141010', brow='#141010',
                   shirt='#ffffff', outer='ceket', outerCol='#ffffff', pants='#2b2d36', shoe='#121212', belly=0.95),
    'kahve': dict(skin='#d99a72', hair='kisa', hairCol='#cfcac0', mustache='pala', musCol='#d8d4cc', brow='#d8d4cc',
                  shirt='#e8e1cf', outer='hirka', outerCol='#5a6b8a', pants='#5a5248', shoe='#3b2614', belly=1.15, hat='kasket', hatCol='#3f4a3a'),
    'kahve2': dict(skin='#d8956a', hair='bald', hairCol='#e6e2da', side=True, beard=True, mustache='pala', musCol='#ecebe6', brow='#ecebe6',
                   shirt='#d9cfb8', outer='yelek', outerCol='#6d597a', pants='#4a4440', shoe='#2a211b', belly=1.2),
    # kovalayan teyze: çiçekli yemeni, hırka, uzun etek; ayağında çorap (terliği elinde)
    'teyze': dict(skin='#e6ad88', hair=None, hairCol='#8a8078', brow='#6a5f58', musCol='#6a5f58', shirt='#f0e2c8', outer='hirka', outerCol='#b5476a',
                  pants='#e9dcc6', shoe='#f1ece0', belly=1.3, scarf='#58b8b0', skirt='#3f5f8f'),
}

MATS = {}
def mat(name, color, rough=0.75, metal=0.0):
    key = name
    if key in MATS: return MATS[key]
    m = bpy.data.materials.new(name); m.use_nodes = True
    b = m.node_tree.nodes['Principled BSDF']
    c = tuple(int(color[i:i + 2], 16) / 255 for i in (1, 3, 5))
    lin = tuple(x / 12.92 if x <= 0.04045 else ((x + 0.055) / 1.055) ** 2.4 for x in c)
    b.inputs['Base Color'].default_value = (*lin, 1); b.inputs['Roughness'].default_value = rough
    b.inputs['Metallic'].default_value = metal
    MATS[key] = m; return m

def link(o):
    bpy.context.scene.collection.objects.link(o); return o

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
    sub = 0   # esnaflar uzaktan görünür: alt bölme yok, dosya küçük kalsın
    if sub:
        md = o.modifiers.new('sub', 'SUBSURF'); md.levels = sub; md.render_levels = sub
    if parent:
        wm = o.matrix_world.copy(); o.parent = parent; o.matrix_world = wm
    return o

def sphere(name, loc, scale, m, parent=None, seg=16, rings=9, rot=(0, 0, 0), sub=0):
    me = bpy.data.meshes.new(name); bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=seg, v_segments=rings, radius=1)
    bmesh.ops.scale(bm, vec=scale, verts=bm.verts)
    bmesh.ops.rotate(bm, cent=(0, 0, 0), matrix=Matrix.Rotation(rot[0], 3, 'X') @ Matrix.Rotation(rot[1], 3, 'Y') @ Matrix.Rotation(rot[2], 3, 'Z'), verts=bm.verts)
    bm.to_mesh(me); bm.free()
    o = link(bpy.data.objects.new(name, me)); o.matrix_world = Matrix.Translation(loc)
    return finish(o, m, parent, sub)

def tube(name, a, b, r1, r2, m, parent=None, seg=12, rings=4, sub=1, cap_ends=True, bulge=0.0):
    a, b = Vector(a), Vector(b); d = b - a; L = d.length
    me = bpy.data.meshes.new(name); bm = bmesh.new()
    rows = []
    for i in range(rings + 1):
        t = i / rings; r = r1 + (r2 - r1) * t; r *= 1 + bulge * math.sin(t * math.pi)
        rows.append([bm.verts.new((r * math.cos(2 * math.pi * k / seg), r * math.sin(2 * math.pi * k / seg), L * t)) for k in range(seg)])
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

def box(name, loc, size, m, parent=None, rot=(0, 0, 0), sub=2):
    me = bpy.data.meshes.new(name); bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1)
    bmesh.ops.scale(bm, vec=size, verts=bm.verts)
    bmesh.ops.rotate(bm, cent=(0, 0, 0), matrix=Matrix.Rotation(rot[0], 3, 'X') @ Matrix.Rotation(rot[1], 3, 'Y') @ Matrix.Rotation(rot[2], 3, 'Z'), verts=bm.verts)
    bm.to_mesh(me); bm.free()
    o = link(bpy.data.objects.new(name, me)); o.matrix_world = Matrix.Translation(loc)
    finish(o, m, parent, 0, smooth=False)
    bv = o.modifiers.new('bv', 'BEVEL'); bv.width = min(size) * 0.45; bv.segments = 3
    return o

def blob(name, balls, m, parent=None, res=0.016, sub=0, cut=None, smooth_it=6, ratio=0.25, cut_planes=None):
    bm = bmesh.new()
    for bl in balls:
        loc, r, sc = bl[0], bl[1], bl[2]; rot = bl[3] if len(bl) > 3 else (0, 0, 0)
        tmp = bmesh.new(); bmesh.ops.create_uvsphere(tmp, u_segments=20, v_segments=12, radius=r)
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
    if cut:
        bm = bmesh.new(); bm.from_mesh(me2)
        for co, no in (cut_planes or []):
            g = bm.verts[:] + bm.edges[:] + bm.faces[:]
            bmesh.ops.bisect_plane(bm, geom=g, plane_co=co, plane_no=no)
        bmesh.ops.delete(bm, geom=[f for f in bm.faces if cut(f.calc_center_median())], context='FACES')
        bm.to_mesh(me2); bm.free()
    me2.name = name
    o = link(bpy.data.objects.new(name, me2))
    return finish(o, m, parent, sub)

def build(ad, P):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    MATS.clear()
    SKIN = mat('ten', P['skin'], 0.6)
    NOSE = mat('burun', P['skin'], 0.5)
    HAIR = mat('sac', P['hairCol'], 0.9)
    MUS = mat('biyik', P['musCol'], 0.9)
    BROW = mat('kas', P['brow'], 0.9)
    SHIRT = mat('gomlek', P['shirt'], 0.8)
    OUT = mat('ust', P['outerCol'], 0.85)
    PANT = mat('pantolon', P['pants'], 0.9)
    SHOE = mat('ayakkabi', P['shoe'], 0.45)
    belly = P.get('belly', 1.0)

    HIP, NECK = 0.9, 1.37
    root = empty('esnaf', (0, 0, 0))
    torso = empty('torso', (0, 0, HIP), root)
    head = empty('head', (0, 0, NECK - HIP), torso)
    SH = (0.215, 0.0, 1.27)
    armL = empty('arm-left', (SH[0], SH[1], SH[2] - HIP), torso)
    armR = empty('arm-right', (-SH[0], SH[1], SH[2] - HIP), torso)

    # gövde
    tb = [((0, 0, 1.17), 0.2, (1.15, 0.85, 1.05)), ((0, -0.04 * belly, 1.03), 0.19 * (0.85 + 0.15 * belly), (1.05, 0.95 + 0.1 * (belly - 1), 0.95)),
          ((0, 0, 0.96), 0.17, (1.15, 0.85, 0.7)), ((0, 0, 1.3), 0.11, (1.6, 0.85, 0.5))]
    outer = P.get('outer')
    blob('shirt', tb, SHIRT, torso, ratio=0.1)
    if outer in ('onluk', 'ceket'):   # kapalı önlük / beyaz ceket: biraz büyük, yakası V, eteği kalçayı örter
        ob = [(l, r * 1.06, s) for l, r, s in tb] + [((0, 0, 0.88), 0.18, (1.1, 0.92, 0.6))]
        VA, VK = 0.0, 0.5
        blob('coat', ob, OUT, torso, ratio=0.12,
             cut=lambda c: (c.y < -0.04 and c.z > 1.15 and abs(c.x) < (c.z - 1.15) * VK) or c.z > 1.335 or c.z < 0.8,
             cut_planes=[((0, 0, 1.15), Vector((1, 0, -VK)).normalized()), ((0, 0, 1.15), Vector((1, 0, VK)).normalized()), ((0, 0, 0.8), (0, 0, 1)), ((0, 0, 1.335), (0, 0, 1))])
        for k, z in enumerate((1.09, 1.0, 0.91)):
            sphere('btn%d' % k, (0, -0.2 - 0.015 * (belly - 1) * 8 * (1.1 - z), z), (0.012, 0.007, 0.012), mat('dugme', '#cfcac0', 0.3), torso)
        if outer == 'onluk':   # bakkal: göğüs cebi + kalem
            sphere('pocket', (0.1, -0.205, 1.17), (0.05, 0.008, 0.04), OUT, torso)
            tube('pen', (0.12, -0.215, 1.16), (0.12, -0.215, 1.23), 0.007, 0.007, mat('kalem', '#2f5d8a', 0.4), torso, seg=6, rings=1, sub=0)
    elif outer in ('yelek', 'hirka'):
        vb = [(l, r * 1.06, s) for l, r, s in tb]
        VK, VA = 0.42, 0.028 if outer == 'yelek' else 0.04
        def vcut(c):
            if c.y < -0.04 and abs(c.x) < VA + max(0, c.z - 1.0) * VK: return True
            if c.z > 1.33 or c.z < 0.915: return True
            if outer == 'yelek' and abs(c.x) > 0.2 and c.z > 1.2: return True
            return False
        blob('vest', vb, OUT, torso, cut=vcut, ratio=0.15,
             cut_planes=[((VA, 0, 1.0), Vector((1, 0, -VK)).normalized()), ((-VA, 0, 1.0), Vector((1, 0, VK)).normalized()), ((0, 0, 0.915), (0, 0, 1)), ((0, 0, 1.33), (0, 0, 1)), ((0.2, 0, 0), (1, 0, 0)), ((-0.2, 0, 0), (1, 0, 0)), ((0, 0, 1.2), (0, 0, 1))])
    elif outer == 'peştamal':   # manav: belden dizlere bel önlüğü
        box('apron', (0, -0.205, 0.78), (0.36, 0.035, 0.42), OUT, torso, rot=(-0.12, 0, 0))
        box('apron-pocket', (0, -0.235, 0.74), (0.2, 0.02, 0.1), mat('cep', '#1f7a39', 0.85), torso, rot=(-0.12, 0, 0))
        tube('apron-tie', (0, 0, 0.94), (0, 0, 0.97), 0.19, 0.19, OUT, torso, seg=20, rings=1, cap_ends=False)
    # pantolon üstü + kemer
    tube('pant-top', (0, 0, 0.84), (0, 0, 0.94), 0.175, 0.18, PANT, torso, seg=20, rings=2)
    if outer not in ('onluk', 'ceket'):
        tube('belt', (0, 0, 0.915), (0, 0, 0.945), 0.186, 0.19, mat('kemer', '#2e2119', 0.5), torso, seg=20, rings=1, cap_ends=False)
    tube('neck', (0, 0, 1.3), (0, -0.01, 1.42), 0.065, 0.062, SKIN, torso, seg=12, rings=2)
    for s in (-1, 1):   # yaka
        sphere('collar%d' % (s > 0), (s * 0.045, -0.085, 1.355), (0.055, 0.03, 0.022), OUT if outer in ('onluk', 'ceket') else SHIRT, torso, rot=(0.5, 0, s * 0.5))

    # kafa
    blob('head-mesh', [((0, 0.005, 1.56), 0.165, (1.0, 1.0, 1.1)), ((0, -0.025, 1.47), 0.15, (1.12, 0.92, 0.75)), ((0, -0.06, 1.43), 0.08, (1.0, 1.0, 0.8))], SKIN, head, res=0.014, ratio=0.2)
    sphere('nose', (0, -0.178, 1.505), (0.042, 0.044, 0.048), NOSE, head, sub=1)
    for s in (-1, 1):
        sphere('ear%d' % (s > 0), (s * 0.168, 0.0, 1.53), (0.022, 0.038, 0.052), SKIN, head, rot=(0, 0, s * -0.3), sub=1)
    mus = P.get('mustache')
    if mus:
        mk = {'pala': (0.105, 0.036, 2.2), 'kalin': (0.085, 0.032, 1.0), 'ince': (0.07, 0.016, 0.6)}[mus]
        pts = []
        for i in range(-5, 6):
            t = i / 5; at = abs(t)
            pts.append(((mk[0] * t, -0.168 + 0.04 * at ** 1.6, 1.462 - 0.03 * mk[2] * at ** 2), mk[1] * (1 - 0.4 * at) + 0.006, (1, 0.8, 0.75)))
        blob('mustache', pts, MUS, head, res=0.006, ratio=0.3)
    if P.get('beard'):
        pts = [((0.13 * math.sin(a), -0.11 * math.cos(a) - 0.03, 1.44 - 0.03 * math.cos(a)), 0.05, (1, 1, 1.1)) for a in [math.radians(-80 + 20 * k) for k in range(9)]]
        pts.append(((0, -0.12, 1.39), 0.07, (1.1, 0.9, 1.0)))
        blob('beard', pts, MUS, head, res=0.008, ratio=0.25)
    for s in (-1, 1):
        blob('brow%d' % (s > 0), [((s * (0.03 + 0.022 * k), -0.158 + 0.004 * k, 1.615 + 0.006 * k - 0.004 * k * k), 0.02, (1.2, 0.8, 0.7)) for k in range(4)], BROW, head, res=0.005, ratio=0.3)
    hair = P.get('hair')
    if hair == 'bald' or P.get('side'):   # kel: yanlarda ve ensede saç
        pts = [((0.155 * math.sin(a), 0.145 * math.cos(a) + 0.01, 1.55 - 0.03 * math.cos(a)), 0.032, (0.9, 1, 1.0)) for a in [math.radians(-110 + k * 220 / 12) for k in range(13)]]
        blob('hair', pts, HAIR, head, res=0.009, ratio=0.15)
    if hair in ('kisa', 'kivircik', 'yatik'):
        if hair == 'kivircik':
            pts = []
            for k in range(26):
                a = k * 2.399; z = 1.6 + 0.08 * math.sin(k * 1.7)
                r = 0.15 * math.sqrt(max(0.05, 1 - ((z - 1.6) / 0.11) ** 2))
                pts.append(((r * math.sin(a), r * math.cos(a) + 0.02, z + 0.02), 0.045, (1, 1, 1)))
            pts.append(((0, 0.02, 1.66), 0.15, (1.03, 1.05, 0.75)))
        else:
            fl = 0.7 if hair == 'yatik' else 0.8
            pts = [((0, 0.015, 1.6), 0.172, (1.0, 1.02, fl)), ((0, 0.06, 1.55), 0.16, (1.0, 0.9, 0.9))]
            if hair == 'yatik': pts.append(((0.04, -0.09, 1.665), 0.07, (1.4, 0.7, 0.5)))   # yana taranmış perçem
        def hcut(c):   # yüzü açık bırak
            return c.y < -0.05 and c.z < 1.64
        blob('hair', pts, HAIR, head, res=0.009, ratio=0.15, cut=hcut, cut_planes=[((0, 0, 1.64), (0, 0, 1)), ((0, -0.05, 0), (0, 1, 0))])
    if P.get('glasses'):
        GM = mat('gozluk', '#2a2420', 0.3, 0.3)
        for s in (-1, 1):
            g = tube('lens%d' % (s > 0), (s * 0.062, -0.17, 1.565), (s * 0.062, -0.165, 1.565), 0.04, 0.04, GM, head, seg=16, rings=1, cap_ends=False, sub=0)
            tube('rim%d' % (s > 0), (s * 0.1, -0.17, 1.57), (s * 0.16, -0.02, 1.57), 0.006, 0.006, GM, head, seg=6, rings=1, sub=0)
        tube('bridge', (-0.025, -0.175, 1.57), (0.025, -0.175, 1.57), 0.006, 0.006, GM, head, seg=6, rings=1, sub=0)
    hat = P.get('hat')
    if hat == 'kasket':
        CM, CD = mat('kasket', P.get('hatCol', '#5c5853'), 0.95), mat('kasket-koyu', '#2f342c', 0.95)
        Z = 1.68
        sphere('cap-crown', (0, -0.025, Z), (0.188, 0.205, 0.075), CM, head, seg=18, rings=8, rot=(-0.12, 0, 0), sub=1)
        tube('cap-band', (0, 0.005, Z - 0.065), (0, -0.003, Z - 0.01), 0.172, 0.178, CD, head, seg=20, rings=1, cap_ends=False)
        sphere('cap-brim', (0, -0.175, Z - 0.052), (0.15, 0.095, 0.014), CD, head, seg=14, rings=6, rot=(0.22, 0, 0), sub=1)
    elif hat == 'tabla':   # simitçi: başında simit tablası
        WD = mat('tabla', '#a8743f', 0.7)
        Z = 1.74
        sphere('pad', (0, 0, Z - 0.03), (0.11, 0.11, 0.03), mat('bez', '#e9e2d2', 0.9), head)
        sphere('tray', (0, 0, Z + 0.012), (0.34, 0.34, 0.014), WD, head, seg=24, rings=6)
        tube('tray-rim', (0, 0, Z + 0.02), (0, 0, Z + 0.05), 0.34, 0.345, WD, head, seg=28, rings=1, cap_ends=False)
        SM = mat('simit', '#c98a3e', 0.6)
        for k in range(9):
            a = k / 9 * math.pi * 2; r = 0.22 if k else 0.0
            bpy.ops.mesh.primitive_torus_add(major_radius=0.075, minor_radius=0.03, major_segments=16, minor_segments=8,
                                             location=(r * math.cos(a), r * math.sin(a), Z + 0.055 + (0.03 if not k else 0)))
            o = bpy.context.active_object; o.name = 'simit%d' % k
            finish(o, SM, head, sub=0)
        bpy.ops.object.select_all(action='DESELECT')

    empty('eye-left', Vector((0.062, -0.158, 1.565)) - Vector((0, 0, NECK)), head)
    empty('eye-right', Vector((-0.062, -0.158, 1.565)) - Vector((0, 0, NECK)), head)
    empty('mouth', Vector((0, -0.175, 1.42)) - Vector((0, 0, NECK)), head)

    if P.get('scarf'):   # yemeni: başı saran kabuk, yüz çevresinde kıvrık kenar, çene altında düğüm, serpme çiçek
        SC = mat('yemeni', P['scarf'], 0.85); CI = [mat('cicek%d' % k, c, 0.8) for k, c in enumerate(('#ffe08a', '#ff8fa8', '#fff6e6'))]
        fx = lambda c: (c.x / 0.128) ** 2 + ((c.z - 1.53) / 0.142) ** 2
        blob('scarf', [((0, 0.02, 1.565), 0.186, (1.02, 1.0, 1.08)), ((0, 0.0, 1.45), 0.16, (1.05, 0.95, 0.75)), ((0, 0.12, 1.4), 0.1, (1.1, 0.7, 1.2))], SC, head, res=0.012, ratio=0.3,
             cut=lambda c: c.y < -0.03 and fx(c) < 1)
        rim = []
        for k in range(28):
            a = k / 28 * 2 * math.pi; x, z = 0.13 * math.sin(a), 1.53 + 0.144 * math.cos(a)
            rim.append(((x, -0.105 - 0.035 * (1 - abs(math.sin(a))), z), 0.024, (1, 1, 1)))
        blob('scarf-rim', rim, SC, head, res=0.009, ratio=0.3)
        for sx in (-1, 1): sphere('knot%d' % (sx > 0), (sx * 0.035, -0.135, 1.335), (0.036, 0.02, 0.02), SC, head, rot=(0, sx * 0.5, 0))
        rr = 0.205
        for k in range(26):
            v = 1 - (k + 0.5) / 26 * 1.25; a = k * 2.399; h = math.sqrt(max(0, 1 - v * v))
            q = Vector((h * math.sin(a) * rr * 0.96, h * math.cos(a) * rr * 0.93 + 0.02, 1.565 + v * rr * 0.98))
            if q.y < -0.07 and fx(q) < 1.7: continue
            sphere('ck%d' % k, q, (0.016, 0.016, 0.016), CI[k % 3], head, seg=8, rings=5)
    if P.get('skirt'):
        SK = mat('etek', P['skirt'], 0.9); SD = mat('etek-cicek', '#f2d98a', 0.85)
        tube('skirt', (0, 0, 0.98), (0, 0, 0.3), 0.19, 0.285, SK, torso, seg=22, rings=4, cap_ends=False, bulge=0.06)
        tube('skirt-hem', (0, 0, 0.33), (0, 0, 0.285), 0.284, 0.292, mat('etek-kenar', '#2c4468', 0.9), torso, seg=22, rings=1, cap_ends=False)
        for k in range(30):
            a = (k % 10 + 0.5 * (k // 10 % 2)) * math.pi / 5; z = 0.42 + 0.19 * (k // 10); t = (0.98 - z) / 0.68; rd = (0.19 + 0.095 * t) * (1 + 0.06 * math.sin(t * math.pi))
            sphere('sd%d' % k, (rd * math.sin(a), rd * math.cos(a), z), (0.018, 0.018, 0.018), SD, torso, seg=7, rings=4)
    # kollar (±x)
    sleeve = OUT if outer in ('onluk', 'ceket', 'hirka') else SHIRT
    for arm, s in ((armL, 1), (armR, -1)):
        o = Vector((s * SH[0], SH[1], SH[2]))
        tube('sleeve%d' % (s > 0), o + Vector((s * -0.02, 0, 0)), o + Vector((s * 0.3, 0, 0)), 0.068, 0.058, sleeve, arm, bulge=0.08)
        tube('wrist%d' % (s > 0), o + Vector((s * 0.29, 0, 0)), o + Vector((s * 0.36, 0, 0)), 0.04, 0.042, SKIN, arm, rings=2)
        hc = o + Vector((s * 0.41, -0.005, 0))
        sphere('palm%d' % (s > 0), hc, (0.06, 0.042, 0.055), SKIN, arm, sub=1)
        sphere('fingers%d' % (s > 0), hc + Vector((s * 0.045, 0, -0.012)), (0.04, 0.038, 0.045), SKIN, arm, sub=1)
        sphere('thumb%d' % (s > 0), hc + Vector((s * 0.005, -0.048, 0.01)), (0.028, 0.02, 0.02), SKIN, arm, rot=(0, 0, s * 0.6), sub=1)
        empty('hand-left' if s > 0 else 'hand-right', Vector((s * 0.42, 0, 0)), arm)

    # bacaklar: kalça eklemi → diz → ayakkabı
    for s in (-1, 1):
        nm = 'left' if s > 0 else 'right'
        x = s * 0.095
        leg = empty('leg-' + nm, (x, 0, 0.86 - HIP), torso)
        tube('thigh-' + nm, (x, 0, 0.9), (x, 0, 0.5), 0.1, 0.085, PANT, leg, rings=3)
        knee = empty('knee-' + nm, (0, 0, 0.5 - 0.86), leg)
        tube('shin-' + nm, (x, 0, 0.52), (x, 0, 0.1), 0.085, 0.075, PANT, knee, rings=3)
        sphere('shoe-' + nm, (x, -0.05, 0.05), (0.075, 0.13, 0.055), SHOE, knee, sub=1)

    head.scale = (1.22, 1.22, 1.22)
    bpy.context.view_layer.update()
    out = os.path.abspath(os.path.join(OUTDIR, 'esnaf-%s-ham.glb' % ad))
    bpy.ops.object.select_all(action='SELECT')
    bpy.ops.export_scene.gltf(filepath=out, export_format='GLB', export_apply=True, export_yup=True,
                              export_materials='EXPORT', export_normals=True, export_texcoords=False)
    print('yazıldı', out, os.path.getsize(out))
    if PREVIEW:
        for s in (-1, 1):
            e = bpy.context.scene.objects['eye-left' if s > 0 else 'eye-right'].matrix_world.translation
            sphere('pv-eye', e + Vector((0, -0.004, 0)), (0.026, 0.012, 0.03), mat('pv-beyaz', '#fbfbf6', 0.3))
            sphere('pv-pupil', e + Vector((0, -0.014, 0)), (0.015, 0.008, 0.017), mat('pv-siyah', '#1c1714', 0.3))
        scn = bpy.context.scene
        scn.render.engine = 'BLENDER_EEVEE_NEXT' if 'BLENDER_EEVEE_NEXT' in [e.identifier for e in scn.render.bl_rna.properties['engine'].enum_items] else 'CYCLES'
        if scn.render.engine == 'CYCLES': scn.cycles.samples = 24; scn.cycles.device = 'CPU'
        scn.render.resolution_x, scn.render.resolution_y = 360, 560
        w = bpy.data.worlds.new('w'); scn.world = w; w.use_nodes = True
        w.node_tree.nodes['Background'].inputs[0].default_value = (0.82, 0.88, 0.95, 1)
        sun = bpy.data.objects.new('sun', bpy.data.lights.new('sun', 'SUN')); link(sun); sun.data.energy = 3.5
        sun.rotation_euler = (math.radians(50), math.radians(10), math.radians(-35))
        cam = bpy.data.objects.new('cam', bpy.data.cameras.new('cam')); link(cam); scn.camera = cam
        cam.data.lens = 50; cam.location = (1.2, -4.4, 1.05); cam.rotation_euler = (math.radians(90), 0, math.radians(15))
        scn.render.filepath = out.replace('-ham.glb', '-onizleme.png')
        bpy.ops.render.render(write_still=True)

only = [a[2:] for a in ARGS if a.startswith('--') and a[2:] in ESNAF]
if __name__ == '__main__':
    for ad, P in ESNAF.items():
        if only and ad not in only: continue
        build(ad, P)
