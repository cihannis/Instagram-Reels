## Terlikli Amca — 3D çizgi roman sahnesi. Oyun mantığı oyun.gd'de; bu yalnızca çizer.
## Dünya: x = sokak (metre), y = yukarı, z = kameraya doğru.
class_name Sahne
extends Node3D

const INK := Color("#141014")
const SKIN := "#f1c27d"
const SHOP_Z := -2.38          # dükkân = binanın zemin katı (bina önü z = -2.15)
const KEEPER_Z := SHOP_Z + 0.55
const SKY_L := 16.0
const PARCA_L := 8.0           # kaldırım parçası boyu

var oyun: Oyun
var kamera: Camera3D
var gunes: DirectionalLight3D
var mats := {}                 # ad -> malzeme
var font: Font

# ---------- Malzemeler ----------
func _toon(yarim: bool, kalinlik: float, renk := INK) -> ShaderMaterial:
	var m := ShaderMaterial.new()
	m.shader = preload("res://golgeler/toon.gdshader")
	m.set_shader_parameter("yarim_ton", yarim)
	if kalinlik > 0.0:
		var k := ShaderMaterial.new()
		k.shader = preload("res://golgeler/kontur.gdshader")
		k.set_shader_parameter("kalinlik", kalinlik)
		k.set_shader_parameter("renk", renk)
		m.next_pass = k
	return m

func _saydam(renk: Color, opak: float) -> ShaderMaterial:
	var m := ShaderMaterial.new()
	m.shader = preload("res://golgeler/saydam.gdshader")
	m.set_shader_parameter("renk", renk)
	m.set_shader_parameter("opaklik", opak)
	return m

func _malzemeler() -> void:
	mats.fg = _toon(true, 3.0)            # ön plan: amca gövdesi, esnaf
	mats.fgf = _toon(false, 3.0)          # ön plan yarım tonsuz: kafa, tehlike
	mats.detay = _toon(false, 1.4)        # yüz ayrıntısı: göz, ağız, kaş
	mats.mid = _toon(true, 2.0)           # orta plan: dükkân, kaldırım
	mats.bg = _toon(true, 1.5, Color("#3a3340"))   # arka plan: binalar
	mats.yuz = _toon(false, 3.0)          # amcanın kafası: kızarma için kendi örneği
	var d := ShaderMaterial.new()
	d.shader = preload("res://golgeler/duz.gdshader")
	mats.duz = d
	mats.uyari = _saydam(Color("#e63946"), 0.6)
	mats.temas = _saydam(Color.BLACK, 0.3)
	var b := ShaderMaterial.new()
	b.shader = preload("res://golgeler/berber.gdshader")
	var bk := ShaderMaterial.new()
	bk.shader = preload("res://golgeler/kontur.gdshader")
	bk.set_shader_parameter("kalinlik", 2.0)
	b.next_pass = bk
	mats.berber = b

# ---------- Yardımcılar ----------
func _mi(mesh: Mesh, mat: Material, ust: Node3D, pos := Vector3.ZERO, golge := true) -> MeshInstance3D:
	var m := MeshInstance3D.new()
	m.mesh = mesh
	m.material_override = mat
	m.position = pos
	m.rotation_order = EULER_ORDER_XYZ
	m.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_ON if golge else GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	ust.add_child(m)
	return m

## Tek parça, tek renk (önbellekli mesh)
func _p(parca: Dictionary, renk, mat: String, ust: Node3D, pos := Vector3.ZERO, rot := Vector3.ZERO, golge := true) -> MeshInstance3D:
	var m := _mi(Geo.tek(parca, renk, parca.get("key", str(parca.v.size()) + str(parca.v[0]))), mats[mat], ust, pos, golge)
	m.rotation = rot
	return m

func _dugum(ust: Node3D, pos := Vector3.ZERO) -> Node3D:
	var n := Node3D.new()
	n.position = pos
	n.rotation_order = EULER_ORDER_XYZ
	ust.add_child(n)
	return n

static func _shade(hex: String, k: float) -> Color:
	var c := Color(hex)
	return Color(c.r * k, c.g * k, c.b * k)

# ---------- Kurulum ----------
func kur(o: Oyun) -> void:
	oyun = o
	font = load("res://fontlar/bangers-latin-400-normal.woff2")
	var ext: Font = load("res://fontlar/bangers-latin-ext-400-normal.woff2")
	if font is FontFile and ext:
		(font as FontFile).fallbacks = [ext]
	_malzemeler()
	var env := Environment.new()
	env.background_mode = Environment.BG_SKY
	var sky := Sky.new()
	var sm := ShaderMaterial.new()
	sm.shader = preload("res://golgeler/gok.gdshader")
	sky.sky_material = sm
	env.sky = sky
	env.ambient_light_source = Environment.AMBIENT_SOURCE_COLOR
	env.ambient_light_color = Color(0.73, 0.72, 0.74)   # sRGB ≈ doğrusal 0.5
	env.ambient_light_energy = 1.0
	env.tonemap_mode = Environment.TONE_MAPPER_LINEAR
	var we := WorldEnvironment.new()
	we.environment = env
	add_child(we)
	gunes = DirectionalLight3D.new()
	gunes.shadow_enabled = true
	gunes.directional_shadow_mode = DirectionalLight3D.SHADOW_ORTHOGONAL
	gunes.directional_shadow_max_distance = 22.0
	gunes.shadow_bias = 0.08
	gunes.shadow_normal_bias = 2.5
	gunes.light_energy = 1.0
	add_child(gunes)
	gunes.look_at_from_position(Vector3(3, 7, 5), Vector3(1, 0, 0))
	kamera = Camera3D.new()
	kamera.fov = 46.0
	kamera.near = 0.1
	kamera.far = 80.0
	add_child(kamera)
	kamera.current = true
	_serit_kur()
	_gok_kur()
	_amca_kur()
	_parcacik_kur()

# ---------- Kaldırım, bordür, yol (uzun şerit kamerayla kayar) ----------
var serit: Node3D
var cizgiler: Array = []
var kaldirim := {}             # parça no -> MeshInstance3D

func _serit_kur() -> void:
	serit = _dugum(self)
	_p(Geo.rbox(30, 0.3, 0.3, 0.08, 2), "#b3b3b3", "mid", serit, Vector3(0, -0.15, 0.78))
	var b := Geo.Birlestirici.new()
	b.ekle(Geo.rbox(30, 0.1, 7, 0.02, 1), "#4d525a", Vector3(0, -0.32, 4.4))
	b.ekle(Geo.rbox(30, 0.1, 3, 0.02, 1), "#cfc5b2", Vector3(0, -0.07, -2.1))
	b.ekle(Geo.rbox(30, 0.1, 1.45, 0.02, 1), "#a99d88", Vector3(0, -0.1, 0.05))   # taş araları (derz)
	var zemin := _mi(b.mesh(), _toon(true, 0.0), serit, Vector3.ZERO, false)
	zemin.name = "zemin"
	for i in 9:
		cizgiler.append(_p(Geo.rbox(1, 0.03, 0.14, 0.015, 2), "#f2f2f2", "mid", self, Vector3(0, -0.26, 2.7), Vector3.ZERO, false))

const TILE_COLS := ["#dcd3c2", "#d2c8b5", "#e4dccd", "#d6ccb9"]
func _kaldirim_parcasi(k: int) -> MeshInstance3D:
	var b := Geo.Birlestirici.new()
	var t := Geo.rbox(0.48, 0.12, 0.4, 0.035, 2)
	var n := int(PARCA_L / 0.5)
	for i in n:
		var gi := k * n + i
		for r in 3:
			var z: float = [0.43, 0.0, -0.43][r]
			b.ekle(t, TILE_COLS[int(Geo.hash01(gi, r) * 4.0)], Vector3(gi * 0.5 + (r % 2) * 0.25, -0.06, z))
	return _mi(b.mesh(), mats.mid, self, Vector3.ZERO, false)

func _kaldirim_guncelle(cam_x: float) -> void:
	var k0 := int(floor((cam_x - 6.0) / PARCA_L))
	var k1 := int(floor((cam_x + 9.0) / PARCA_L))
	for k in kaldirim.keys():
		if k < k0 or k > k1:
			kaldirim[k].queue_free(); kaldirim.erase(k)
	for k in range(k0, k1 + 1):
		if not kaldirim.has(k):
			kaldirim[k] = _kaldirim_parcasi(k)

# ---------- Uzak siluet (kubbe, minare, çatılar) ve bulutlar ----------
var silu: Array = []
var bulut: Array = []
var bulut_kok: Node3D

func _gok_kur() -> void:
	for k in 3:
		var b := Geo.Birlestirici.new()
		var x := -SKY_L / 2.0
		var seed := k + 1
		while x < SKY_L / 2.0:
			var w := 1.2 + Geo.hash01(int(seed * 13 + x * 7), 1) * 1.8
			var h := 1.6 + Geo.hash01(int(seed * 17 + x * 5), 2) * 2.4
			var r := Geo.hash01(int(seed * 7 + x * 3), 3)
			b.ekle(Geo.rbox(w, h, 0.4, 0.01, 1), "#9fb7cf" if r > 0.5 else "#adc3d8", Vector3(x + w / 2, h / 2, 0))
			if r > 0.8:   # kubbe + minare
				b.ekle(Geo.dome(w * 0.42, PI / 2), "#9fb7cf", Vector3(x + w / 2, h, 0))
				b.ekle(Geo.cyl(0.1, 0.12, h + 2.4, 10), "#adc3d8", Vector3(x + w + 0.25, (h + 2.4) / 2, 0))
				b.ekle(Geo.cyl(0.0, 0.14, 0.5, 10), "#9fb7cf", Vector3(x + w + 0.25, h + 2.65, 0))
			elif r < 0.35:
				b.ekle(Geo.cyl(0.0, w * 0.55, 0.6, 4), "#94accb", Vector3(x + w / 2, h + 0.3, 0), Vector3(0, PI / 4, 0))
			x += w + 0.1
		silu.append(_mi(b.mesh(), mats.duz, self, Vector3(0, 0, -13), false))
	bulut_kok = _dugum(self)
	for k in 3:
		var b := Geo.Birlestirici.new()
		for c in 3:
			var cx := -SKY_L / 2 + (c + 0.3 + Geo.hash01(k * 5 + c, 4) * 0.4) * SKY_L / 3
			var cy := 8.5 + Geo.hash01(k * 5 + c, 5) * 2.0
			for q in [[0, 0, 0.7], [-0.7, -0.2, 0.5], [0.75, -0.15, 0.55], [0.3, 0.35, 0.5]]:
				b.ekle(Geo.sph(q[2], 1.3, 0.8, 0.6), "#ffffff", Vector3(cx + q[0], cy + q[1], 0))
		bulut.append(_mi(b.mesh(), mats.duz, bulut_kok, Vector3(0, 0, -18), false))

func _gok_guncelle(cam_x: float, t: float) -> void:
	var yerlestir := func(segs: Array, k: float, kok_x: float) -> void:
		var lx := cam_x * k
		var off := fposmod(lx, SKY_L)
		for i in segs.size():
			segs[i].position.x = cam_x - off + (i - 1) * SKY_L - kok_x
	bulut_kok.position.x = -fmod(t * 0.15, SKY_L)
	yerlestir.call(silu, 0.55, 0.0)
	yerlestir.call(bulut, 0.8, bulut_kok.position.x)

# ---------- Arka evler ----------
const HOUSE_COLS := ["#f2b880", "#f0d78c", "#a7c4a0", "#f2a7a2", "#cbb9dc", "#e8dcc6", "#9fc5d8"]
const SHUTTER_COLS := ["#3f7d5a", "#2f5d8a", "#8a4b2a", "#5b6f3a"]
var ev_tanim: Array = []
var evler := {}                # i -> Node3D
var ev_dukkanlari: Array = []  # evler bu dükkân listesine göre kuruldu

func _ev_tanim(i: int) -> Dictionary:
	while ev_tanim.size() <= i:
		var k := ev_tanim.size()
		var x: float = ev_tanim[k - 1].x + ev_tanim[k - 1].w + 0.05 if k > 0 else -10.0
		var up := 2 if Geo.hash01(k, 2) > 0.7 else 1
		ev_tanim.append({"i": k, "x": x, "w": 2.4 + Geo.hash01(k, 1) * 1.2, "up": up, "h": 2.95 + up * 1.4,
			"col": HOUSE_COLS[int(Geo.hash01(k, 3) * HOUSE_COLS.size())], "pitched": Geo.hash01(k, 4) > 0.4,
			"balcony": Geo.hash01(k, 5) > 0.45, "laundry": Geo.hash01(k, 6) > 0.65, "shutters": Geo.hash01(k, 7) > 0.35,
			"shut": SHUTTER_COLS[int(Geo.hash01(k, 8) * SHUTTER_COLS.size())], "prop": Geo.hash01(k, 10)})
	return ev_tanim[i]

func _dukkan_var(d: Dictionary, wx: float) -> bool:
	var cx: float = d.x + d.w / 2.0 + wx
	for s in oyun.shops:
		if cx + 0.45 > s.x - 0.1 and cx - 0.45 < s.x + s.w + 0.1:
			return true
	return false

func _ev_kur(d: Dictionary) -> Node3D:
	var g := _dugum(self, Vector3(d.x + d.w / 2.0, 0, -2.75))
	var M := Geo.Birlestirici.new()
	var F := 0.6
	var cream := "#fbf1dc"
	var w: float = d.w
	var h: float = d.h
	M.ekle(Geo.rbox(w, h, 1.2, 0.08, 2), d.col, Vector3(0, h / 2, 0))
	M.ekle(Geo.rbox(w + 0.02, 0.4, 1.24, 0.04, 2), _shade(d.col, 0.78), Vector3(0, 0.2, 0))      # kaide
	M.ekle(Geo.rbox(w + 0.12, 0.14, 1.34, 0.04, 2), cream, Vector3(0, 2.8, 0))                   # zemin kat silmesi
	M.ekle(Geo.rbox(w + 0.18, 0.2, 1.4, 0.05, 2), cream, Vector3(0, h - 0.02, 0))                # saçak silmesi
	var y := 0.6
	while y < h - 0.3:   # köşe taşları
		for sx in [-1, 1]:
			M.ekle(Geo.rbox(0.14, 0.2, 1.212, 0.02, 1), _shade(d.col, 0.93), Vector3(sx * (w / 2 - 0.07), y, 0))
		y += 0.5
	var cols := 3 if w > 3.0 else 2
	for f in d.up + 1:
		for k in cols:
			var wx := (k - (cols - 1) / 2.0) * w / cols
			var wy: float = 2.95 + (f - 1) * 1.4 + 0.72 if f else 1.0
			var r := Geo.hash01(d.i * 31 + f * 7 + k, 9)
			if f == 0:
				if _dukkan_var(d, wx): continue   # burası dükkânın vitrini
				if k == 0:   # kapı: kasa, kanat, basamak, tokmak
					M.ekle(Geo.rbox(0.9, 1.95, 0.08, 0.03, 2), cream, Vector3(wx, 1.0, F))
					M.ekle(Geo.rbox(0.74, 1.8, 0.08, 0.03, 2), "#6b4226", Vector3(wx, 0.92, F + 0.03))
					M.ekle(Geo.rbox(0.6, 0.5, 0.05, 0.02, 1), "#5a361e", Vector3(wx, 1.3, F + 0.07))
					M.ekle(Geo.rbox(0.6, 0.6, 0.05, 0.02, 1), "#5a361e", Vector3(wx, 0.55, F + 0.07))
					M.ekle(Geo.sph(0.04, 1, 1, 1, 8, 6), "#e8c27a", Vector3(wx + 0.25, 0.9, F + 0.1))
					M.ekle(Geo.rbox(1.0, 0.1, 0.3, 0.02, 1), "#b9ad98", Vector3(wx, 0.05, F + 0.12))
					continue
			var lit := r > 0.72
			M.ekle(Geo.rbox(0.7, 0.88, 0.08, 0.03, 2), cream, Vector3(wx, wy, F))                               # kasa
			M.ekle(Geo.rbox(0.54, 0.72, 0.06, 0.02, 1), "#ffe08a" if lit else "#4f6f8f", Vector3(wx, wy, F + 0.03))   # cam
			M.ekle(Geo.rbox(0.04, 0.72, 0.04, 0.01, 1), cream, Vector3(wx, wy, F + 0.06))                      # kayıt
			M.ekle(Geo.rbox(0.54, 0.04, 0.04, 0.01, 1), cream, Vector3(wx, wy + 0.08, F + 0.06))
			if not lit:
				M.ekle(Geo.rbox(0.1, 0.36, 0.02, 0.01, 1), "#8fb3cf", Vector3(wx - 0.14, wy + 0.08, F + 0.06), Vector3(0, 0, -0.5))
			M.ekle(Geo.rbox(0.82, 0.07, 0.2, 0.02, 1), cream, Vector3(wx, wy - 0.47, F + 0.06))                # denizlik
			if d.shutters and f > 0:
				for sx in [-1, 1]:
					M.ekle(Geo.rbox(0.28, 0.86, 0.05, 0.02, 1), d.shut, Vector3(wx + sx * 0.5, wy, F + 0.02))
					for l in 4:
						M.ekle(Geo.rbox(0.22, 0.03, 0.03, 0.01, 1), _shade(d.shut, 0.75), Vector3(wx + sx * 0.5, wy - 0.3 + l * 0.2, F + 0.05))
			if f > 0 and r < 0.3:   # saksı + çiçek
				M.ekle(Geo.rbox(0.6, 0.14, 0.16, 0.03, 1), "#b5523b", Vector3(wx, wy - 0.37, F + 0.12))
				for c in 4:
					M.ekle(Geo.sph(0.06, 1, 1, 1, 8, 6), ["#e63946", "#ff8fab", "#ffd166", "#e63946"][c], Vector3(wx - 0.21 + c * 0.14, wy - 0.27, F + 0.13))
				for c in 3:
					M.ekle(Geo.sph(0.05, 1, 1, 1, 8, 6), "#4f9a4a", Vector3(wx - 0.14 + c * 0.14, wy - 0.3, F + 0.16))
			if d.balcony and f > 0 and k == cols - 1:
				M.ekle(Geo.rbox(1.1, 0.07, 0.45, 0.02, 1), "#9a9a9a", Vector3(wx, wy - 0.5, F + 0.2))
				for bb in 7:
					M.ekle(Geo.cap(0.012, 0.3, 6), "#3d3d3d", Vector3(wx - 0.5 + bb * 0.166, wy - 0.3, F + 0.4))
				M.ekle(Geo.rbox(1.1, 0.03, 0.03, 0.01, 1), "#3d3d3d", Vector3(wx, wy - 0.12, F + 0.4))
				M.ekle(Geo.sph(0.07, 1, 1, 1, 8, 6), "#c0392b", Vector3(wx - 0.3, wy - 0.38, F + 0.25))
				M.ekle(Geo.sph(0.06, 1, 1, 1, 8, 6), "#27ae60", Vector3(wx - 0.15, wy - 0.39, F + 0.25))
			if f > 0 and k == 0 and Geo.hash01(d.i, 11) > 0.6:   # klima
				M.ekle(Geo.rbox(0.42, 0.3, 0.22, 0.03, 2), "#eeeeee", Vector3(wx + 0.48, wy - 0.25, F + 0.1))
				M.ekle(Geo.cyl(0.09, 0.09, 0.02, 14), "#9a9a9a", Vector3(wx + 0.48, wy - 0.25, F + 0.22), Vector3(PI / 2, 0, 0))
	if d.laundry:
		var ly := h - 0.9
		M.ekle(Geo.cap(0.008, w - 0.3, 6), "#555555", Vector3(0, ly, F + 0.15), Vector3(0, 0, PI / 2))
		var cl := ["#e63946", "#f1faee", "#457b9d", "#ffb703"]
		for k in 4:
			M.ekle(Geo.rbox(0.26, 0.32, 0.03, 0.01, 1), cl[(k + d.i) % 4], Vector3(-w / 2 + 0.4 + k * (w - 0.8) / 3, ly - 0.18, F + 0.15))
	if d.pitched:
		M.ekle(Geo.cati(w + 0.4, 0.8, 1.4), "#b5523b", Vector3(0, h + 0.08, 0))
		M.ekle(Geo.rbox(0.26, 0.5, 0.26, 0.03, 2), "#a0443a", Vector3(w * 0.25, h + 0.55, -0.1))   # baca
	else:
		M.ekle(Geo.rbox(w + 0.24, 0.24, 1.44, 0.06, 2), "#9c8f7a", Vector3(0, h + 0.12, 0))
		if d.prop > 0.5:
			M.ekle(Geo.dome(0.22, 1.1), "#e8e8e8", Vector3(w * 0.25, h + 0.45, 0), Vector3(1.0, 0, 0))
	_mi(M.mesh(), mats.bg, g)
	# kaldırım ile bina arası: fener direği ya da saksı (dükkân önü değilse)
	var px: float = w * 0.1
	if not _dukkan_var(d, px) and d.prop < 0.8:
		var P := Geo.Birlestirici.new()
		var z := 0.95
		if d.prop < 0.45:
			P.ekle(Geo.cyl(0.05, 0.07, 2.4, 10), "#2f3b45", Vector3(px, 1.2, z))
			P.ekle(Geo.cap(0.025, 0.4, 8), "#2f3b45", Vector3(px + 0.2, 2.42, z), Vector3(0, 0, PI / 2))
			P.ekle(Geo.rbox(0.22, 0.28, 0.22, 0.04, 2), "#2f3b45", Vector3(px + 0.42, 2.28, z))
			P.ekle(Geo.sph(0.08, 1, 1, 1, 10, 8), "#ffe08a", Vector3(px + 0.42, 2.2, z))
			P.ekle(Geo.cyl(0.12, 0.14, 0.12, 12), "#2f3b45", Vector3(px, 0.06, z))
		else:
			P.ekle(Geo.cyl(0.2, 0.16, 0.3, 14), "#b5523b", Vector3(px, 0.15, z))
			for q in [[0, 0.42, 0, 0.17], [-0.12, 0.36, 0.04, 0.12], [0.13, 0.37, -0.03, 0.12]]:
				P.ekle(Geo.sph(q[3], 1, 1, 1, 10, 8), "#5a9e4b", Vector3(px + q[0], q[1], z + q[2]))
			P.ekle(Geo.sph(0.05, 1, 1, 1, 8, 6), "#e63946", Vector3(px + 0.05, 0.55, z + 0.1))
		_mi(P.mesh(), mats.mid, g)
	return g

var _ev_kuyruk := 0
func _evler_guncelle(cam_x: float, hepsi: bool) -> void:
	if ev_dukkanlari != oyun.shops:   # yeni oyun: dükkânlar değişti, evleri yeniden kur
		ev_dukkanlari = oyun.shops
		for k in evler.keys():
			evler[k].queue_free()
		evler.clear()
	var i := 0
	while _ev_tanim(i).x + _ev_tanim(i).w < cam_x - 9.0:
		i += 1
	var tut := {}
	var kurulan := 0
	while _ev_tanim(i).x < cam_x + 11.0:
		tut[i] = true
		if not evler.has(i) and (hepsi or kurulan < 1):   # karede en çok bir ev: takılma olmasın
			evler[i] = _ev_kur(_ev_tanim(i)); kurulan += 1
		i += 1
	for k in evler.keys():
		if not tut.has(k):
			evler[k].queue_free(); evler.erase(k)

# ---------- Esnaf ----------
class Esnaf:
	var root: Node3D
	var turn: Node3D
	var body: Node3D
	var head: Node3D
	var eyes: Array = []
	var mouth: MeshInstance3D
	var smile: MeshInstance3D
	var arms: Array = []
	var blades: Array = []
	var tip := ""

func _esnaf_kur(tip: String, variant := 0) -> Esnaf:
	var e := Esnaf.new()
	e.tip = tip
	e.root = Node3D.new()
	e.root.rotation_order = EULER_ORDER_XYZ
	e.turn = _dugum(e.root)
	e.body = _dugum(e.turn)
	var coat: String = {"bakkal": "#f4f4f4", "manav": "#2a9d4a", "kahve": "#6d597a" if variant else "#355070", "simit": "#f4f4f4", "berber": "#ffffff"}[tip]
	var sitting := tip == "bakkal" or tip == "kahve"
	var hip := 0.55 if sitting else 0.85
	var pant := "#3d405b"
	var B := Geo.Birlestirici.new()
	if sitting:
		var C := Geo.Birlestirici.new()   # tabure: köke bağlı, gövdeyle oynamaz
		C.ekle(Geo.rbox(0.42, 0.06, 0.38, 0.03, 2), "#8b5a2b", Vector3(0, 0.5, 0))
		for q in [[-0.16, -0.14], [0.16, -0.14], [-0.16, 0.14], [0.16, 0.14]]:
			C.ekle(Geo.cap(0.025, 0.45, 8), "#6b4226", Vector3(q[0], 0.24, q[1]))
		_mi(C.mesh(), mats.fg, e.root)
		for z in [-0.1, 0.1]:
			B.ekle(Geo.cap(0.08, 0.28), pant, Vector3(0.18, hip, z), Vector3(0, 0, PI / 2))
			B.ekle(Geo.cap(0.07, 0.38), pant, Vector3(0.36, hip - 0.25, z))
			B.ekle(Geo.sph(0.08, 1.6, 0.6, 1, 12, 8), "#3b2614", Vector3(0.42, 0.04, z))
	else:
		for z in [-0.1, 0.1]:
			B.ekle(Geo.cap(0.08, 0.66), pant, Vector3(0, 0.45, z))
			B.ekle(Geo.sph(0.08, 1.6, 0.6, 1, 12, 8), "#3b2614", Vector3(0.06, 0.04, z))
	B.ekle(Geo.cap(0.21, 0.3), coat, Vector3(0, hip + 0.33, 0))
	if tip == "bakkal" or tip == "simit": B.ekle(Geo.rbox(0.06, 0.5, 0.34, 0.03, 2), "#e9edf2", Vector3(0.2, hip + 0.28, 0))
	if tip == "manav": B.ekle(Geo.rbox(0.06, 0.45, 0.36, 0.03, 2), "#1f7a3a", Vector3(0.2, hip + 0.25, 0))
	if tip == "berber": B.ekle(Geo.rbox(0.06, 0.15, 0.08, 0.02, 1), "#1d3557", Vector3(0.2, hip + 0.55, 0.1))
	_mi(B.mesh(), mats.fg, e.body)
	# kafa
	e.head = _dugum(e.body, Vector3(0.02, hip + 0.86, 0))
	var H := Geo.Birlestirici.new()
	H.ekle(Geo.sph(0.2), SKIN)
	H.ekle(Geo.sph(0.08, 1, 1, 1, 10, 8), "#e3a06a", Vector3(0.19, -0.02, 0))
	if tip != "simit" and tip != "berber":
		H.ekle(Geo.sph(0.09, 0.9, 0.36, 1.45, 12, 8), "#cfcfcf" if variant else "#3b3b3b", Vector3(0.17, -0.08, 0))
	if tip == "simit":
		H.ekle(Geo.sph(0.21, 1, 0.55, 1), "#ffffff", Vector3(-0.01, 0.1, 0))
	elif tip == "manav":
		H.ekle(Geo.sph(0.21, 1, 0.5, 1), "#c0392b", Vector3(-0.01, 0.1, 0))
		H.ekle(Geo.rbox(0.18, 0.03, 0.3, 0.015, 1), "#a5281b", Vector3(0.2, 0.08, 0))
	else:
		var sac := "#2b2b2b" if tip == "berber" else (("#d9d9d9" if variant else "#555555") if tip == "kahve" else "#6b4a2b")
		H.ekle(Geo.sph(0.205, 1, 0.55, 1), sac, Vector3(-0.02, 0.09, 0))
	_mi(H.mesh(), mats.fgf, e.head)
	var D := Geo.Birlestirici.new()   # kaşlar (sabit ayrıntı)
	for z in [-0.085, 0.085]:
		var g := _dugum(e.head, Vector3(0.15, 0.04, z))
		_p(Geo.sph(0.06, 0.7, 1, 1, 12, 8), "#ffffff", "detay", g, Vector3.ZERO, Vector3.ZERO, false)
		_p(Geo.sph(0.034, 1, 1, 1, 10, 8), "#1d1d1d", "detay", g, Vector3(0.035, 0, 0), Vector3.ZERO, false)
		e.eyes.append(g)
		D.ekle(Geo.cap(0.02, 0.08, 8), "#3b2a1e", Vector3(0.18, 0.14, z), Vector3(PI / 2, 0, 0))
	_mi(D.mesh(), mats.detay, e.head, Vector3.ZERO, false)
	e.mouth = _p(Geo.sph(0.05, 0.6, 1, 1.2, 10, 8), "#6b1f1f", "detay", e.head, Vector3(0.17, -0.14, 0), Vector3.ZERO, false)
	e.mouth.visible = false
	e.smile = _p(Geo.torus(0.06, 0.016, PI, 6, 12), "#6b1f1f", "detay", e.head, Vector3(0.18, -0.12, 0), Vector3(0, PI / 2, PI), false)
	# kollar (omuz ekleminden)
	for z in [0.23, -0.23]:
		var a := _dugum(e.body, Vector3(0.02, hip + 0.56, z))
		var A := Geo.Birlestirici.new()
		A.ekle(Geo.cap(0.065, 0.34), coat, Vector3(0, -0.2, 0))
		A.ekle(Geo.sph(0.065, 1, 1, 1, 10, 8), SKIN, Vector3(0, -0.44, 0))
		if tip == "simit" and z > 0:
			A.ekle(Geo.torus(0.09, 0.035, TAU, 8, 16), "#b5651d", Vector3(0, -0.52, 0), Vector3(0, PI / 2, 0))
		_mi(A.mesh(), mats.fg, a)
		e.arms.append(a)
	if tip == "berber":
		var sc := _dugum(e.arms[0], Vector3(0, -0.5, 0))
		for k in 2:
			e.blades.append(_p(Geo.rbox(0.2, 0.025, 0.03, 0.01, 1), "#9aa5b1", "fg", sc, Vector3(0.1, 0, 0)))
	return e

func _esnaf_poz(e: Esnaf, state: String, t: float, yon: float) -> void:
	e.turn.rotation.y = -PI / 2 + yon * 0.35   # yüz kameraya, hafif amcaya
	e.body.position = Vector3.ZERO
	e.body.rotation = Vector3.ZERO
	e.head.rotation = Vector3.ZERO
	var aR: Node3D = e.arms[0]
	var aL: Node3D = e.arms[1]
	aR.rotation = Vector3(0, 0, 0.15)
	aL.rotation = Vector3(0, 0, 0.1)
	var eye_s := 1.0
	var eye_y := 1.0
	var agiz := false
	var agiz_s := 1.0
	match state:
		"greet":
			aR.rotation.z = 2.6 + sin(t * 14.0) * 0.35; eye_y = 0.7
		"warn":
			aR.rotation.z = 1.5; aL.rotation.z = 1.4; agiz = true; agiz_s = 0.6
		"shock":
			e.body.position.y = maxf(0.0, sin(minf(t, 0.5) / 0.5 * PI)) * 0.3
			aR.rotation.z = 2.9; aL.rotation.z = 2.9; eye_s = 1.6; agiz = true; agiz_s = 1.3
		"laugh":
			e.body.position.x = sin(t * 30.0) * 0.02
			e.head.rotation.z = 0.25 + sin(t * 22.0) * 0.08
			aR.rotation.z = 0.7; aL.rotation.z = 0.7; eye_y = 0.25; agiz = true; agiz_s = 1.4
		"clap":
			var c := absf(sin(t * 12.0))
			aR.rotation = Vector3(-0.35 - 0.25 * c, 0, 1.4); aL.rotation = Vector3(0.35 + 0.25 * c, 0, 1.4)
			eye_y = 0.35; agiz = true; agiz_s = 0.8
		_:
			e.body.position.y = sin(t * 2.0) * 0.006
			if e.tip == "berber":
				aR.rotation.z = 1.2
				e.blades[0].rotation.y = 0.3 * absf(sin(t * 8.0)); e.blades[1].rotation.y = -0.3 * absf(sin(t * 8.0))
			if e.tip == "simit": aR.rotation.z = 0.9
			if e.tip == "kahve": aR.rotation.z = 1.25
	for g in e.eyes:
		g.scale = Vector3(eye_s, eye_s * eye_y, eye_s)
	e.mouth.visible = agiz
	e.mouth.scale = Vector3.ONE * agiz_s
	e.smile.visible = not agiz

# ---------- Dükkânlar ----------
const GOODS := ["#e63946", "#f4a261", "#2a9d8f", "#e9c46a", "#457b9d", "#8ac926"]
var dukkan_obj := {}           # Dukkan -> {grp, esnaf: [[Esnaf, sabit_yon]]}

func _cay(M: Geo.Birlestirici, x: float, y: float, z: float) -> void:
	M.ekle(Geo.cyl(0.035, 0.028, 0.1, 12), "#c1440e", Vector3(x, y + 0.05, z))
	M.ekle(Geo.cyl(0.06, 0.06, 0.012, 14), "#dddddd", Vector3(x, y, z))

func _dukkan_kur(s) -> Dictionary:
	var D: Dictionary = Oyun.SHOP_TYPES[s.tip]
	var w: float = s.w
	var g := _dugum(self, Vector3(s.x + w / 2.0, 0, SHOP_Z))
	var o := {"grp": g, "esnaf": []}
	var M := Geo.Birlestirici.new()
	M.ekle(Geo.rbox(w, 2.6, 0.5, 0.1, 2), D.wall, Vector3(0, 1.3, 0))
	M.ekle(Geo.rbox(w * 0.84, 0.48, 0.16, 0.06, 2), "#1f2a44", Vector3(0, 2.3, 0.3))
	M.ekle(Geo.rbox(w * 0.96, 0.1, 0.12, 0.04, 2), D.band, Vector3(0, 1.98, 0.3))   # tabela altı renkli şerit
	var vx := -w * 0.2
	var vw := w * 0.5
	M.ekle(Geo.rbox(vw + 0.16, 1.35, 0.1, 0.04, 2), "#fbf1dc", Vector3(vx, 0.95, 0.25))   # vitrin kasası
	M.ekle(Geo.rbox(vw, 1.15, 0.08, 0.03, 2), "#34414f", Vector3(vx, 0.95, 0.28))        # koyu iç mekân
	M.ekle(Geo.rbox(vw, 0.05, 0.05, 0.01, 1), "#fbf1dc", Vector3(vx, 0.93, 0.34))
	M.ekle(Geo.rbox(0.12, 0.42, 0.02, 0.01, 1), "#6b8299", Vector3(vx - vw / 2 + 0.16, 1.28, 0.33), Vector3(0, 0, -0.5))
	match s.tip:
		"bakkal":
			for r in 3:
				M.ekle(Geo.rbox(vw - 0.1, 0.04, 0.12, 0.02, 1), "#9c6b3c", Vector3(vx, 0.5 + r * 0.36, 0.33))
				for k in 5:
					M.ekle(Geo.rbox(0.13, 0.2, 0.1, 0.03, 1), GOODS[(k + r * 2) % 6], Vector3(vx - vw / 2 + 0.15 + k * (vw - 0.3) / 4, 0.63 + r * 0.36, 0.36))
		"manav":
			for k in 10:
				M.ekle(Geo.sph(0.08, 1, 1, 1, 10, 8), GOODS[[0, 5, 1][k % 3]], Vector3(vx - vw / 2 + 0.15 + (k % 5) * (vw - 0.3) / 4, 1.15 if k < 5 else 0.7, 0.36))
		"kahve":
			for k in 4:
				_cay(M, vx - vw / 2 + 0.15 + k * (vw - 0.3) / 3, 0.85, 0.36)
		"simit":
			for k in 6:
				M.ekle(Geo.torus(0.1, 0.035, TAU, 8, 16), "#b5651d", Vector3(vx - vw / 2 + 0.2 + (k % 3) * (vw - 0.4) / 2, 1.2 if k < 3 else 0.8, 0.36))
		_:
			M.ekle(Geo.rbox(vw * 0.6, 0.5, 0.12, 0.05, 2), "#7a4a2a", Vector3(vx, 0.7, 0.36))
			M.ekle(Geo.sph(0.22, 1, 1.2, 0.2), "#e8f2fb", Vector3(vx, 1.2, 0.33))
	# kapı
	M.ekle(Geo.rbox(0.7, 1.8, 0.1, 0.05, 2), "#6b4226", Vector3(w * 0.3, 0.9, 0.27))
	M.ekle(Geo.rbox(0.45, 0.6, 0.1, 0.04, 2), "#34414f", Vector3(w * 0.3, 1.35, 0.3))
	M.ekle(Geo.sph(0.04, 1, 1, 1, 8, 6), "#e8c27a", Vector3(w * 0.3 + 0.25, 0.9, 0.34))
	if s.tip == "berber":
		M.ekle(Geo.sph(0.08, 1, 1, 1, 10, 8), "#d62828", Vector3(w * 0.08, 1.7, 0.35))
		_mi(Geo.tek(Geo.cyl(0.07, 0.07, 0.7, 16), "#ffffff", "direk"), mats.berber, g, Vector3(w * 0.08, 1.3, 0.35))
	# dükkân önü
	var kx: float = Oyun.keeper_x(s) - (s.x + w / 2.0)
	if s.tip == "manav":
		for k in 2:
			var cx := -w * 0.3 + k * 0.48
			M.ekle(Geo.rbox(0.42, 0.25, 0.34, 0.03, 2), "#c69c6d", Vector3(cx, 0.13, 0.55))
			for j in 6:
				M.ekle(Geo.sph(0.065, 1, 1, 1, 10, 8), "#f39c12" if k else "#e63946", Vector3(cx - 0.13 + (j % 3) * 0.13, 0.3, 0.48 + (j / 3) * 0.13))
	if s.tip == "simit":
		M.ekle(Geo.rbox(0.6, 0.12, 0.4, 0.03, 2), "#c9a36b", Vector3(-w * 0.25, 0.8, 0.55))
		for q in [[-0.25, -0.15], [0.25, -0.15], [-0.25, 0.15], [0.25, 0.15]]:
			M.ekle(Geo.cap(0.02, 0.7, 8), "#8b5a2b", Vector3(-w * 0.25 + q[0], 0.4, 0.55 + q[1]))
		for k in 5:
			M.ekle(Geo.torus(0.08, 0.03, TAU, 8, 14), "#b5651d", Vector3(-w * 0.25 - 0.2 + k * 0.1, 0.9, 0.55), Vector3(PI / 2, 0, 0))
	if s.tip == "kahve":
		var tx := -w * 0.08
		M.ekle(Geo.cyl(0.3, 0.3, 0.05, 20), "#8b5a2b", Vector3(tx, 0.72, 0.55))
		M.ekle(Geo.cap(0.03, 0.62, 8), "#6b4226", Vector3(tx, 0.36, 0.55))
		M.ekle(Geo.rbox(0.34, 0.05, 0.24, 0.02, 1), "#d4a373", Vector3(tx, 0.77, 0.55))
		_cay(M, tx - 0.2, 0.75, 0.62); _cay(M, tx + 0.2, 0.75, 0.48)
		var k2 := _esnaf_kur("kahve", 1)
		g.add_child(k2.root); k2.root.position = Vector3(tx - 0.55, 0, 0.55)
		o.esnaf.append([k2, 0.9])
	_mi(M.mesh(), mats.mid, g)
	# tabela yazısı
	var lb := Label3D.new()
	lb.text = D.sign
	lb.font = font
	lb.font_size = 96
	lb.pixel_size = 0.0034
	lb.outline_size = 0
	lb.modulate = Color("#ffd166")
	lb.shaded = false
	lb.double_sided = false
	lb.alpha_cut = Label3D.ALPHA_CUT_DISCARD
	lb.position = Vector3(0, 2.29, 0.39)
	var olc := minf(1.0, (w * 0.74) / maxf(0.01, font.get_string_size(D.sign, HORIZONTAL_ALIGNMENT_LEFT, -1, 96).x * lb.pixel_size))
	lb.scale = Vector3.ONE * olc
	g.add_child(lb)
	var k1 := _esnaf_kur(s.tip)
	g.add_child(k1.root); k1.root.position = Vector3(kx, 0, 0.55)
	o.esnaf.append([k1, null])
	return o

func _dukkanlar_guncelle(cam_x: float, amca_x: float) -> void:
	var tut := {}
	for s in oyun.shops:
		if s.x > cam_x + 11.0 or s.x + s.w < cam_x - 9.0: continue
		tut[s] = true
		if not dukkan_obj.has(s):
			dukkan_obj[s] = _dukkan_kur(s)
		var yon := -1.0 if amca_x < Oyun.keeper_x(s) else 1.0
		for ke in dukkan_obj[s].esnaf:
			var sabit = ke[1]
			_esnaf_poz(ke[0], s.state, s.react + (0.15 if sabit != null else 0.0), sabit if sabit != null else yon)
	for s in dukkan_obj.keys():
		if not tut.has(s):
			dukkan_obj[s].grp.queue_free(); dukkan_obj.erase(s)

# ---------- Tehlikeler ----------
var tehlike_obj := {}

func _uyari_cerceve(g: Node3D, w: float) -> MeshInstance3D:
	var M := Geo.Birlestirici.new()
	var parca := Geo.rbox(0.07, 0.015, 0.035, 0.007, 1)
	var ekle := func(x0: float, z0: float, x1: float, z1: float) -> void:
		var l := Vector2(x1 - x0, z1 - z0).length()
		var n := maxi(2, roundi(l / 0.14))
		for k in n:
			var t := (k + 0.25) / n
			M.ekle(parca, "#ffffff", Vector3(x0 + (x1 - x0) * t, 0.012, z0 + (z1 - z0) * t), Vector3(0, -atan2(z1 - z0, x1 - x0), 0))
	var a := -0.04
	var b := w + 0.04
	ekle.call(a, -0.64, b, -0.64); ekle.call(b, -0.64, b, 0.64); ekle.call(b, 0.64, a, 0.64); ekle.call(a, 0.64, a, -0.64)
	return _mi(M.mesh(), mats.uyari, g, Vector3.ZERO, false)

func _temas(g: Node3D, x: float, w: float, d: float) -> MeshInstance3D:
	var m := _mi(Geo.tek(Geo.cyl(0.5, 0.5, 0.002, 28), "#ffffff", "temas"), mats.temas, g, Vector3(x, 0.004, 0.05), false)
	m.scale = Vector3(w, 1, d)
	return m

func _tehlike_kur(h) -> Dictionary:
	var g := _dugum(self, Vector3(h.x, 0, 0))
	var o := {"grp": g}
	var tohum: int = h.tohum
	var r := func() -> float:
		tohum = (tohum * 16807) % 2147483647
		return float(tohum) / 2147483647.0
	o.warn = _uyari_cerceve(g, h.w)
	var w: float = h.w
	match h.tip:
		"crack":
			var M := Geo.Birlestirici.new()
			M.ekle(Geo.rbox(snappedf(w, 0.01), 0.02, 1.28, 0.005, 1), "#120e0c", Vector3(w / 2, 0.006, 0))
			var n := maxi(2, roundi(w / 0.12))
			var pw := w / n
			for i in n:
				for j in 3:
					M.ekle(Geo.rbox(snappedf(pw * 0.86, 0.005), 0.06, 0.36, 0.02, 2), ["#8c806b", "#9a8c74", "#85796a"][(i + j) % 3],
						Vector3(pw * (i + 0.5), 0.012, -0.43 + j * 0.43), Vector3((r.call() - 0.5) * 0.25, (r.call() - 0.5) * 0.4, (r.call() - 0.5) * 0.25))
			_mi(M.mesh(), mats.fgf, g, Vector3.ZERO, false)
		"banana":
			_temas(g, w / 2, w * 1.1, 0.42)
			var peel := _dugum(g, Vector3(w / 2, 0.05, 0.05))
			var M := Geo.Birlestirici.new()
			for a in [-1.0, 0.1, 1.1]:
				var kol := Transform3D(Basis(Vector3.UP, a), Vector3.ZERO)
				M.ekle_x(Geo.cap(0.045, 0.16, 10), "#ffd21f", kol * Transform3D(Basis(Vector3.BACK, PI / 2 - 0.25), Vector3(0.13, 0, 0)))
				M.ekle_x(Geo.sph(0.02, 1, 1, 1, 8, 6), "#4a3418", kol * Transform3D(Basis.IDENTITY, Vector3(0.24, 0.03, 0)))
			M.ekle(Geo.sph(0.07, 1, 0.8, 1, 12, 8), "#fff3b0")
			M.ekle(Geo.cap(0.025, 0.07, 8), "#4a3418", Vector3(-0.05, 0.05, 0), Vector3(0, 0, 0.8))
			_mi(M.mesh(), mats.fgf, peel)
			o.peel = peel
		"puddle":
			var p1: float = r.call() * 6.0
			var p2: float = r.call() * 6.0
			var M := Geo.Birlestirici.new()
			M.ekle(Geo.leke(w, 1.15, 0.02, p1, p2), "#2a6fc0", Vector3(w / 2, 0.022, 0))
			M.ekle(Geo.leke(w * 1.04, 1.2, 0.016, p1, p2), "#1d4f80", Vector3(w / 2, 0.014, 0))
			_mi(M.mesh(), mats.fgf, g, Vector3.ZERO, false)
			o.ripples = []
			for k in 2:
				var rg := _mi(Geo.tek(Geo.torus(0.1, 0.012, TAU, 6, 24), "#ffffff", "halka"), _saydam(Color.WHITE, 0.6), g,
					Vector3(w * (0.35 + k * 0.3), 0.026, (k - 0.5) * 0.3), false)
				rg.rotation.x = PI / 2
				o.ripples.append(rg)
		"cat":
			o.shadow = _temas(g, w / 2, w * 1.1, 0.62)
			var c := _dugum(g, Vector3(w / 2, 0, 0.05))
			o.cat = c
			var M := Geo.Birlestirici.new()
			M.ekle(Geo.sph(0.28, 1.25, 0.55, 0.9), "#f08a24", Vector3(0, 0.16, 0))
			for k in [-1, 0, 1]:
				M.ekle(Geo.cap(0.03, 0.2, 8), "#b85c12", Vector3(k * 0.13, 0.3, 0), Vector3(PI / 2, 0, 0))
			M.ekle(Geo.torus(0.22, 0.045, PI * 1.1, 8, 20), "#f08a24", Vector3(-0.15, 0.06, 0.12), Vector3(PI / 2, 0, 2.2))
			_mi(M.mesh(), mats.fgf, c)
			var hd := _dugum(c, Vector3(0.3, 0.2, 0.12))
			var Hm := Geo.Birlestirici.new()
			Hm.ekle(Geo.sph(0.15, 1, 1, 1, 14, 10), "#f08a24")
			for z in [-0.08, 0.08]:
				Hm.ekle(Geo.cyl(0.0, 0.06, 0.13, 12), "#f08a24", Vector3(-0.01, 0.14, z), Vector3(0.3 if z > 0 else -0.3, 0, 0))
			Hm.ekle(Geo.sph(0.025, 1, 1, 1, 8, 6), "#e46a8a", Vector3(0.15, -0.03, 0))
			_mi(Hm.mesh(), mats.fgf, hd)
			o.sleep = [_p(Geo.sph(0.03, 1, 0.25, 1, 8, 6), "#3b2a1a", "detay", hd, Vector3(0.12, 0.03, -0.05), Vector3.ZERO, false),
				_p(Geo.sph(0.03, 1, 0.25, 1, 8, 6), "#3b2a1a", "detay", hd, Vector3(0.12, 0.03, 0.05), Vector3.ZERO, false)]
			o.wake = []
			for z in [-0.055, 0.055]:
				var e := _dugum(hd, Vector3(0.12, 0.04, z))
				_p(Geo.sph(0.045, 1, 1, 1, 10, 8), "#ffffff", "detay", e, Vector3.ZERO, Vector3.ZERO, false)
				_p(Geo.sph(0.022, 1, 1, 1, 8, 6), "#111111", "detay", e, Vector3(0.035, 0, 0), Vector3.ZERO, false)
				e.visible = false
				o.wake.append(e)
	return o

func _tehlikeler_guncelle(cam_x: float, t: float, front_x: float, oynuyor: bool) -> void:
	var tut := {}
	mats.uyari.set_shader_parameter("opaklik", 0.35 + 0.3 * sin(t * 6.0))
	for h in oyun.hazards:
		if h.x > cam_x + 11.0 or h.x + h.w < cam_x - 9.0: continue
		tut[h] = true
		if not tehlike_obj.has(h):
			tehlike_obj[h] = _tehlike_kur(h)
		var o: Dictionary = tehlike_obj[h]
		var d: float = h.x - front_x
		o.warn.visible = oynuyor and d > -0.2 and d < 2.4
		if o.has("peel") and h.hit:
			var ht: float = h.hit_t
			o.peel.position = Vector3(h.w / 2 + ht * 2.2, maxf(0.05, 0.05 + 2.2 * ht - 4.9 * ht * ht), 0.05)
			o.peel.rotation = Vector3(ht * 9.0, ht * 5.0, ht * 14.0)
		if o.has("ripples"):
			for k in o.ripples.size():
				var p := fmod(t * 0.7 + k * 0.5, 1.0)
				o.ripples[k].scale = Vector3.ONE * (0.5 + p * 2.5)
				o.ripples[k].material_override.set_shader_parameter("opaklik", 0.7 * (1.0 - p))
		if o.has("cat"):
			if h.hit:
				var ht: float = h.hit_t
				o.cat.position = Vector3(h.w / 2 + ht * 3.5, maxf(0.0, 3.0 * ht - 4.9 * ht * ht), 0.05)
				o.cat.rotation.z = minf(0.6, ht * 2.0)
				o.shadow.visible = false
				for e in o.sleep: e.visible = false
				for e in o.wake: e.visible = true
			else:
				o.cat.scale.y = 1.0 + sin(t * 2.0) * 0.03
	for h in tehlike_obj.keys():
		if not tut.has(h):
			tehlike_obj[h].grp.queue_free(); tehlike_obj.erase(h)

# ---------- Amca ----------
var A := {}
const SHIRT := "#9cc3e6"
const VEST := "#6e4526"
const PANT := "#34445f"
const PANT_D := "#29364c"

func _kemik(r: float, l: float, renk: String, mat := "fg") -> MeshInstance3D:
	var m := _p(Geo.cap(r, l), renk, mat, self)
	m.set_meta("len", l + 2.0 * r)
	return m

func _amca_kur() -> void:
	A.uaF = _kemik(0.085, 0.15, SHIRT); A.faF = _kemik(0.072, 0.15, SKIN)
	A.uaB = _kemik(0.085, 0.15, "#7fa6c9"); A.faB = _kemik(0.072, 0.15, "#d9a865")
	A.handF = _p(Geo.sph(0.085, 1, 1.1, 0.9, 12, 10), SKIN, "fg", self)
	A.handB = _p(Geo.sph(0.085, 1, 1.1, 0.9, 12, 10), "#d9a865", "fg", self)
	# bacaklar fiziksel olarak sabit: 0 = uzak (koyu), 1 = yakın; rol (basan/salınan) her adımda değişir
	A.legs = []
	for i in 2:
		var dark := i == 0
		var ft := _dugum(self)
		var S := Geo.Birlestirici.new()
		S.ekle(Geo.sph(0.075, 1.6, 0.6, 0.9, 14, 8), "#d9a865" if dark else SKIN, Vector3(0.06, 0, 0))
		S.ekle(Geo.rbox(0.32, 0.04, 0.16, 0.018, 2), "#5c3a1c", Vector3(0.06, -0.06, 0))
		S.ekle(Geo.rbox(0.16, 0.06, 0.17, 0.03, 2), "#7f5226" if dark else "#9b6530", Vector3(0.1, -0.005, 0))
		_mi(S.mesh(), mats.fg, ft)
		A.legs.append({"th": _kemik(0.105, 0.28, PANT_D if dark else PANT), "sh": _kemik(0.095, 0.3, PANT_D if dark else PANT),
			"ft": ft, "z": -0.11 if dark else 0.11})
	# gövde
	A.torso = _dugum(self)
	var T := Geo.Birlestirici.new()
	T.ekle(Geo.cap(0.2, 0.3), VEST, Vector3(-0.02, 0.3, 0))
	T.ekle(Geo.sph(0.21, 1, 1.05, 0.95), SHIRT, Vector3(0.06, 0.22, 0))
	T.ekle(Geo.sph(0.11, 1.3, 0.35, 1.3, 14, 8), "#e8f2fb", Vector3(0.06, 0.58, 0))
	T.ekle(Geo.torus(0.205, 0.03, TAU, 6, 28), "#2b1c10", Vector3(0.02, 0.05, 0), Vector3(PI / 2, 0, 0))
	T.ekle(Geo.rbox(0.05, 0.06, 0.08, 0.015, 1), "#e8c27a", Vector3(0.24, 0.05, 0))
	T.ekle(Geo.cap(0.07, 0.08), "#e8b277", Vector3(0.02, 0.64, 0))
	_mi(T.mesh(), mats.fg, A.torso)
	var Td := Geo.Birlestirici.new()
	for k in 3:
		Td.ekle(Geo.sph(0.018, 1, 1, 1, 8, 6), "#f4f4f4", Vector3(0.26 - k * 0.02, 0.38 - k * 0.11, 0))
	Td.ekle(Geo.torus(0.06, 0.008, PI, 5, 12), "#e8c27a", Vector3(0.12, 0.2, 0.17), Vector3(0, 0, PI))   # saat zinciri
	_mi(Td.mesh(), mats.detay, A.torso, Vector3.ZERO, false)
	# kafa
	A.head = _dugum(self)
	A.head.scale = Vector3.ONE * 1.2   # çizgi film oranı: büyük kafa
	A.face = _dugum(A.head)
	var F: Node3D = A.face
	var Hm := Geo.Birlestirici.new()
	var ten := Color(SKIN); ten.a = 0.5
	Hm.ekle(Geo.sph(0.23, 1, 1.02, 0.95, 22, 16), ten)
	var burun := Color("#e3a06a"); burun.a = 0.5
	Hm.ekle(Geo.sph(0.095, 1.1, 1, 1, 14, 10), burun, Vector3(0.24, -0.03, 0))
	var kulak := Color("#eab27a"); kulak.a = 0.5
	for z in [0.22, -0.22]:
		Hm.ekle(Geo.sph(0.06, 0.8, 1.2, 0.6, 10, 8), kulak, Vector3(-0.03, 0, z))
	Hm.ekle(Geo.sph(0.12, 1, 1.3, 1.6, 14, 10), "#d9d9d9", Vector3(-0.12, -0.02, 0))
	# kasket
	Hm.ekle(Geo.sph(0.25, 1.05, 0.5, 1), "#5a5a5a", Vector3(-0.02, 0.19, 0))
	Hm.ekle(Geo.rbox(0.22, 0.03, 0.34, 0.015, 2), "#444444", Vector3(0.22, 0.15, 0), Vector3(0, 0, -0.15))
	Hm.ekle(Geo.sph(0.03, 1, 1, 1, 8, 6), "#444444", Vector3(-0.02, 0.31, 0))
	_mi(Hm.mesh(), mats.yuz, F)
	var Cm := Geo.Birlestirici.new()   # yanaklar
	for z in [0.16, -0.16]:
		Cm.ekle(Geo.sph(0.05, 1, 0.8, 0.5, 10, 8), "#ec8a7a", Vector3(0.13, -0.08, z))
	_mi(Cm.mesh(), mats.detay, F, Vector3.ZERO, false)
	A.mus = _dugum(F, Vector3(0.19, -0.1, 0))
	var Mm := Geo.Birlestirici.new()
	Mm.ekle(Geo.sph(0.1, 0.8, 0.45, 1.25, 14, 8), "#4a4a4a", Vector3(0, 0, -0.08), Vector3(0.35, 0, 0))
	Mm.ekle(Geo.sph(0.1, 0.8, 0.45, 1.25, 14, 8), "#4a4a4a", Vector3(0, 0, 0.08), Vector3(-0.35, 0, 0))
	_mi(Mm.mesh(), mats.fgf, A.mus)
	A.mouthO = _p(Geo.sph(0.055, 0.6, 1, 1, 10, 8), "#6b1f1f", "detay", F, Vector3(0.18, -0.2, 0), Vector3.ZERO, false)
	A.smile = _p(Geo.torus(0.06, 0.018, PI, 6, 12), "#6b1f1f", "detay", F, Vector3(0.19, -0.19, 0), Vector3(0, PI / 2, PI), false)
	A.teeth = _p(Geo.rbox(0.04, 0.05, 0.15, 0.015, 1), "#ffffff", "detay", F, Vector3(0.2, -0.19, 0), Vector3.ZERO, false)
	A.tongue = _p(Geo.sph(0.04, 0.8, 0.5, 1, 10, 6), "#e46a8a", "detay", F, Vector3(0.21, -0.22, 0.05), Vector3.ZERO, false)
	A.eyes = []; A.brows = []; A.xEyes = []
	for z in [-0.09, 0.09]:
		var e := _dugum(F, Vector3(0.17, 0.07, z * 1.15))
		_p(Geo.sph(0.07, 0.8, 1, 1, 14, 10), "#ffffff", "detay", e, Vector3.ZERO, Vector3.ZERO, false)
		e.set_meta("pu", _p(Geo.sph(0.04, 1, 1, 1, 10, 8), "#1d140d", "detay", e, Vector3(0.05, 0, 0), Vector3.ZERO, false))
		A.eyes.append(e)
		A.brows.append(_p(Geo.cap(0.028, 0.1, 8), "#7a7a7a", "detay", F, Vector3(0.2, 0.16, z), Vector3(PI / 2, 0, 0)))
		var x := _dugum(F, Vector3(0.21, 0.06, z))
		_p(Geo.cap(0.014, 0.09, 6), "#26221f", "detay", x, Vector3.ZERO, Vector3(0.8, 0, 0), false)
		_p(Geo.cap(0.014, 0.09, 6), "#26221f", "detay", x, Vector3.ZERO, Vector3(-0.8, 0, 0), false)
		A.xEyes.append(x)
	A.vein = _p(Geo.torus(0.03, 0.009, TAU, 5, 12), "#c0392b", "detay", F, Vector3(0.12, 0.2, 0.12), Vector3.ZERO, false)
	A.sweat = []
	for k in 3:
		A.sweat.append(_p(Geo.sph(0.025, 0.8, 1.3, 0.8, 8, 6), "#8fd3ff", "detay", A.head, Vector3.ZERO, Vector3.ZERO, false))
	A.stars = []
	for k in 3:
		A.stars.append(_p(Geo.yildiz(0.08, 0.035, 0.025), "#ffd93b", "fgf", self, Vector3.ZERO, Vector3.ZERO, false))
	# file + tespih
	A.bag = _dugum(self)
	var Bm := Geo.Birlestirici.new()
	for q in [[-0.05, 0, 0.03], [0.05, 0.01, -0.02], [0, 0.08, 0], [0, -0.07, 0.02]]:
		Bm.ekle(Geo.sph(0.06, 1, 1, 1, 10, 8), "#f39c12", Vector3(q[0], q[1], q[2]))
	Bm.ekle(Geo.cap(0.03, 0.35, 10), "#5fae4d", Vector3(0.06, 0.18, 0), Vector3(0, 0, -0.4))
	Bm.ekle(Geo.cap(0.032, 0.08, 10), "#f3f0e0", Vector3(0, 0.03, 0), Vector3(0, 0, -0.4))
	_mi(Bm.mesh(), mats.fg, A.bag)
	var Nm := Geo.Birlestirici.new()   # file ağı: kırmızı halkalar
	for q in [Vector3(PI / 2, 0, 0), Vector3(0, 0, 0), Vector3(0, PI / 2, 0), Vector3(PI / 2, 0.8, 0), Vector3(PI / 2, -0.8, 0)]:
		Nm.ekle(Geo.torus(0.13, 0.008, TAU, 4, 20), "#d62828", Vector3.ZERO, q)
	_mi(Nm.mesh(), mats.detay, A.bag, Vector3.ZERO, false)
	A.bagCord = _kemik(0.008, 0.2, "#d62828", "detay")
	A.tespih = _p(Geo.torus(0.08, 0.016, TAU, 6, 18), "#8e2b2b", "fg", self)
	A.tassel = _p(Geo.sph(0.025, 1, 1, 1, 8, 6), "#c99b3b", "detay", self, Vector3.ZERO, Vector3.ZERO, false)

func _kemik_koy(m: MeshInstance3D, a: Vector2, b: Vector2, z: float) -> void:
	var d := b - a
	var l := maxf(d.length(), 1e-4)
	var ang := atan2(d.y, d.x) - PI / 2.0
	m.transform = Transform3D(Basis(Vector3.BACK, ang) * Basis.from_scale(Vector3(1, l / float(m.get_meta("len")) + 0.15, 1)),
		Vector3((a.x + b.x) / 2.0, (a.y + b.y) / 2.0, z))

func _yuz(ex: String, t: float) -> void:
	var blink := ex == "calm" and fmod(t, 3.7) < 0.12
	for e in A.eyes:
		e.visible = ex != "dizzy"
		var sy := 0.08 if blink else (0.12 if ex == "strain" else (0.3 if ex == "relief" else (1.4 if ex == "shock" else 1.0)))
		var s := 1.3 if ex == "shock" else 1.0
		e.scale = Vector3(1.25 * s, 1.25 * sy * s, 1.25 * s)
		e.get_meta("pu").position = Vector3(0.05, -0.035 if ex == "worried" else 0.0, 0)
	for x in A.xEyes: x.visible = ex == "dizzy"
	for i in 2:
		var b: MeshInstance3D = A.brows[i]
		var s := 1.0 if i else -1.0
		b.position.y = 0.23 if ex == "shock" else (0.13 if ex in ["focus", "strain"] else (0.18 if ex == "worried" else 0.16))
		var egim := -0.45 if ex == "focus" else (0.5 if ex == "strain" else (0.45 if ex == "worried" else 0.0))
		b.rotation = Vector3(PI / 2 + egim * s, 0, 0)
	A.mouthO.visible = ex == "shock"
	A.smile.visible = ex == "relief"
	A.teeth.visible = ex == "strain"
	A.tongue.visible = ex == "focus" or ex == "dizzy"
	A.vein.visible = ex == "strain"
	A.mus.position.y = -0.1 + (sin(t * 40.0) * 0.008 if ex == "strain" else 0.0)
	var red := 0.45 + 0.1 * sin(t * 20.0) if ex == "strain" else (0.2 if ex == "dizzy" else 0.0)
	mats.yuz.set_shader_parameter("kizar", red)

func _amca_guncelle(p: Dictionary, ex: String, t: float) -> void:
	for i in 2:
		var L: Dictionary = A.legs[i]
		var f := i == oyun.front_idx
		var knee: Vector2 = p.kneeF if f else p.kneeB
		var ank: Vector2 = p.ankF if f else p.ankB
		_kemik_koy(L.th, p.hip, knee, L.z)
		_kemik_koy(L.sh, knee, ank, L.z)
		L.ft.position = Vector3(ank.x, ank.y, L.z)
		L.ft.rotation.z = p.footAngF if f else p.footAngB
	_kemik_koy(A.uaB, p.shoulder, p.elbowB, -0.31); _kemik_koy(A.faB, p.elbowB, p.handB, -0.31)
	_kemik_koy(A.uaF, p.shoulder, p.elbowF, 0.31); _kemik_koy(A.faF, p.elbowF, p.handF, 0.31)
	A.handF.position = Vector3(p.handF.x, p.handF.y, 0.31)
	A.handB.position = Vector3(p.handB.x, p.handB.y, -0.31)
	var ta := atan2(p.neck.x - p.hip.x, p.neck.y - p.hip.y)
	A.torso.position = Vector3(p.hip.x, p.hip.y, 0)
	A.torso.rotation.z = -ta
	var ha := atan2(p.head.x - p.neck.x, p.head.y - p.neck.y)
	A.head.position = Vector3(p.head.x + sin(ha) * 0.05, p.head.y + cos(ha) * 0.05, 0)
	A.head.rotation = Vector3(0, 0, -ha)
	A.face.rotation.y = -0.3 if p.falling else -0.8   # yüz biraz kameraya dönük
	_yuz(ex, t)
	for k in 3:
		var s: MeshInstance3D = A.sweat[k]
		s.visible = ex == "strain"
		var q := fmod(t * 1.6 + k * 0.33, 1.0)
		s.position = Vector3(-0.18 - k * 0.04, 0.12 - q * 0.35, 0.15 + k * 0.06)
	for k in 3:
		var s: MeshInstance3D = A.stars[k]
		s.visible = ex == "dizzy"
		var a := t * 4.0 + k * 2.1
		s.position = Vector3(p.head.x + cos(a) * 0.32, p.head.y + 0.32, sin(a) * 0.32)
		s.rotation = Vector3(0, a, 0)
	var hf: Vector2 = p.handF
	var b: Vector2 = oyun.bag if oyun.bag_ok else hf + Vector2(0, -0.24)
	A.bag.position = Vector3(b.x, b.y - 0.04, 0.42)   # bacağın önünde dursun
	A.bag.rotation.z = clampf(atan2(b.x - hf.x, hf.y - b.y) * 0.8, -1.0, 1.0)
	_kemik_koy(A.bagCord, hf, Vector2(b.x, b.y + 0.08), 0.37)
	var hb: Vector2 = p.handB
	A.tespih.position = Vector3(hb.x + sin(t * 3.0) * 0.02, hb.y - 0.1, -0.33)
	A.tespih.rotation = Vector3(0, 0, sin(t * 3.0) * 0.3)
	A.tassel.position = Vector3(hb.x + sin(t * 3.0) * 0.04, hb.y - 0.21, -0.33)

## Testler için: ayak konumları (fiziksel bacak sırası)
func ayaklar() -> Array:
	return A.legs.map(func(L): return L.ft.position)

# ---------- Parçacıklar ----------
var havuz: Array = []
func _parcacik_kur() -> void:
	for i in 40:
		var m := _mi(Geo.tek(Geo.sph(1.0, 1, 1, 1, 10, 8), "#ffffff", "parcacik"), _saydam(Color.WHITE, 1.0), self, Vector3(0, -5, 0), false)
		m.visible = false
		havuz.append(m)

func _parcacik_guncelle() -> void:
	var k := 0
	for p in oyun.particles:
		if p.screen or k >= havuz.size(): continue
		var m: MeshInstance3D = havuz[k]
		k += 1
		m.visible = true
		m.position = Vector3(p.x, p.y, p.z)
		m.scale = Vector3.ONE * p.r
		var mat: ShaderMaterial = m.material_override
		mat.set_shader_parameter("renk", p.color)
		mat.set_shader_parameter("opaklik", minf(1.0, p.life * 2.0) * (0.7 if p.dust else 1.0))
	while k < havuz.size():
		havuz[k].visible = false; k += 1

# ---------- Kare ----------
func ciz(pose: Dictionary, ex: String, t: float, cam_x: float, shake: float, ilk := false) -> void:
	_kaldirim_guncelle(cam_x)
	_evler_guncelle(cam_x, ilk)
	_gok_guncelle(cam_x, t)
	serit.position.x = cam_x
	for i in cizgiler.size():
		cizgiler[i].position.x = floor(cam_x / 2.0) * 2.0 - 6.0 + i * 2.0
	_dukkanlar_guncelle(cam_x, pose.hip.x)
	_tehlikeler_guncelle(cam_x, t, oyun.front(), oyun.mode == "play")
	_amca_guncelle(pose, ex, t)
	_parcacik_guncelle()
	var sx := (randf() - 0.5) * shake * 0.08 if shake > 0.0 else 0.0
	var sy := (randf() - 0.5) * shake * 0.08 if shake > 0.0 else 0.0
	kamera.look_at_from_position(Vector3(cam_x + 1.15 + sx, 3.3 + sy, 7.9), Vector3(cam_x + 0.9, 2.6, 0))
	gunes.look_at_from_position(Vector3(cam_x + 3, 7, 5), Vector3(cam_x + 1, 0, 0))

## Dünya → ekran (arayüz koordinatı)
func yansit(x: float, y: float, z := 0.0) -> Vector2:
	return kamera.unproject_position(Vector3(x, y, z))
