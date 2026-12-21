## Başsız sahne testi: tüm oyun düğümüyle 80 m yürür, düğüm sayısı sınırlı kalır, hata yok.
## godot --headless --path . --script res://testler/sahne_testi.gd
extends SceneTree

var ana
var kare := 0
var asama := 0
var hedef_d := 0.0
var sayim: Array = []
var hata := 0

func _init() -> void:
	ana = load("res://ana.tscn").instantiate()
	root.add_child(ana)

func guvenli(o: Oyun) -> float:
	var f := o.front()
	var d := 1.2
	while d > 0.25:
		if o.hazard_at(f + d) == null and o.hazard_at(f + d + 0.06) == null and o.hazard_at(f + d - 0.06) == null:
			return d
		d -= 0.02
	return 0.6

func _process(_dt: float) -> bool:
	kare += 1
	var o: Oyun = ana.oyun
	if kare == 3:
		ana.manuel = true
		o.reset(99)
	if kare < 4: return false
	# her karede bir adımın bir parçası: tut → hedefe varınca bırak → in
	for i in 12:
		if o.mode != "play": break
		if not o.holding and o.landing.is_empty():
			hedef_d = guvenli(o); o.press()
		elif o.holding and o.reach >= hedef_d:
			o.release()
		o.step(Oyun.DT)
	ana._ciz(1.0 / 60.0)
	if kare % 60 == 0:
		var n := _say(ana.sahne)
		sayim.append(n)
		print("  %5.1f m  düğüm %d  ev %d  dükkân %d  tehlike %d  kaldırım %d" % [o.front(), n, ana.sahne.evler.size(), ana.sahne.dukkan_obj.size(), ana.sahne.tehlike_obj.size(), ana.sahne.kaldirim.size()])
	if o.mode != "play":
		print("  KALDI  düştü: ", o.reason, " ", o.front())
		quit(1); return true
	if o.front() > 80.0:
		var ilk: int = sayim[1] if sayim.size() > 1 else sayim[0]
		var son: int = sayim[-1]
		var en_cok: int = sayim.max()
		var iyi := en_cok < ilk * 1.6 + 100
		print("  %s  düğüm sayısı sınırlı (ilk %d, son %d, en çok %d)" % ["GEÇTİ" if iyi else "KALDI", ilk, son, en_cok])
		quit(0 if iyi else 1); return true
	if kare > 20000:
		print("  KALDI  zaman aşımı"); quit(1); return true
	return false

func _say(n: Node) -> int:
	var c := 1
	for k in n.get_children(): c += _say(k)
	return c
