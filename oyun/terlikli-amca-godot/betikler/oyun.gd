## Terlikli Amca — oyun mantığı (çizimden bağımsız; başsız testlerde de çalışır).
## Dünya: x = sokak boyunca metre, y = yukarı. Sabit adım: 1/120 sn.
class_name Oyun
extends RefCounted

signal ses(ad: String, arg: String)   # ses efekti iste: step, lift, hey, ding, fall(neden), thud, record

const DT := 1.0 / 120.0
const FOOT := 0.12            # ayağın yarı uzunluğu
const R0 := 0.10              # uzanma başlangıcı
const RMAX := 1.40            # split sınırı
const THIGH := 0.44
const SHIN := 0.44
const LEG := THIGH + SHIN
const ANK := 0.07             # bilek yüksekliği
const OVERLAP := 0.04         # tehlikeyle izin verilen örtüşme
const LAND_T := 0.10          # ayağın yere inme süresi
const FALL_T := 1.7           # düşüşten bitiş ekranına kadar
const HIT_FREEZE := 0.07      # yere çarpınca kısa kare donması

const SFX := {"crack": "ÇAT!", "banana": "VIIIZ!", "puddle": "ŞLAP!", "cat": "PAT!", "split": "CIRRT!"}
const LINES := {"crack": "Of dizim!", "banana": "Hoppaa!", "puddle": "Vay terliğim!", "cat": "Aman kedicik!", "split": "Ayyy belim!"}
const TIPS := {"crack": "Kırık taşa bastın.", "banana": "Muz kabuğuna bastın.", "puddle": "Su birikintisine bastın.",
	"cat": "Uyuyan kediye bastın.", "split": "Bacağını çok uzattın."}

const SHOP_KEYS := ["bakkal", "manav", "kahve", "simit", "berber"]
const SHOP_TYPES := {
	"bakkal": {"sign": "BAKKAL", "name": "Bakkal Hasan", "wall": "#f3e2c0", "band": "#d62828", "w": 2.4,
		"greet": ["Günaydın hacı abi!", "Ekmek taze, al bi tane!", "Hayırlı sabahlar!"]},
	"manav": {"sign": "MANAV", "name": "Manav Ali", "wall": "#e5f0d0", "band": "#2a9d4a", "w": 2.6,
		"greet": ["Domatesler taze abi!", "Kilosu bi lira, gel gel!", "Sefa geldin!"]},
	"kahve": {"sign": "KAHVEHANE", "name": "Kahvedeki dayılar", "wall": "#e8d3b0", "band": "#7a4a1f", "w": 3.0,
		"greet": ["Gel bi çay iç!", "Bi el tavla?", "Nereye böyle hızlı?"]},
	"simit": {"sign": "SİMİT", "name": "Simitçi Rıza", "wall": "#fbe3c4", "band": "#e76f51", "w": 2.2,
		"greet": ["Sıcak simit!", "Susamlı mı olsun?", "Gevrek gevrek abi!"]},
	"berber": {"sign": "BERBER", "name": "Berber Cemil", "wall": "#dfe7f2", "band": "#1d3557", "w": 2.2,
		"greet": ["Sakal tıraşı var mı?", "Bıyıklar efsane abi!", "Kasketi çıkar, keselim!"]},
}
const WARN := ["Aman dikkat!", "Ooo yavaş!", "Bacak koptu koptu!"]
const SHOCK := ["Eyvah!", "Geçmiş olsun!", "Aman Allahım!"]
const LAUGH := ["Hah hah hah!", "Kim sağlam ki!", "Hih hi hi!"]
const CHEER := ["Bravo hacı abi!", "Helal olsun!", "Rekor!"]

class Tehlike:
	var x := 0.0
	var w := 0.0
	var tip := ""
	var hit := false
	var hit_t := 0.0
	var tohum := 0

class Dukkan:
	var x := 0.0
	var w := 0.0
	var tip := ""
	var state := "idle"
	var said := ""
	var say_t := 0.0
	var greeted := false
	var warned := false
	var react := 0.0

class Ragdoll:
	const ADLAR := ["hip", "neck", "head", "kneeF", "ankF", "kneeB", "ankB", "elbowF", "handF", "elbowB", "handB"]
	var p := {}        # ad -> Vector2 (şimdiki)
	var pp := {}       # ad -> Vector2 (önceki)
	var r := {}        # ad -> yere değme yarıçapı
	var sticks := []   # [a, b, uzunluk]
	var min_link := [] # [a, b, en az uzaklık]
	var slip := 0.0
	var hit_ground := false
	var t := 0.0

# 3D gövde kalınlığına göre yere değme yarıçapları (yoksa kafa/gövde zemine gömülür)
const RAG_R := {"head": 0.27, "neck": 0.2, "hip": 0.2, "kneeF": 0.09, "kneeB": 0.09, "ankF": 0.09, "ankB": 0.09,
	"elbowF": 0.07, "elbowB": 0.07, "handF": 0.065, "handB": 0.065}

# ---------- Durum ----------
var mode := "menu"
var paused := false
var feet := [0.0, 0.35]
var front_idx := 1
var holding := false
var hold_t := 0.0
var reach := R0
var landing := {}            # {t, x} ya da boş
var pelvis := Vector2(0.2, 0.88)
var bag := Vector2.ZERO
var bag_prev := Vector2.ZERO
var bag_ok := false
var hazards: Array = []
var next_hx := 0.0
var rng := RandomNumberGenerator.new()       # tehlikeler (tohumlu)
var shop_rng := RandomNumberGenerator.new()  # dükkânlar (tohumlu)
var fx := RandomNumberGenerator.new()        # süs rastgeleliği
var reason := ""
var fall_t := 0.0
var rag: Ragdoll = null
var best := 0.0
var new_best := false
var steps := 0
var relief := 0.0
var shops: Array = []
var next_shop_x := 4.0
var witness := ""
var time := 0.0
var cam_x := 0.2
var shake := 0.0
var freeze := 0.0
var particles: Array = []    # {x,y,z,vx,vy,life,color,r,dust,screen,rot,vr}
var milestone := 50
var popups: Array = []       # {text, t}
var over_t := 0.0
var sfx := {}                # {text, t, rot}
var snap := false            # testler: poz yumuşatmasız
var last_pose := {}

func _init() -> void:
	fx.randomize()
	# menü sahnesi: amca beklesin
	rng.seed = 1
	next_hx = 3.0
	gen_hazards(15.0)
	shop_rng.seed = 3
	next_shop_x = -1.2
	gen_shops(15.0)

func front() -> float:
	return feet[front_idx]

func back() -> float:
	return feet[1 - front_idx]

static func speed_at(d: float) -> float:
	return 1.2 + 0.8 * minf(1.0, maxf(0.0, d) / 300.0)

func _pick(list: Array) -> String:
	return list[fx.randi() % list.size()]

# ---------- Tehlike üretimi ----------
func gen_hazards(up_to: float) -> void:
	while next_hx < up_to:
		var d := next_hx
		var types := ["crack"]
		if d > 5.0: types.append("banana")
		if d > 10.0: types.append("puddle")
		if d > 25.0: types.append("cat")
		var tip: String = types[int(rng.randf() * types.size())]
		var w: float
		match tip:
			"crack": w = 0.18 + rng.randf() * 0.14
			"banana": w = 0.22 + rng.randf() * 0.06
			"puddle": w = 0.40 + rng.randf() * (0.25 + 0.25 * minf(1.0, d / 150.0))
			_: w = 0.60 + rng.randf() * 0.15
		w = minf(0.90, w)
		var h := Tehlike.new()
		h.x = d; h.w = w; h.tip = tip; h.tohum = rng.randi() % 1000000 + 1
		hazards.append(h)
		var spread := maxf(0.35, 2.2 - d / 90.0)
		next_hx = d + w + 0.45 + rng.randf() * spread
	var f := front()
	while hazards.size() and hazards[0].x + hazards[0].w < f - 8.0:
		hazards.pop_front()

func hazard_at(x: float) -> Tehlike:
	for h in hazards:
		var ov := minf(x + FOOT, h.x + h.w) - maxf(x - FOOT, h.x)
		if ov > OVERLAP:
			return h
	return null

# ---------- Dükkânlar ----------
func gen_shops(up_to: float) -> void:
	while next_shop_x < up_to:
		var tip: String = SHOP_KEYS[int(shop_rng.randf() * SHOP_KEYS.size())]
		if shops.size() and shops[-1].tip == tip:
			tip = SHOP_KEYS[(SHOP_KEYS.find(tip) + 1) % SHOP_KEYS.size()]
		var s := Dukkan.new()
		s.x = next_shop_x; s.w = SHOP_TYPES[tip].w; s.tip = tip
		shops.append(s)
		next_shop_x += s.w + 5.0 + shop_rng.randf() * 7.0
	var f := front()
	while shops.size() and shops[0].x + shops[0].w < f - 10.0:
		shops.pop_front()

static func keeper_x(s: Dukkan) -> float:
	return s.x + s.w * 0.72

func _say(s: Dukkan, list: Array, state: String, dur := 1.8) -> void:
	s.said = _pick(list); s.say_t = dur; s.state = state; s.react = 0.0

func step_shops(dt: float) -> void:
	var f := front()
	for s in shops:
		s.react += dt
		if s.say_t > 0.0:
			s.say_t -= dt
			if s.say_t <= 0.0 and mode == "play":
				s.said = ""; s.state = "idle"
		if mode != "play":
			continue
		var d := keeper_x(s) - f
		if not s.greeted and d < 1.6 and d > -1.0:
			s.greeted = true
			_say(s, SHOP_TYPES[s.tip].greet, "greet")
			ses.emit("hey", "")
		if holding and reach > 1.12 and not s.warned and absf(d) < 2.5:
			s.warned = true
			_say(s, WARN, "warn", 1.4)
		if not holding:
			s.warned = false

func shops_witness() -> void:
	var f := front()
	var en: Dukkan = null
	var bd := 4.5
	for s in shops:
		var d := absf(keeper_x(s) - f)
		if d < bd:
			bd = d; en = s
	if en:
		if en.tip == "kahve": _say(en, LAUGH, "laugh", 99.0)
		else: _say(en, SHOCK, "shock", 99.0)
		witness = SHOP_TYPES[en.tip].name
	for s in shops:
		if s != en and s.state != "idle":
			s.state = "idle"; s.said = ""

func shops_cheer() -> void:
	var f := front()
	for s in shops:
		if absf(keeper_x(s) - f) < 5.0:
			_say(s, CHEER, "clap", 99.0)

# ---------- Oyun akışı ----------
func reset(tohum: int) -> void:
	rng.seed = tohum
	mode = "play"; paused = false
	feet = [0.0, 0.35]; front_idx = 1
	holding = false; hold_t = 0.0; reach = R0; landing = {}; sfx = {}
	pelvis = Vector2(0.18, 0.9)
	bag_ok = false
	hazards = []; next_hx = 2.6
	reason = ""; fall_t = 0.0; rag = null; new_best = false; steps = 0; freeze = 0.0; shake = 0.0
	particles = []; popups = []; milestone = 50; over_t = 0.0; relief = 0.0
	cam_x = 0.2
	shops = []; next_shop_x = 3.2; shop_rng.seed = tohum ^ 0x5eed; witness = ""
	gen_hazards(front() + 20.0)
	gen_shops(front() + 25.0)

func press() -> void:
	if mode != "play" or paused or holding or not landing.is_empty():
		return
	holding = true; hold_t = 0.0; reach = R0
	ses.emit("lift", "")

func release() -> void:
	if not holding:
		return
	holding = false
	landing = {"t": 0.0, "x": front() + reach}

func cancel_hold() -> void:
	holding = false; hold_t = 0.0; reach = R0

func _land() -> void:
	var x: float = landing.x
	landing = {}
	var bi := 1 - front_idx
	feet[bi] = x; front_idx = bi
	if reach > 0.85: relief = 0.7
	reach = R0; hold_t = 0.0; steps += 1
	var h := hazard_at(x)
	if h:
		h.hit = true
		fall(h.tip, h)
		return
	ses.emit("step", "")
	if front() >= milestone:
		popups.append({"text": str(milestone) + " m!", "t": 0.0})
		ses.emit("ding", "")
		milestone += 50
	gen_hazards(front() + 20.0)
	gen_shops(front() + 25.0)

func fall(neden: String, h: Tehlike) -> void:
	mode = "fall"; reason = neden; fall_t = 0.0
	holding = false; landing = {}
	rag = make_ragdoll(pose_now(1.0 / 60.0), neden)
	ses.emit("fall", neden)
	shops_witness()
	sfx = {"text": SFX[neden], "t": 0.0, "rot": (fx.randf() - 0.5) * 0.28}
	if neden == "puddle": splash(h.x + h.w / 2.0, 18, Color("#7cc4f2"))
	if neden == "cat": splash(h.x + h.w / 2.0, 10, Color("#f2a65a"))

func game_over() -> void:
	mode = "over"; over_t = 0.0
	var d := front()
	if d > best:
		new_best = best > 0.5
		best = d
		if new_best:
			ses.emit("record", "")
			confetti()
			shops_cheer()

# ---------- Simülasyon adımı ----------
func step(dt: float) -> void:
	if freeze > 0.0:
		freeze -= dt
		return
	time += dt
	if paused:
		return
	if mode == "play":
		if holding:
			hold_t += dt
			reach = R0 + speed_at(front()) * hold_t
			if reach > RMAX:
				fall("split", null)
		elif not landing.is_empty():
			landing.t += dt
			if landing.t >= LAND_T:
				_land()
	elif mode == "fall":
		fall_t += dt
		step_ragdoll(dt)
		if fall_t >= FALL_T:
			game_over()
	elif mode == "over":
		over_t += dt
		if rag: step_ragdoll(dt)
	for h in hazards:
		if h.hit: h.hit_t += dt
	step_shops(dt)
	step_particles(dt)
	for p in popups: p.t += dt
	if not sfx.is_empty(): sfx.t += dt
	if relief > 0.0: relief = maxf(0.0, relief - dt)
	popups = popups.filter(func(p): return p.t < 1.4)
	if shake > 0.0: shake = maxf(0.0, shake - dt * 4.0)
	if not last_pose.is_empty():
		step_bag(last_pose.handF, dt)

# ---------- Poz (yürürken) ----------
static func ik(hip: Vector2, ank: Vector2, l1: float, l2: float) -> Array:
	var dv := ank - hip
	var d := dv.length()
	var dmax := l1 + l2 - 1e-4
	if d > dmax:
		ank = hip + dv / d * dmax; d = dmax
	d = maxf(d, absf(l1 - l2) + 1e-3)
	var a := acos(clampf((l1 * l1 + d * d - l2 * l2) / (2.0 * l1 * d), -1.0, 1.0))
	var base := atan2(dv.y, dv.x)
	return [hip + Vector2(cos(base + a), sin(base + a)) * l1, ank]

## Anlık poz. dt: kare süresi (yumuşatma kare hızından bağımsız olsun diye); 0 = yumuşatma yok.
func pose_now(dt: float) -> Dictionary:
	if mode in ["fall", "over"] and rag:
		return rag_pose()
	var t := time
	var f := front()
	var b := back()
	var swing := Vector2(b, ANK)
	var swing_ang := 0.0
	if holding:
		var e := minf(1.0, hold_t / 0.16)
		var ee := e * e * (3.0 - 2.0 * e)
		swing.x = b + (f + reach - b) * ee
		swing.y = ANK + 0.13 * sin(ee * PI * 0.5) + 0.02
		swing_ang = 0.25
		if reach > 1.12: swing.y += sin(t * 45.0) * 0.012
	elif not landing.is_empty():
		var k: float = landing.t / LAND_T
		swing.x = landing.x
		swing.y = ANK + 0.15 * (1.0 - k)
		swing_ang = 0.25 * (1.0 - k)
	var stance := Vector2(f, ANK)
	var tx: float
	if holding: tx = f - 0.04 + minf(0.32, reach * 0.24)
	elif not landing.is_empty(): tx = (f + landing.x) / 2.0 - 0.05
	else: tx = (b + f) / 2.0
	var sm := 1.0 if (snap or dt <= 0.0) else 1.0 - pow(1.0 - 0.18, dt * 60.0)
	var smy := 1.0 if (snap or dt <= 0.0) else 1.0 - pow(1.0 - 0.3, dt * 60.0)
	pelvis.x += (tx - pelvis.x) * sm
	var late: bool = not landing.is_empty() and landing.t > LAND_T * 0.6
	var hy := minf(0.9, _reach_y(f))
	if not holding and landing.is_empty(): hy = minf(hy, _reach_y(b))
	if late: hy = minf(hy, _reach_y(landing.x) + 0.04)
	hy += sin(t * 2.4) * 0.006
	pelvis.y += (hy - pelvis.y) * smy
	# kesin kısıt: yere basan ayaklar kalçadan erişilebilir olmalı, yoksa IK ayağı kaydırır
	_keep(f)
	if not holding and landing.is_empty(): _keep(b)
	if late: _keep(landing.x)
	var hip := pelvis
	var leg_f := ik(hip, stance, THIGH, SHIN)
	var leg_b := ik(hip, swing, THIGH, SHIN)
	var lean := 0.05 + (minf(0.28, reach * 0.17) if holding else 0.0)
	if holding and reach > 1.12: lean += sin(t * 38.0) * 0.04
	var u := Vector2(sin(lean), cos(lean))
	var neck := hip + u * 0.56
	var head := neck + u * 0.25 + Vector2(0.03, 0.0)
	var ph := minf(1.0, hold_t / 0.3) if holding else 0.0
	var shoulder := neck - u * 0.06
	var arm_b := -0.15 - 0.5 * ph
	var arm_f := 0.2 + 0.35 * ph
	var elbow_b := _limb(shoulder, arm_b, 0.29)
	var hand_b := _limb(elbow_b, arm_b + 0.35, 0.27)
	var elbow_f := _limb(shoulder, arm_f, 0.29)
	var hand_f := _limb(elbow_f, arm_f - 0.1, 0.27)
	var p := {
		"hip": hip, "neck": neck, "head": head, "shoulder": shoulder,
		"kneeF": leg_f[0], "ankF": leg_f[1], "kneeB": leg_b[0], "ankB": leg_b[1],
		"footAngF": 0.0, "footAngB": swing_ang,
		"elbowF": elbow_f, "handF": hand_f, "elbowB": elbow_b, "handB": hand_b,
		"strain": maxf(0.0, (reach - 1.0) / 0.4) if holding else 0.0,
		"falling": false,
	}
	return p

func _reach_y(ax: float) -> float:
	return ANK + sqrt(maxf(0.05, pow(0.985 * LEG, 2) - pow(pelvis.x - ax, 2)))

func _keep(ax: float) -> void:
	var dmax := LEG - 2e-3
	var dx := pelvis.x - ax
	if absf(dx) > dmax * 0.97:
		dx = signf(dx) * dmax * 0.97
		pelvis.x = ax + dx
	pelvis.y = minf(pelvis.y, ANK + sqrt(dmax * dmax - dx * dx))

static func _limb(o: Vector2, a: float, l: float) -> Vector2:
	return o + Vector2(sin(a), -cos(a)) * l

# ---------- Ragdoll (Verlet) ----------
func make_ragdoll(p: Dictionary, neden: String) -> Ragdoll:
	var R := Ragdoll.new()
	for n in Ragdoll.ADLAR:
		R.p[n] = p[n]; R.pp[n] = p[n]; R.r[n] = RAG_R[n]
	var v := func(n: String, vx: float, vy: float) -> void: R.pp[n] = R.p[n] - Vector2(vx, vy) * DT
	var all := func(vx: float, vy: float) -> void:
		for n in Ragdoll.ADLAR: v.call(n, vx, vy)
	match neden:
		"banana":
			all.call(-0.6, 0.6); v.call("ankF", 4.5, 1.6); v.call("kneeF", 3.0, 1.2); v.call("ankB", 2.5, 1.0); R.slip = 0.5
		"puddle":
			all.call(-0.4, 0.4); v.call("ankF", 3.2, 1.0); v.call("kneeF", 2.0, 0.8); R.slip = 0.4
		"crack":
			all.call(1.6, 0.3); v.call("head", 2.8, 0.2); v.call("neck", 2.4, 0.2); v.call("ankF", 0.0, 0.0); v.call("kneeF", 0.4, 0.0)
		"cat":
			all.call(1.2, 3.4); v.call("ankF", 0.6, 4.0); v.call("head", 1.6, 3.6)
		_:
			v.call("ankF", 1.4, 0.0); v.call("ankB", -1.4, 0.0); v.call("hip", 0.0, -0.8); v.call("head", 0.8, -0.2)
	for ab in [["hip", "kneeF"], ["kneeF", "ankF"], ["hip", "kneeB"], ["kneeB", "ankB"], ["hip", "neck"], ["neck", "head"],
			["neck", "elbowF"], ["elbowF", "handF"], ["neck", "elbowB"], ["elbowB", "handB"], ["hip", "head"], ["kneeF", "kneeB"]]:
		R.sticks.append([ab[0], ab[1], (R.p[ab[0]] - R.p[ab[1]]).length()])
	# diz/dirsek açısını sınırlamak için en az uzaklıklar
	R.min_link = [["hip", "ankF", 0.45], ["hip", "ankB", 0.45], ["neck", "handF", 0.25], ["neck", "handB", 0.25]]
	return R

func step_ragdoll(dt: float) -> void:
	var R := rag
	R.t += dt
	for k in Ragdoll.ADLAR:
		var vel: Vector2 = (R.p[k] - R.pp[k]) * 0.998
		R.pp[k] = R.p[k]
		R.p[k] = R.p[k] + vel + Vector2(0.0, -9.8 * dt * dt)
	for _it in 8:
		for s in R.sticks:
			_relax(R, s[0], s[1], s[2], false)
		for s in R.min_link:
			_relax(R, s[0], s[1], s[2], true)
		for k in Ragdoll.ADLAR:
			var q: Vector2 = R.p[k]
			var rr: float = R.r[k]
			if q.y < rr:
				q.y = rr
				var fr := 0.995 if (R.t < R.slip and k in ["ankF", "ankB", "kneeF"]) else 0.82
				var pq: Vector2 = R.pp[k]
				pq.x = q.x - (q.x - pq.x) * fr
				R.pp[k] = pq
				R.p[k] = q
				if not R.hit_ground and k in ["hip", "head", "neck"]:
					R.hit_ground = true
					shake = 1.0; freeze = HIT_FREEZE
					ses.emit("thud", "")
					dust(q.x)

static func _relax(R: Ragdoll, a: String, b: String, l: float, only_min: bool) -> void:
	var A: Vector2 = R.p[a]
	var B: Vector2 = R.p[b]
	var dv := B - A
	var d := maxf(dv.length(), 1e-6)
	if only_min and d >= l:
		return
	var k := (d - l) / d * 0.5
	R.p[a] = A + dv * k
	R.p[b] = B - dv * k

func rag_pose() -> Dictionary:
	var P := {"falling": true, "strain": 0.0}
	for k in Ragdoll.ADLAR:
		P[k] = rag.p[k]
	P.shoulder = P.neck
	var fa := func(k: String, a: String) -> float:
		var d: Vector2 = rag.p[a] - rag.p[k]
		return atan2(d.x, -d.y)
	P.footAngF = fa.call("kneeF", "ankF")
	P.footAngB = fa.call("kneeB", "ankB")
	return P

# ---------- File poşet (sarkaç) ----------
func step_bag(hand: Vector2, dt: float) -> void:
	const L := 0.24
	if not bag_ok:
		bag = hand + Vector2(0.0, -L); bag_prev = bag; bag_ok = true
	var vel := (bag - bag_prev) * 0.985
	bag_prev = bag
	bag += vel + Vector2(0.0, -9.8 * dt * dt)
	var dv := bag - hand
	var d := maxf(dv.length(), 1e-6)
	bag = hand + dv / d * L
	if bag.y < 0.17: bag.y = 0.17   # file yarıçapı + payı: yere gömülmesin

# ---------- Parçacıklar ----------
func splash(x: float, n: int, col: Color) -> void:
	for i in n:
		particles.append({"x": x, "y": 0.05, "z": (fx.randf() - 0.5) * 0.8, "vx": (fx.randf() - 0.5) * 3.0, "vy": 1.5 + fx.randf() * 2.5,
			"life": 1.0, "color": col, "r": 0.025 + fx.randf() * 0.02, "dust": false, "screen": false})

func dust(x: float) -> void:
	for i in 14:
		particles.append({"x": x + (fx.randf() - 0.5) * 0.5, "y": 0.05, "z": (fx.randf() - 0.5) * 0.8, "vx": (fx.randf() - 0.5) * 1.6,
			"vy": fx.randf() * 1.2, "life": 0.8, "color": Color("#d8cbb4"), "r": 0.04 + fx.randf() * 0.05, "dust": true, "screen": false})

func confetti() -> void:
	var cols := ["#ff595e", "#ffca3a", "#8ac926", "#1982c4", "#6a4c93", "#ff924c"]
	for i in 90:
		particles.append({"screen": true, "x": fx.randf(), "y": -0.05 - fx.randf() * 0.3, "vx": (fx.randf() - 0.5) * 0.15,
			"vy": 0.25 + fx.randf() * 0.3, "life": 3.5, "color": Color(cols[i % cols.size()]), "r": 6.0 + fx.randf() * 6.0,
			"rot": fx.randf() * 6.0, "vr": (fx.randf() - 0.5) * 10.0, "dust": false})

func step_particles(dt: float) -> void:
	for p in particles:
		p.life -= dt
		if p.screen:
			p.x += p.vx * dt; p.y += p.vy * dt; p.rot += p.vr * dt
			continue
		p.vy -= (0.5 if p.dust else 9.8) * dt
		p.x += p.vx * dt; p.y += p.vy * dt
		if p.y < 0.01 and not p.dust:
			p.y = 0.01; p.vy *= -0.3; p.vx *= 0.6
	particles = particles.filter(func(p): return p.life > 0.0)

# ---------- Yüz ifadesi ----------
func expression(p: Dictionary) -> String:
	if p.falling:
		return "dizzy" if (rag and rag.hit_ground) else "shock"
	if mode == "menu":
		return "relief" if fmod(time, 4.2) < 1.2 else "calm"
	if p.strain > 0.55: return "strain"
	if holding: return "focus"
	if relief > 0.0: return "relief"
	var f := front()
	if mode == "play":
		for h in hazards:
			if h.x > f and h.x - f < 1.0:
				return "worried"
	return "calm"
