## Geometri tutarlılığı: her üçgenin yönü normaliyle aynı tarafta mı (CCW dışarı)?
extends SceneTree

func yon(ad: String, p: Dictionary) -> void:
	var v: PackedVector3Array = p.v
	var n: PackedVector3Array = p.n
	var i: PackedInt32Array = p.i
	var iyi := 0
	var kotu := 0
	for k in range(0, i.size(), 3):
		var a := v[i[k]]; var b := v[i[k + 1]]; var c := v[i[k + 2]]
		var g := (b - a).cross(c - a)
		if g.length() < 1e-9: continue
		var nn := n[i[k]] + n[i[k + 1]] + n[i[k + 2]]
		if g.dot(nn) > 0: iyi += 1
		else: kotu += 1
	print("%-10s ccw-dışarı %4d   ters %4d   köşe %d" % [ad, iyi, kotu, v.size()])

func _init() -> void:
	yon("rbox", Geo.rbox(1, 0.5, 0.3, 0.05))
	yon("sph", Geo.sph(0.3, 1, 1.5, 1))
	yon("dome", Geo.dome(0.3, 1.1))
	yon("cap", Geo.cap(0.1, 0.4))
	yon("cyl", Geo.cyl(0.1, 0.15, 0.4))
	yon("koni", Geo.cyl(0.0, 0.15, 0.4))
	yon("torus", Geo.torus(0.3, 0.05))
	yon("cati", Geo.cati(2, 0.8, 1.4))
	yon("yildiz", Geo.yildiz(0.08, 0.035, 0.025))
	yon("leke", Geo.leke(0.6, 1.1, 0.02, 1, 2))
	var b := Geo.Birlestirici.new()
	b.ekle(Geo.rbox(1, 1, 1, 0.1), "#ff0000", Vector3(1, 0, 0), Vector3(0, 0.5, 0), Vector3(1, 2, 1))
	var m := b.mesh()
	print("mesh yüzey ", m.get_surface_count(), " aabb ", m.get_aabb())
	print("hash ", Geo.hash01(1), " ", Geo.hash01(2), " ", Geo.hash01(1, 3))
	quit()
