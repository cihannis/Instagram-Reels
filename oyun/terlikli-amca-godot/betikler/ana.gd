## Terlikli Amca — ana düğüm: girdi, sabit adımlı döngü, kayıt, sahne/arayüz/ses bağlantısı.
extends Node3D

const KAYIT := "user://terlikli_amca.cfg"

var oyun := Oyun.new()
var sahne: Sahne
var arayuz: Arayuz
var ses: Ses
var sessiz := false
var manuel := false            # testler: zaman yalnız tick() ile ilerler
var _acc := 0.0
var _aktif := false            # bir parmak/tuş basılı
var _kayitli_rekor := 0.0
var _js_ref: Array = []
var dusuk := false             # düşük kalite: gölge ve MSAA kapalı (yavaş telefonlar)
var _kare := 0
var _yavas := 0.0

func _ready() -> void:
	var cfg := ConfigFile.new()
	if cfg.load(KAYIT) == OK:
		oyun.best = float(cfg.get_value("oyun", "rekor", 0.0))
		sessiz = bool(cfg.get_value("oyun", "sessiz", false))
	_kayitli_rekor = oyun.best
	sahne = Sahne.new()
	add_child(sahne)
	sahne.kur(oyun)
	ses = Ses.new()
	add_child(ses)
	ses.sessiz = sessiz
	oyun.ses.connect(_ses_olayi)
	var cl := CanvasLayer.new()
	add_child(cl)
	arayuz = Arayuz.new()
	arayuz.ana = self
	cl.add_child(arayuz)
	arayuz.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	_js_kur()
	_ciz(1.0 / 60.0, true)

func _kaydet() -> void:
	var cfg := ConfigFile.new()
	cfg.set_value("oyun", "rekor", oyun.best)
	cfg.set_value("oyun", "sessiz", sessiz)
	cfg.save(KAYIT)

func _ses_olayi(ad: String, arg: String) -> void:
	ses.cal(ad, arg)
	if ad == "thud": Input.vibrate_handheld(90)
	elif ad == "fall": Input.vibrate_handheld(40)

func _process(dt: float) -> void:
	dt = minf(dt, 0.1)
	if not manuel:
		if oyun.mode != "over": ses.ortam(dt)
		_acc += dt
		while _acc >= Oyun.DT:
			oyun.step(Oyun.DT)
			_acc -= Oyun.DT
	_kalite(dt)
	if oyun.best != _kayitli_rekor:
		_kayitli_rekor = oyun.best
		_kaydet()
	_ciz(dt)

## İlk saniyelerde kare süresi uzunsa kaliteyi düşür (kontur ve toon gölge kalır)
func _kalite(dt: float) -> void:
	if dusuk or manuel or _kare > 240 or oyun.mode != "play": return
	_kare += 1
	if _kare > 60: _yavas += dt
	if _kare == 240 and _yavas / 180.0 > 0.028: dusuk_kalite()

func dusuk_kalite() -> void:
	dusuk = true
	sahne.gunes.shadow_enabled = false
	get_viewport().msaa_3d = Viewport.MSAA_DISABLED

func _ciz(dt: float, ilk := false) -> void:
	var anlik := manuel and oyun.snap
	var pose := oyun.pose_now(0.0 if anlik else dt)
	oyun.last_pose = pose
	var hedef: float = oyun.rag.p.hip.x if oyun.rag else oyun.pelvis.x
	var k := 1.0 if (anlik or ilk) else 1.0 - pow(1.0 - 0.08, dt * 60.0)
	oyun.cam_x += (hedef - oyun.cam_x) * k
	sahne.ciz(pose, oyun.expression(pose), oyun.time, oyun.cam_x, oyun.shake, ilk)
	arayuz.pose = pose
	arayuz.queue_redraw()

# ---------- Girdi ----------
func _unhandled_input(e: InputEvent) -> void:
	if e is InputEventMouseButton and e.button_index == MOUSE_BUTTON_LEFT:
		if e.pressed: _bas(e.position)
		else: _birak()
	elif e is InputEventKey and (e.keycode == KEY_SPACE or e.keycode == KEY_UP) and not e.echo:
		if e.pressed: _bas(Vector2(-1000, -1000))
		else: _birak()

func _bas(p: Vector2) -> void:
	if _aktif: return
	if arayuz.sessiz_icinde(p):
		sessiz = not sessiz
		ses.sessiz = sessiz
		_kaydet()
		return
	_aktif = true
	ses.ac()
	if oyun.paused:
		oyun.paused = false; _aktif = false; return
	if oyun.mode == "menu":
		oyun.reset(randi()); _aktif = false; return
	if oyun.mode == "over":
		if oyun.over_t > 0.6: arayuz.over_bas = true   # bırakınca yeniden başlar
		else: _aktif = false
		return
	oyun.press()

func _birak() -> void:
	if not _aktif: return
	_aktif = false
	if arayuz.over_bas:
		arayuz.over_bas = false
		if oyun.mode == "over": oyun.reset(randi())
		return
	oyun.release()

func _notification(what: int) -> void:
	if what == NOTIFICATION_APPLICATION_FOCUS_OUT or what == NOTIFICATION_WM_WINDOW_FOCUS_OUT or what == NOTIFICATION_APPLICATION_PAUSED:
		_aktif = false
		arayuz.over_bas = false if arayuz else false
		if oyun.mode == "play":
			oyun.paused = true
			oyun.cancel_hold()

# ---------- Tarayıcı test kancası (window.__oyun) ----------
func _js_kur() -> void:
	if not OS.has_feature("web"): return
	var w = JavaScriptBridge.get_interface("window")
	var o = JavaScriptBridge.create_object("Object")
	_js(o, "press", func(_a): oyun.press())
	_js(o, "release", func(_a): oyun.release())
	_js(o, "reset", func(a): oyun.reset(int(a[0]) if a.size() else 1))
	_js(o, "manual", func(a):
		manuel = bool(a[0]) if a.size() else true
		oyun.snap = manuel and not (a.size() > 1 and bool(a[1])))
	_js(o, "tick", func(a):
		for i in int(round(float(a[0]) / Oyun.DT)):
			oyun.step(Oyun.DT)
			oyun.last_pose = oyun.pose_now(0.0 if oyun.snap else Oyun.DT)
		_ciz(Oyun.DT))
	_js(o, "state", func(_a): _js_durum())
	w.__oyun = o
	JavaScriptBridge.eval("window.__oyunHazir = true")

func _js(o, ad: String, f: Callable) -> void:
	var cb = JavaScriptBridge.create_callback(f)
	_js_ref.append(cb)
	o[ad] = cb

## Durumu window.__oyunDurum'a JSON olarak yazar
func _js_durum() -> void:
	var ayak := sahne.ayaklar()
	var d := {"mode": oyun.mode, "front": oyun.front(), "back": oyun.back(), "reach": oyun.reach, "holding": oyun.holding,
		"best": oyun.best, "reason": oyun.reason, "paused": oyun.paused, "witness": oyun.witness, "steps": oyun.steps,
		"frontIdx": oyun.front_idx, "feet": oyun.feet, "ayak": [[ayak[0].x, ayak[0].y], [ayak[1].x, ayak[1].y]],
		"shops": oyun.shops.map(func(s): return {"x": s.x, "tip": s.tip, "state": s.state, "said": s.said}),
		"hazards": oyun.hazards.map(func(h): return {"x": h.x, "w": h.w, "tip": h.tip}),
		"fps": Engine.get_frames_per_second(), "dusuk": dusuk, "cizim": RenderingServer.get_rendering_info(RenderingServer.RENDERING_INFO_TOTAL_DRAW_CALLS_IN_FRAME),
		"nesne": RenderingServer.get_rendering_info(RenderingServer.RENDERING_INFO_TOTAL_OBJECTS_IN_FRAME)}
	JavaScriptBridge.eval("window.__oyunDurum = " + JSON.stringify(JSON.stringify(d)))
