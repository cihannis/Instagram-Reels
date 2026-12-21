## Sesler kodla üretilir (dosya yok): filtreli gürültü + osilatör + oda yankısı, 16 bit mono.
## Menüdeyken her karede bir ses pişirilir; ilk dokunuşa kadar hepsi hazır olur.
class_name Ses
extends Node

const SR := 22050
var sessiz := false
var akis := {}                 # ad -> Array[AudioStreamWAV]
var _kuyruk: Array = []        # [ad, Callable] pişirilecekler
var _oynatici: Array = []
var _sira := 0
var _kus_t := 4.0
var _acik := false
var _rng := RandomNumberGenerator.new()

func _ready() -> void:
	_rng.randomize()
	for i in 10:
		var p := AudioStreamPlayer.new()
		add_child(p)
		_oynatici.append(p)
	for k in 3: _kuyruk.append(["step", _adim])
	_kuyruk.append(["lift", _kalk])
	_kuyruk.append(["hey", _hey])
	_kuyruk.append(["ding", _ding])
	_kuyruk.append(["thud", _gum])
	for n in ["crack", "banana", "puddle", "cat", "split"]:
		_kuyruk.append(["fall_" + n, _dus.bind(n)])
	_kuyruk.append(["record", _rekor])
	for k in 3: _kuyruk.append(["chirp", _cik])

func _process(_dt: float) -> void:
	if _kuyruk.size():
		_pisir(_kuyruk.pop_front())

func _pisir(is_: Array) -> void:
	var buf: PackedFloat32Array = is_[1].call()
	var w := _wav(buf)
	if not akis.has(is_[0]): akis[is_[0]] = []
	akis[is_[0]].append(w)

## Hepsini hemen pişir (testler)
func hepsini_pisir() -> void:
	while _kuyruk.size():
		_pisir(_kuyruk.pop_front())

## İlk dokunuşta: tarayıcı sesi ancak kullanıcı etkileşiminden sonra açar
func ac() -> void:
	_acik = true

func cal(ad: String, arg := "") -> void:
	if sessiz: return
	var key := ad if arg == "" else ad + "_" + arg
	if not akis.has(key):
		for k in _kuyruk.size():   # sırası gelmediyse hemen pişir
			if _kuyruk[k][0] == key:
				_pisir(_kuyruk[k]); _kuyruk.remove_at(k); break
	if not akis.has(key): return
	var liste: Array = akis[key]
	var p: AudioStreamPlayer = _oynatici[_sira]
	_sira = (_sira + 1) % _oynatici.size()
	p.stream = liste[_rng.randi() % liste.size()]
	p.pitch_scale = _rng.randf_range(0.92, 1.08) if ad == "step" else 1.0
	p.volume_db = 0.0
	p.play()

## Ortam: ara sıra kuş cıvıltısı
func ortam(dt: float) -> void:
	if sessiz or not _acik: return
	_kus_t -= dt
	if _kus_t <= 0.0:
		_kus_t = 3.0 + _rng.randf() * 6.0
		cal("chirp")

# ---------- Sentez ----------
func _yeni(sn: float) -> PackedFloat32Array:
	var b := PackedFloat32Array()
	b.resize(int(sn * SR))
	return b

## WebAudio exponentialRamp zarfı: 0.0001 → tepe (a sn) → 0.0001 (dur sn)
static func _zarf(t: float, a: float, tepe: float, dur: float) -> float:
	if t < a:
		return 0.0001 * pow(tepe / 0.0001, t / a)
	return tepe * pow(0.0001 / tepe, minf(1.0, (t - a) / maxf(1e-4, dur - a)))

## RBJ biquad katsayıları
static func _katsayi(tip: String, f: float, q: float) -> Array:
	var w0 := TAU * clampf(f, 20.0, SR * 0.45) / SR
	var al := sin(w0) / (2.0 * q)
	var cw := cos(w0)
	var b0: float; var b1: float; var b2: float
	match tip:
		"lowpass":
			b0 = (1.0 - cw) / 2.0; b1 = 1.0 - cw; b2 = b0
		"highpass":
			b0 = (1.0 + cw) / 2.0; b1 = -(1.0 + cw); b2 = b0
		_:
			b0 = al; b1 = 0.0; b2 = -al
	var a0 := 1.0 + al
	return [b0 / a0, b1 / a0, b2 / a0, -2.0 * cw / a0, (1.0 - al) / a0]

## Filtreli gürültü; frekans f0 → f1 üstel kayar
func _gurultu(b: PackedFloat32Array, t0: float, dur: float, tip: String, f0: float, f1: float, q: float, tepe: float, a := 0.003) -> void:
	var s0 := int(t0 * SR)
	var n := int(dur * SR)
	var x1 := 0.0; var x2 := 0.0; var y1 := 0.0; var y2 := 0.0
	var k: Array = []
	for i in n:
		if i + s0 >= b.size(): break
		var t := float(i) / SR
		if i % 16 == 0:
			k = _katsayi(tip, f0 * pow(f1 / f0, t / dur), q)
		var x := _rng.randf() * 2.0 - 1.0
		var y: float = k[0] * x + k[1] * x1 + k[2] * x2 - k[3] * y1 - k[4] * y2
		x2 = x1; x1 = x; y2 = y1; y1 = y
		b[i + s0] += y * _zarf(t, a, tepe, dur)

## Osilatör (sine/triangle/square/saw), üstel frekans kayması, tek kutuplu alçak geçiren, isteğe bağlı vibrato
func _osc(b: PackedFloat32Array, t0: float, dur: float, dalga: String, f0: float, f1: float, tepe: float, a := 0.01, lp := 6000.0, vib_hz := 0.0, vib := 0.0) -> void:
	var s0 := int(t0 * SR)
	var n := int(dur * SR)
	var faz := 0.0
	var y := 0.0
	var lk := 1.0 - exp(-TAU * lp / SR)
	for i in n:
		if i + s0 >= b.size(): break
		var t := float(i) / SR
		var f := f0 * pow(f1 / f0, t / dur) + (sin(TAU * vib_hz * t) * vib if vib > 0.0 else 0.0)
		faz = fmod(faz + f / SR, 1.0)
		var v: float
		match dalga:
			"sine": v = sin(TAU * faz)
			"triangle": v = 1.0 - 4.0 * absf(faz - 0.5)
			"square": v = 1.0 if faz < 0.5 else -1.0
			_: v = 2.0 * faz - 1.0
		y += (v - y) * lk
		b[i + s0] += y * _zarf(t, a, tepe, dur)

func _can(b: PackedFloat32Array, t0: float, f: float, tepe: float, dur := 1.4) -> void:
	for q in [[1.0, 1.0], [2.76, 0.45], [5.4, 0.22], [8.9, 0.1]]:
		_osc(b, t0, dur / pow(q[0], 0.4), "sine", f * q[0], f * q[0] * 0.999, tepe * q[1], 0.003)

## Oda yankısı (Schroeder) + yumuşak kırpma → 16 bit
func _wav(b: PackedFloat32Array) -> AudioStreamWAV:
	var kuyruk := int(0.45 * SR)
	var n := b.size()
	b.resize(n + kuyruk)
	var islak := PackedFloat32Array(); islak.resize(b.size())
	for d in [557, 593, 641, 677]:
		var hat := PackedFloat32Array(); hat.resize(d)
		var j := 0
		var sum := 0.0
		for i in b.size():
			var o := hat[j]
			sum = o * 0.7 + sum * 0.3
			hat[j] = b[i] + sum * 0.72
			j = (j + 1) % d
			islak[i] += o * 0.25
	for d in [277, 211]:
		var hat := PackedFloat32Array(); hat.resize(d)
		var j := 0
		for i in islak.size():
			var o := hat[j]
			var x := islak[i]
			hat[j] = x + o * 0.5
			islak[i] = o - x * 0.5
			j = (j + 1) % d
	var veri := PackedByteArray(); veri.resize(b.size() * 2)
	for i in b.size():
		var s := tanh((b[i] + islak[i] * 0.16) * 2.0)
		veri.encode_s16(i * 2, int(clampf(s, -1.0, 1.0) * 32000.0))
	var w := AudioStreamWAV.new()
	w.format = AudioStreamWAV.FORMAT_16_BITS
	w.mix_rate = SR
	w.stereo = false
	w.data = veri
	return w

# ---------- Sesler ----------
## terlik: "şıp" + topuk "şap" + yumuşak tok ses
func _adim() -> PackedFloat32Array:
	var b := _yeni(0.16)
	var k := 0.9 + _rng.randf() * 0.2
	_gurultu(b, 0.0, 0.045, "bandpass", 2600 * k, 1500 * k, 1.1, 0.5, 0.002)
	_gurultu(b, 0.0, 0.03, "highpass", 4500, 3000, 0.7, 0.12, 0.001)
	_osc(b, 0.0, 0.09, "sine", 150 * k, 70, 0.22, 0.004)
	_gurultu(b, 0.055 + _rng.randf() * 0.02, 0.035, "bandpass", 2000 * k, 1300 * k, 1.3, 0.22, 0.002)
	return b

## bacak kalkarken kumaş hışırtısı
func _kalk() -> PackedFloat32Array:
	var b := _yeni(0.25)
	_gurultu(b, 0.0, 0.22, "bandpass", 700, 2200, 0.9, 0.05, 0.07)
	return b

func _hey() -> PackedFloat32Array:
	var b := _yeni(0.34)
	_osc(b, 0.0, 0.12, "triangle", 520, 600, 0.05, 0.01)
	_osc(b, 0.13, 0.18, "triangle", 660, 560, 0.05, 0.01)
	return b

func _ding() -> PackedFloat32Array:
	var b := _yeni(1.6)
	_can(b, 0.0, 1046, 0.09)
	_can(b, 0.12, 1568, 0.08)
	return b

func _gum() -> PackedFloat32Array:
	var b := _yeni(0.45)
	_osc(b, 0.0, 0.4, "sine", 95, 38, 0.45, 0.003)
	_gurultu(b, 0.0, 0.22, "lowpass", 600, 150, 0.7, 0.4, 0.002)
	_gurultu(b, 0.01, 0.08, "bandpass", 1800, 900, 1.0, 0.1, 0.002)
	return b

func _rekor() -> PackedFloat32Array:
	var b := _yeni(1.7)
	var fs := [523, 659, 784, 1047, 1319]
	for i in fs.size():
		_can(b, i * 0.1, fs[i], 0.07, 1.2)
	return b

func _cik() -> PackedFloat32Array:
	var b := _yeni(0.5)
	var base := 2600.0 + _rng.randf() * 1600.0
	var n := 2 + _rng.randi() % 3
	var t := 0.0
	for i in n:
		_osc(b, t, 0.07, "sine", base * (1.0 + _rng.randf() * 0.2), base * (1.25 + _rng.randf() * 0.3), 0.025, 0.006)
		t += 0.09 + _rng.randf() * 0.05
	return b

func _dus(neden: String) -> PackedFloat32Array:
	var b := _yeni(1.1)
	# vibratolu düdük, aşağı kayan
	_osc(b, 0.02, 0.7, "triangle", 1150, 260, 0.08, 0.02, 3000, 7.0, 22.0)
	match neden:
		"banana":
			_osc(b, 0.0, 0.22, "sine", 320, 1500, 0.07, 0.01)
			_osc(b, 0.02, 0.12, "square", 1800, 2400, 0.018, 0.005, 4000)
		"puddle":
			_gurultu(b, 0.0, 0.45, "bandpass", 3200, 700, 0.8, 0.35, 0.004)
			_gurultu(b, 0.0, 0.25, "lowpass", 900, 300, 0.7, 0.25, 0.003)
			for i in 9:
				var f := 1200.0 + _rng.randf() * 2200.0
				_osc(b, 0.04 + _rng.randf() * 0.45, 0.06, "sine", f, f * 1.6, 0.04, 0.002)
		"cat":
			_miyav(b, 0.03, 0.62)
			_gurultu(b, 0.67, 0.35, "highpass", 3500, 5000, 0.7, 0.06, 0.02)   # tıslama
		"crack":
			for i in 5:
				_gurultu(b, i * 0.025 + _rng.randf() * 0.01, 0.03, "bandpass", 2500 + _rng.randf() * 2000, 1500, 2.0, 0.25, 0.001)
			_osc(b, 0.0, 0.12, "sine", 180, 80, 0.12, 0.003)
		_:
			_gurultu(b, 0.05, 0.28, "bandpass", 1500, 4200, 3.0, 0.25, 0.01)   # pantolon yırtılması
	return b

## miyav: testere dişi + kayan formantlar
func _miyav(b: PackedFloat32Array, t0: float, dur: float) -> void:
	var s0 := int(t0 * SR)
	var n := int(dur * SR)
	var faz := 0.0
	var form := [[[700.0, 1050.0, 450.0], 6.0, 1.0], [[1900.0, 1500.0, 1000.0], 8.0, 0.6], [[3100.0, 2800.0, 2500.0], 10.0, 0.25]]
	var dur_hal := []
	for f in form: dur_hal.append([0.0, 0.0, 0.0, 0.0, []])
	var yol := func(p: Array, t: float) -> float:
		return lerpf(p[0], p[1], t / 0.25) if t < 0.25 else lerpf(p[1], p[2], (t - 0.25) / (dur - 0.25))
	for i in n:
		if i + s0 >= b.size(): break
		var t := float(i) / SR
		var f0 := lerpf(520.0, 920.0, t / 0.22) if t < 0.22 else lerpf(920.0, 600.0, (t - 0.22) / (dur - 0.22))
		f0 += sin(TAU * 9.0 * t) * 18.0
		faz = fmod(faz + f0 / SR, 1.0)
		var x := 2.0 * faz - 1.0
		var y := 0.0
		for j in form.size():
			var h: Array = dur_hal[j]
			if i % 16 == 0:
				h[4] = _katsayi("bandpass", yol.call(form[j][0], t), form[j][1])
			var k: Array = h[4]
			var o: float = k[0] * x + k[1] * h[0] + k[2] * h[1] - k[3] * h[2] - k[4] * h[3]
			h[1] = h[0]; h[0] = x; h[3] = h[2]; h[2] = o
			y += o * form[j][2]
		b[i + s0] += y * _zarf(t, 0.05, 0.35, dur)
