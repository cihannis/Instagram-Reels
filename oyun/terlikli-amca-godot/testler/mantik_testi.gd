## Başsız mantık testleri: godot --headless --path . --script res://testler/mantik_testi.gd
extends SceneTree

var hatalar := 0
var gecen := 0

func ok(kosul: bool, ad: String) -> void:
	if kosul:
		gecen += 1
		print("  GEÇTİ  ", ad)
	else:
		hatalar += 1
		print("  KALDI  ", ad)

func tik(o: Oyun, sn: float) -> void:
	for i in int(round(sn / Oyun.DT)):
		o.step(Oyun.DT)
		if o.mode == "play":
			o.last_pose = o.pose_now(Oyun.DT)

## Bir adım: hedef uzaklığa kadar tut, bırak, insin
func adim(o: Oyun, uzak: float) -> void:
	o.press()
	var n := 0
	while o.holding and o.reach < uzak and n < 2000:
		tik(o, Oyun.DT); n += 1
	o.release()
	tik(o, Oyun.LAND_T + 0.05)

## Güvenli iniş noktası: tehlikesiz en yakın uygun uzaklık
func guvenli(o: Oyun) -> float:
	var f := o.front()
	var d := 1.2
	while d > 0.25:
		if o.hazard_at(f + d) == null and o.hazard_at(f + d + 0.06) == null and o.hazard_at(f + d - 0.06) == null:
			return d
		d -= 0.02
	return 0.6

func _init() -> void:
	print("Terlikli Amca mantık testleri")
	var o := Oyun.new()
	ok(o.mode == "menu" and o.hazards.size() > 0 and o.shops.size() > 0, "menü sahnesi hazır")
	ok(is_equal_approx(Oyun.speed_at(0.0), 1.2) and is_equal_approx(Oyun.speed_at(600.0), 2.0), "hız eğrisi")

	# 1) tek adım
	o.reset(42)
	var f0 := o.front()
	adim(o, 0.7)
	ok(o.mode == "play" and o.steps == 1 and absf(o.front() - (f0 + 0.7)) < 0.05, "tek adım ileri gider (%.2f)" % o.front())

	# 2) split: çok uzun tutunca düşer, sonra bitiş ekranı
	o.reset(7)
	o.press()
	tik(o, 1.5)
	ok(o.mode == "fall" and o.reason == "split", "çok uzatınca split")
	tik(o, Oyun.FALL_T + 0.3)
	ok(o.mode == "over", "düşüşten sonra bitiş")

	# 3) tehlikeye basınca o tehlikenin nedeniyle düşer
	o.reset(11)
	var h = o.hazards[0]
	var hedef: float = h.x + h.w / 2.0
	var dusen := false
	for i in 40:
		var kalan := hedef - o.front()
		if kalan < 1.25:
			adim(o, maxf(0.2, kalan))
			dusen = o.mode != "play"
			break
		adim(o, guvenli(o))
		if o.mode != "play":
			break
	ok(dusen and o.reason == h.tip, "tehlikeye basınca düşer (%s → %s)" % [h.tip, o.reason])

	# 4) yere basan ayak yerinde kalır (IK kaydırmaz), roller her adımda değişir
	o.reset(5)
	var kayma := 0.0
	var rol_degisti := true
	for s in 6:
		var once := o.front_idx
		o.press()
		for k in 40:
			tik(o, Oyun.DT)
			var p := o.pose_now(Oyun.DT)
			kayma = maxf(kayma, absf(p.ankF.x - o.front()))
		o.release(); tik(o, 0.15)
		if o.mode != "play": break
		rol_degisti = rol_degisti and o.front_idx != once
	ok(kayma < 0.003, "basan ayak kaymaz (en çok %.4f m)" % kayma)
	ok(rol_degisti, "ayak rolleri her adımda değişir")

	# 5) ragdoll zemine gömülmez ve durulur
	for neden in ["banana", "puddle", "crack", "cat", "split"]:
		o.reset(3)
		tik(o, 0.2)
		o.last_pose = o.pose_now(Oyun.DT)
		o.fall(neden, o.hazards[0])
		tik(o, 3.0)
		var gomuk := 0.0
		for k in Oyun.Ragdoll.ADLAR:
			gomuk = maxf(gomuk, o.rag.r[k] - o.rag.p[k].y)
		var hiz: float = (o.rag.p.hip - o.rag.pp.hip).length() / Oyun.DT
		ok(gomuk < 0.01 and hiz < 0.3 and o.rag.hit_ground, "ragdoll %s: gömülme %.3f, hız %.2f" % [neden, gomuk, hiz])

	# 6) bot 60 m yürür; esnaf selam verir; listeler büyümez
	o.reset(1234)
	var selam := 0
	var en_cok_t := 0
	var en_cok_d := 0
	var sesler := {}
	o.ses.connect(func(ad, _a): sesler[ad] = sesler.get(ad, 0) + 1)
	while o.front() < 60.0 and o.mode == "play" and o.steps < 400:
		adim(o, guvenli(o))
		en_cok_t = maxi(en_cok_t, o.hazards.size())
		en_cok_d = maxi(en_cok_d, o.shops.size())
		for s in o.shops:
			if s.greeted and s.state == "greet": selam += 1
	ok(o.front() >= 60.0 and o.mode == "play", "bot 60 m düşmeden yürür (%.1f m, %d adım, %s)" % [o.front(), o.steps, o.reason])
	if o.mode != "play":
		for hz in o.hazards:
			if absf(hz.x - o.front()) < 2.0: print("    tehlike ", hz.tip, " ", hz.x, " w ", hz.w)
	ok(selam > 0 and sesler.get("hey", 0) >= 2, "esnaf selam verir (%d selam sesi)" % sesler.get("hey", 0))
	ok(en_cok_t < 60 and en_cok_d < 12, "tehlike/dükkân listeleri sınırlı (%d / %d)" % [en_cok_t, en_cok_d])
	ok(sesler.get("ding", 0) >= 1 and o.popups.size() >= 0, "50 m işareti çalar")
	ok(sesler.get("step", 0) >= 40, "adım sesleri (%d)" % sesler.get("step", 0))

	# 7) rekor: düşünce kaydedilir
	var eski := o.best
	o.fall("split", null)
	tik(o, Oyun.FALL_T + 0.2)
	ok(o.mode == "over" and o.best >= 60.0 and o.best > eski, "rekor güncellenir (%.1f)" % o.best)

	# 8) yüz ifadeleri
	o.reset(9)
	o.press(); tik(o, 0.1)
	ok(o.expression(o.pose_now(Oyun.DT)) == "focus", "uzatırken odaklanır")
	tik(o, 0.85)
	ok(o.expression(o.pose_now(Oyun.DT)) == "strain", "çok uzatınca zorlanır")

	print("Sonuç: %d geçti, %d kaldı" % [gecen, hatalar])
	quit(1 if hatalar else 0)
