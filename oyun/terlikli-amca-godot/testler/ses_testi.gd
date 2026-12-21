## Ses sentezi: her ses üretilir, boş/taşmış değil, süre makul.
extends SceneTree
func _init() -> void:
	var s := Ses.new()
	root.add_child(s)
	var t0 := Time.get_ticks_msec()
	s._ready()
	s.hepsini_pisir()
	var sure := Time.get_ticks_msec() - t0
	var hata := 0
	for ad in s.akis.keys():
		for w in s.akis[ad]:
			var d: PackedByteArray = w.data
			var tepe := 0
			for i in range(0, d.size(), 2):
				tepe = maxi(tepe, absi(d.decode_s16(i)))
			var iyi := tepe > 600 and tepe < 32001
			if not iyi: hata += 1
			print("  %s %-14s %5.2f sn  tepe %5d" % ["GEÇTİ" if iyi else "KALDI", ad, d.size() / 2.0 / Ses.SR, tepe])
	print("  toplam sentez %d ms" % sure)
	quit(1 if hata else 0)
