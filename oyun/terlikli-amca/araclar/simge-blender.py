# Uygulama simgesi ve mağaza görselleri: amca-blender.py modelini kurar, poz verir ve Blender Cycles ile çizer.
# Çalıştırma:  blend/bin/python araclar/simge-blender.py <cikti-klasoru>
# Çıktılar: simge-kafa.png (1024², şeffaf), tanitim-amca.png (şeffaf, tam boy); yazılar ve arka plan
# araclar/magaza-gorselleri.py ile eklenir.
import bpy, math, sys, os, runpy
from mathutils import Vector, Matrix

OUT = os.path.abspath([a for a in sys.argv[1:] if not a.endswith('.py')][0])
os.makedirs(OUT, exist_ok=True)
here = os.path.dirname(os.path.abspath(__file__))
# modeli kur (dışa aktarma geçici dosyaya)
sys.argv = [os.path.join(here, 'amca-blender.py'), os.path.join(OUT, 'gecici-amca.glb'), '-']
runpy.run_path(sys.argv[0], run_name='__main__')
os.remove(os.path.join(OUT, 'gecici-amca.glb'))
scn = bpy.context.scene
S = scn.objects
link = lambda o: scn.collection.objects.link(o) or o

def mat(name, color, rough=0.4):
    m = bpy.data.materials.new(name); m.use_nodes = True
    b = m.node_tree.nodes['Principled BSDF']
    c = tuple(int(color[i:i + 2], 16) / 255 for i in (1, 3, 5))
    b.inputs['Base Color'].default_value = (*[x / 12.92 if x <= 0.04045 else ((x + 0.055) / 1.055) ** 2.4 for x in c], 1)
    b.inputs['Roughness'].default_value = rough
    return m

def ball(loc, scale, m):
    bpy.ops.mesh.primitive_uv_sphere_add(segments=24, ring_count=14, location=loc)
    o = bpy.context.active_object; o.scale = scale; o.data.materials.append(m)
    for p in o.data.polygons: p.use_smooth = True
    bpy.context.view_layer.update()   # ölçek dünya matrisine geçsin (ebeveyne bağlarken kopyalanıyor)
    return o

# bacaklar: ayakta duruş (amca-blender önizlemesindeki gibi)
def place(names, src, dst, rotz=0.0, sz=1.0):
    for n in names:
        o = S[n]; c = o.copy(); c.data = o.data; c.parent = None; link(c)
        c.matrix_world = Matrix.Translation(dst) @ Matrix.Rotation(rotz, 4, 'Z') @ Matrix.Diagonal((1, 1, sz, 1)) @ Matrix.Translation(-Vector(src)) @ o.matrix_world
for s_ in (-1, 1):
    place(['leg-thigh'], (3, 0, 0), (s_ * 0.1, 0, 0.7), sz=0.82)
    place(['leg-shin', 'leg-hem'], (3.4, 0, 0), (s_ * 0.1, 0, 0.32), sz=0.82)
    place(['sock', 'foot', 'sole', 'strap', 'strap-edge'], (3.8, 0, 0), (s_ * 0.1, -0.02, 0.1), rotz=-math.pi / 2)
S['legs'].location = (30, 0, 0)

# kollar: biri el sallar, öbürü aşağıda (tespih eli)
S['arm-left'].rotation_euler = (0, math.radians(-62), math.radians(-15))    # +x kolu yukarı-dışarı (el sallar)
S['arm-right'].rotation_euler = (0, math.radians(-68), 0)                   # -x kolu aşağı
S['head'].rotation_euler = (0, math.radians(-6), math.radians(8))
bpy.context.view_layer.update()

# karikatür gözler (oyundaki gibi iri, parlak) ve gülen ağız
W_, P_, H_ = mat('g-beyaz', '#fbfbf6', 0.25), mat('g-siyah', '#1c1714', 0.2), mat('g-parilti', '#ffffff', 0.1)
head = S['head']
for n in ('eye-left', 'eye-right'):
    e = S[n].matrix_world.translation
    for o in (ball(e + Vector((0, -0.01, 0.004)), (0.036, 0.016, 0.043), W_), ball(e + Vector((0.004, -0.024, 0.0)), (0.019, 0.01, 0.022), P_), ball(e + Vector((0.011, -0.031, 0.011)), (0.006, 0.004, 0.006), H_)):
        wm = o.matrix_world.copy(); o.parent = head; o.matrix_world = wm
mo = S['mouth'].matrix_world.translation
# gülüş: geniş, altı yuvarlak ağız (üstü bıyıkta kalır), üstte diş sırası, içte dil
o = ball(mo + Vector((0, -0.01, -0.02)), (0.058, 0.014, 0.026), mat('agiz', '#5a1717', 0.5)); wm = o.matrix_world.copy(); o.parent = head; o.matrix_world = wm
o = ball(mo + Vector((0, -0.02, -0.006)), (0.042, 0.006, 0.009), mat('dis', '#ffffff', 0.3)); wm = o.matrix_world.copy(); o.parent = head; o.matrix_world = wm
o = ball(mo + Vector((0, -0.017, -0.034)), (0.03, 0.008, 0.011), mat('dil', '#e35d6a', 0.5)); wm = o.matrix_world.copy(); o.parent = head; o.matrix_world = wm
for s_ in (-1, 1):   # yanak allığı
    o = ball(S['eye-left'].matrix_world.translation * Vector((s_, 1, 1)) + Vector((s_ * 0.035, -0.0, -0.075)), (0.03, 0.01, 0.02), mat('allik%d' % s_, '#f08a7a', 0.6))
    wm = o.matrix_world.copy(); o.parent = head; o.matrix_world = wm

# ışık ve çizim ayarı
scn.render.engine = 'CYCLES'; scn.cycles.samples = 64; scn.cycles.device = 'CPU'
scn.render.film_transparent = True
scn.view_settings.view_transform = 'Standard'
w = bpy.data.worlds.new('w'); scn.world = w; w.use_nodes = True
w.node_tree.nodes['Background'].inputs[0].default_value = (0.85, 0.9, 1.0, 1); w.node_tree.nodes['Background'].inputs[1].default_value = 0.85
sun = bpy.data.objects.new('sun', bpy.data.lights.new('sun', 'SUN')); link(sun); sun.data.energy = 3.2
sun.rotation_euler = (math.radians(48), math.radians(12), math.radians(-32))
rim = bpy.data.objects.new('rim', bpy.data.lights.new('rim', 'SUN')); link(rim); rim.data.energy = 1.6
rim.rotation_euler = (math.radians(-60), math.radians(0), math.radians(160))
cam = bpy.data.objects.new('cam', bpy.data.cameras.new('cam')); link(cam); scn.camera = cam

def shoot(fn, res, loc, look, lens):
    scn.render.resolution_x, scn.render.resolution_y = res
    cam.location = loc; cam.data.lens = lens
    d = Vector(look) - Vector(loc); cam.rotation_euler = d.to_track_quat('-Z', 'Y').to_euler()
    scn.render.filepath = os.path.join(OUT, fn)
    bpy.ops.render.render(write_still=True)

hc = S['head'].matrix_world.translation
shoot('simge-kafa.png', (1024, 1024), (0.42, -2.9, hc.z + 0.36), (0.1, 0, hc.z + 0.2), 72)
shoot('tanitim-amca.png', (800, 1000), (1.3, -4.6, 1.15), (0.08, 0, 1.02), 62)
print('simgeler yazıldı', OUT)
