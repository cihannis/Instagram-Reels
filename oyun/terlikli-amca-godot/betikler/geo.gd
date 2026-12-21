## Kodla geometri: yuvarlatılmış kutu, küre, kapsül, silindir, simit, çatı...
## Her parça {v, n, t, i} döner: konum, normal, kontur yönü (yumuşatılmış normal), üçgen indisleri.
## Birlestirici parçaları renk + dönüşümle tek ArrayMesh'e pişirir (telefonda az çizim çağrısı).
class_name Geo
extends RefCounted

static var _onbellek := {}

static func _al(key: String, yap: Callable) -> Dictionary:
	if not _onbellek.has(key):
		var p: Dictionary = yap.call()
		p.key = key
		_onbellek[key] = p
	return _onbellek[key]

## Aynı konumdaki köşelerin normallerinin ortalaması: kontur kabuğu köşelerde kopmasın
static func _yumusat(v: PackedVector3Array, n: PackedVector3Array) -> PackedVector3Array:
	var top := {}
	for k in v.size():
		var key := Vector3i((v[k] * 2000.0).round())
		top[key] = top.get(key, Vector3.ZERO) + n[k]
	var t := PackedVector3Array()
	t.resize(v.size())
	for k in v.size():
		var s: Vector3 = top[Vector3i((v[k] * 2000.0).round())]
		t[k] = s.normalized() if s.length_squared() > 1e-10 else n[k]
	return t

static func _parca(v: PackedVector3Array, n: PackedVector3Array, i: PackedInt32Array, yumusak := false) -> Dictionary:
	# her üçgen dışarıdan bakınca saat yönü tersine (CCW) olsun
	for k in range(0, i.size(), 3):
		var a := v[i[k]]
		var g := (v[i[k + 1]] - a).cross(v[i[k + 2]] - a)
		if g.dot(n[i[k]] + n[i[k + 1]] + n[i[k + 2]]) < 0.0:
			var s := i[k + 1]; i[k + 1] = i[k + 2]; i[k + 2] = s
	return {"v": v, "n": n, "t": n if yumusak else _yumusat(v, n), "i": i}

## Yuvarlatılmış kutu (köşe yarıçapı r), normaller yumuşak
static func rbox(w: float, h: float, d: float, r: float, seg := 3) -> Dictionary:
	return _al("b%s|%s|%s|%s|%s" % [w, h, d, r, seg], func():
		var v := PackedVector3Array()
		var n := PackedVector3Array()
		var idx := PackedInt32Array()
		var he := Vector3(w, h, d) / 2.0
		var ic := he - Vector3(r, r, r)
		ic = ic.max(Vector3.ZERO)
		# 6 yüz: (normal ekseni, u ekseni, v ekseni)
		var yuzler := [[Vector3.RIGHT, Vector3.BACK, Vector3.UP], [Vector3.LEFT, Vector3.FORWARD, Vector3.UP],
			[Vector3.UP, Vector3.RIGHT, Vector3.BACK], [Vector3.DOWN, Vector3.RIGHT, Vector3.FORWARD],
			[Vector3.BACK, Vector3.RIGHT, Vector3.UP], [Vector3.FORWARD, Vector3.LEFT, Vector3.UP]]
		for y in yuzler:
			var nz: Vector3 = y[0]
			var ux: Vector3 = y[1]
			var vy: Vector3 = y[2]
			var b0 := v.size()
			for j in seg + 1:
				for k in seg + 1:
					var a := (float(k) / seg) * 2.0 - 1.0
					var bb := (float(j) / seg) * 2.0 - 1.0
					var p := (nz + ux * a + vy * bb) * he
					var c := p.clamp(-ic, ic)
					var dv := p - c
					var nn := dv.normalized() if dv.length_squared() > 1e-12 else nz
					v.append(c + nn * r)
					n.append(nn)
			for j in seg:
				for k in seg:
					var q := b0 + j * (seg + 1) + k
					idx.append_array([q, q + seg + 1, q + 1, q + 1, q + seg + 1, q + seg + 2])
		return _parca(v, n, idx, true))

## Elipsoit küre
static func sph(r: float, sx := 1.0, sy := 1.0, sz := 1.0, ws := 18, hs := 12) -> Dictionary:
	return _al("s%s|%s|%s|%s|%s|%s" % [r, sx, sy, sz, ws, hs], func():
		return _kure(r, Vector3(sx, sy, sz), ws, hs, PI))

## Kubbe: üstten theta_len açısına kadar küre parçası
static func dome(r: float, theta_len: float, ws := 16, hs := 8) -> Dictionary:
	return _al("d%s|%s" % [r, theta_len], func(): return _kure(r, Vector3.ONE, ws, hs, theta_len))

static func _kure(r: float, s: Vector3, ws: int, hs: int, theta_len: float) -> Dictionary:
	var v := PackedVector3Array()
	var n := PackedVector3Array()
	var idx := PackedInt32Array()
	for j in hs + 1:
		var th := theta_len * j / hs
		for k in ws + 1:
			var ph := TAU * k / ws
			var u := Vector3(-cos(ph) * sin(th), cos(th), sin(ph) * sin(th))
			v.append(u * r * s)
			n.append((u / s).normalized())
	for j in hs:
		for k in ws:
			var a := j * (ws + 1) + k
			var b := a + ws + 1
			if j != 0 or theta_len < PI * 0.99: idx.append_array([a, a + 1, b])
			if j != hs - 1 or theta_len < PI * 0.99: idx.append_array([a + 1, b + 1, b])
	return _parca(v, n, idx)

## Kapsül: Y ekseni boyunca; silindir boyu l, toplam boy l + 2r
static func cap(r: float, l: float, ws := 14) -> Dictionary:
	return _al("c%s|%s|%s" % [r, l, ws], func():
		var v := PackedVector3Array()
		var n := PackedVector3Array()
		var idx := PackedInt32Array()
		var halka := []   # [yarıçap çarpanı (sin), y]
		var cs := 5
		for j in cs + 1:
			var a := PI / 2.0 * j / cs
			halka.append([sin(a), cos(a), l / 2.0])
		for j in cs + 1:
			var a := PI / 2.0 + PI / 2.0 * j / cs
			halka.append([sin(a), cos(a), -l / 2.0])
		for h in halka:
			for k in ws + 1:
				var ph := TAU * k / ws
				var nn := Vector3(cos(ph) * h[0], h[1], sin(ph) * h[0])
				n.append(nn)
				v.append(nn * r + Vector3(0, h[2], 0))
		for j in halka.size() - 1:
			for k in ws:
				var a := j * (ws + 1) + k
				var b := a + ws + 1
				idx.append_array([a, a + 1, b, a + 1, b + 1, b])
		return _parca(v, n, idx))

## Silindir/koni (rt üst, rb alt yarıçap), kapaklı
static func cyl(rt: float, rb: float, h: float, ws := 14) -> Dictionary:
	return _al("y%s|%s|%s|%s" % [rt, rb, h, ws], func():
		var v := PackedVector3Array()
		var n := PackedVector3Array()
		var idx := PackedInt32Array()
		var egim := (rb - rt) / h
		for j in 2:
			var y := h / 2.0 if j == 0 else -h / 2.0
			var rr := rt if j == 0 else rb
			for k in ws + 1:
				var ph := TAU * k / ws
				v.append(Vector3(cos(ph) * rr, y, sin(ph) * rr))
				n.append(Vector3(cos(ph), egim, sin(ph)).normalized())
		for k in ws:
			idx.append_array([k, k + 1, k + ws + 1, k + 1, k + ws + 2, k + ws + 1])
		for j in 2:
			var y := h / 2.0 if j == 0 else -h / 2.0
			var rr := rt if j == 0 else rb
			if rr <= 0.0: continue
			var nn := Vector3.UP if j == 0 else Vector3.DOWN
			var c0 := v.size()
			v.append(Vector3(0, y, 0)); n.append(nn)
			for k in ws + 1:
				var ph := TAU * k / ws
				v.append(Vector3(cos(ph) * rr, y, sin(ph) * rr)); n.append(nn)
			for k in ws:
				if j == 0: idx.append_array([c0, c0 + k + 2, c0 + k + 1])
				else: idx.append_array([c0, c0 + k + 1, c0 + k + 2])
		return _parca(v, n, idx))

## Simit: XY düzleminde, Z ekseni çevresinde; arc kadar yay
static func torus(R: float, r: float, arc := TAU, rs := 8, ts := 18) -> Dictionary:
	return _al("t%s|%s|%s|%s|%s" % [R, r, arc, rs, ts], func():
		var v := PackedVector3Array()
		var n := PackedVector3Array()
		var idx := PackedInt32Array()
		for j in rs + 1:
			var a := TAU * j / rs
			for k in ts + 1:
				var b := arc * k / ts
				var c := Vector3(cos(b) * R, sin(b) * R, 0)
				var nn := Vector3(cos(b) * cos(a), sin(b) * cos(a), sin(a))
				v.append(c + nn * r); n.append(nn)
		for j in rs:
			for k in ts:
				var a := j * (ts + 1) + k
				var b := a + ts + 1
				idx.append_array([a, b, a + 1, a + 1, b, b + 1])
		return _parca(v, n, idx))

## Düz bir 2B şekli (XY, saat yönü tersine) z boyunca derinlik kadar çıkar
static func extrude(nokta: PackedVector2Array, derinlik: float, key := "") -> Dictionary:
	var yap := func():
		var v := PackedVector3Array()
		var n := PackedVector3Array()
		var idx := PackedInt32Array()
		var tri := Geometry2D.triangulate_polygon(nokta)
		for yuz in 2:
			var z := derinlik if yuz == 0 else 0.0
			var nn := Vector3.BACK if yuz == 0 else Vector3.FORWARD
			var b0 := v.size()
			for p in nokta:
				v.append(Vector3(p.x, p.y, z)); n.append(nn)
			for k in range(0, tri.size(), 3):
				if yuz == 0: idx.append_array([b0 + tri[k], b0 + tri[k + 2], b0 + tri[k + 1]])
				else: idx.append_array([b0 + tri[k], b0 + tri[k + 1], b0 + tri[k + 2]])
		var m := nokta.size()
		for k in m:
			var a := nokta[k]
			var b := nokta[(k + 1) % m]
			var e := b - a
			var nn := Vector3(e.y, -e.x, 0).normalized()
			var b0 := v.size()
			v.append_array([Vector3(a.x, a.y, 0), Vector3(b.x, b.y, 0), Vector3(a.x, a.y, derinlik), Vector3(b.x, b.y, derinlik)])
			n.append_array([nn, nn, nn, nn])
			idx.append_array([b0, b0 + 2, b0 + 1, b0 + 1, b0 + 2, b0 + 3])
		return _parca(v, n, idx)
	if key == "":
		return yap.call()
	return _al("x" + key, yap)

## Çatı üçgen prizması (taban genişliği w, yükseklik h, derinlik d), z merkezli
static func cati(w: float, h: float, d: float) -> Dictionary:
	return _al("r%s|%s|%s" % [w, h, d], func():
		var p := extrude(PackedVector2Array([Vector2(-w / 2, 0), Vector2(w / 2, 0), Vector2(0, h)]), d)
		var v: PackedVector3Array = p.v
		for k in v.size(): v[k].z -= d / 2.0
		return _parca(v, p.n, p.i))

## Beş köşeli yıldız (z'de ince)
static func yildiz(ro: float, ri: float, d: float) -> Dictionary:
	var pts := PackedVector2Array()
	for k in 10:
		var a := -k * PI / 5.0
		var rr := ri if k % 2 else ro
		pts.append(Vector2(sin(a), cos(a)) * rr)
	return extrude(pts, d, "yildiz%s" % ro)

## Dalgalı leke (su birikintisi): XZ düzleminde, kalınlık th
static func leke(sx: float, sz: float, th: float, p1: float, p2: float) -> Dictionary:
	var pts := PackedVector2Array()
	for k in 40:
		var a := -float(k) / 40.0 * TAU
		var kk := 0.5 * (0.82 + 0.11 * sin(3 * a + p1) + 0.07 * sin(5 * a + p2))
		pts.append(Vector2(cos(a) * kk * sx, sin(a) * kk * sz))
	var p := extrude(pts, th)
	# XY → XZ: y ekseni yukarı (kalınlık), şekil yere yatar
	var v: PackedVector3Array = p.v
	var n: PackedVector3Array = p.n
	var t: PackedVector3Array = p.t
	for k in v.size():
		v[k] = Vector3(v[k].x, v[k].z - th, v[k].y)
		n[k] = Vector3(n[k].x, n[k].z, n[k].y)
		t[k] = Vector3(t[k].x, t[k].z, t[k].y)
	var q := _parca(v, n, p.i, true)
	q.t = t
	return q

## Parçaları dönüşüm + renk ile tek yüzeye pişirir. Renk alfası: 1 = normal, 0.5 = ten (yüz kızarması)
class Birlestirici:
	const CW := true
	var v := PackedVector3Array()
	var n := PackedVector3Array()
	var t := PackedFloat32Array()
	var c := PackedColorArray()
	var i := PackedInt32Array()

	## Dönüşüm sırası three.js ile aynı: ölçek, sonra Euler XYZ (Rx·Ry·Rz), sonra konum
	func ekle(p: Dictionary, renk, pos := Vector3.ZERO, rot := Vector3.ZERO, olcek := Vector3.ONE) -> Birlestirici:
		return ekle_x(p, renk, Transform3D(Basis.from_euler(rot, EULER_ORDER_XYZ) * Basis.from_scale(olcek), pos))

	func ekle_x(p: Dictionary, renk, x: Transform3D) -> Birlestirici:
		var col: Color = renk if renk is Color else Color(renk)
		col = Color(col.srgb_to_linear(), col.a)
		var b := x.basis
		var nb := b.inverse().transposed()
		var b0 := v.size()
		v.append_array(x * (p.v as PackedVector3Array))
		var pn: PackedVector3Array = p.n
		var pt: PackedVector3Array = p.t
		var m := pn.size()
		var nn := PackedVector3Array(); nn.resize(m)
		var tt := PackedFloat32Array(); tt.resize(m * 4)
		for k in m:
			nn[k] = (nb * pn[k]).normalized()
			var q := (nb * pt[k]).normalized()
			tt[k * 4] = q.x; tt[k * 4 + 1] = q.y; tt[k * 4 + 2] = q.z; tt[k * 4 + 3] = 1.0
		n.append_array(nn)
		t.append_array(tt)
		var cc := PackedColorArray(); cc.resize(m); cc.fill(col)
		c.append_array(cc)
		var pi: PackedInt32Array = p.i
		var ii := PackedInt32Array(); ii.resize(pi.size())
		for k in pi.size(): ii[k] = pi[k] + b0
		i.append_array(ii)
		return self

	func bos() -> bool:
		return v.is_empty()

	func mesh() -> ArrayMesh:
		var a := []
		a.resize(Mesh.ARRAY_MAX)
		a[Mesh.ARRAY_VERTEX] = v
		a[Mesh.ARRAY_NORMAL] = n
		a[Mesh.ARRAY_TANGENT] = t
		a[Mesh.ARRAY_COLOR] = c
		var ii := i
		if CW:   # Godot'da ön yüz saat yönünde
			ii = i.duplicate()
			for k in range(0, ii.size(), 3):
				var s := ii[k + 1]; ii[k + 1] = ii[k + 2]; ii[k + 2] = s
		a[Mesh.ARRAY_INDEX] = ii
		var m := ArrayMesh.new()
		m.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, a)
		return m

## Tek parçalık, tek renkli önbellekli mesh
static var _mesh_onbellek := {}
static func tek(p: Dictionary, renk, key: String) -> ArrayMesh:
	var k := key + "#" + str(renk)
	if not _mesh_onbellek.has(k):
		_mesh_onbellek[k] = Birlestirici.new().ekle(p, renk).mesh()
	return _mesh_onbellek[k]

## Sayılardan kararlı sözde rastgele (0..1)
static func hash01(i: int, s := 0) -> float:
	var a := (i * 7919 + s * 104729 + 13) & 0xffffffff
	a = (a ^ (a >> 15)) * 0x2c1b3c6d & 0xffffffff
	a = (a ^ (a >> 12)) * 0x297a2d39 & 0xffffffff
	a = a ^ (a >> 15)
	return float(a & 0xffffff) / float(0x1000000)
