## Çizgi roman arayüzü: skor, menü, bitiş paneli, konuşma balonları, efekt yazıları, hız çizgileri.
## Koordinatlar 390×844 tasarım ölçeğinde (pencere genişledikçe W/H büyür).
class_name Arayuz
extends Control

const INK := Color("#141014")
const PAPER := Color("#fffaf0")
const RED := Color("#e63946")
const YEL := Color("#ffd93b")
const NARR := Color("#ffe9a8")
const GREEN := Color("#2a9d4a")

var ana                        # ana.gd (oyun, sahne, sessiz)
var pose := {}
var comic_font: Font
var body_font: Font
var W := 390.0
var H := 844.0
var SC := 100.0
var over_bas := false
var _rng := RandomNumberGenerator.new()

func _ready() -> void:
	mouse_filter = Control.MOUSE_FILTER_IGNORE
	comic_font = load("res://fontlar/bangers-latin-400-normal.woff2")
	var ext: Font = load("res://fontlar/bangers-latin-ext-400-normal.woff2")
	if comic_font is FontFile and ext:
		(comic_font as FontFile).fallbacks = [ext]
	var fv := FontVariation.new()
	fv.base_font = ThemeDB.fallback_font
	fv.variation_embolden = 0.9
	body_font = fv

# ---------- Yazı yardımcıları ----------
func _gen(f: Font, t: String, size: float) -> float:
	return f.get_string_size(t, HORIZONTAL_ALIGNMENT_LEFT, -1, int(size)).x

## Ortası (x, y) olan yazı; taban çizgisini font ölçülerinden bulur
func _yaz(f: Font, t: String, x: float, y: float, size: float, col: Color, ana_hiza := 0) -> void:
	var w := _gen(f, t, size)
	var asc := f.get_ascent(int(size))
	var desc := f.get_descent(int(size))
	var sx := x - w / 2.0 if ana_hiza == 0 else (x if ana_hiza < 0 else x - w)
	draw_string(f, Vector2(sx, y + (asc - desc) / 2.0), t, HORIZONTAL_ALIGNMENT_LEFT, -1, int(size), col)

func _yaz_kontur(f: Font, t: String, x: float, y: float, size: float, lw: float, col: Color) -> void:
	var w := _gen(f, t, size)
	var asc := f.get_ascent(int(size))
	var desc := f.get_descent(int(size))
	draw_string_outline(f, Vector2(x - w / 2.0, y + (asc - desc) / 2.0), t, HORIZONTAL_ALIGNMENT_LEFT, -1, int(size), int(lw), col)

## kalın konturlu, sert gölgeli başlık/efekt yazısı
func comic(t: String, x: float, y: float, size: float, fill := Color.WHITE, lw := -1.0, sh := 3.0, golge := INK) -> void:
	if lw < 0.0: lw = maxf(3.0, size * 0.16)
	y += size * 0.04
	if sh > 0.0:
		if lw > 0.0: _yaz_kontur(comic_font, t, x + sh, y + sh, size, lw, golge)
		_yaz(comic_font, t, x + sh, y + sh, size, golge)
	if lw > 0.0: _yaz_kontur(comic_font, t, x, y, size, lw, INK)
	_yaz(comic_font, t, x, y, size, fill)

func txt(t: String, x: float, y: float, size: float, col := INK) -> void:
	_yaz(body_font, t, x, y, size, col)

## düz köşeli kutu, kenar + sert gölge
func panel(r: Rect2, fill: Color, lw := 3.0, sh := 3.0) -> void:
	if sh > 0.0: draw_rect(Rect2(r.position + Vector2(sh, sh), r.size), INK)
	draw_rect(r, fill)
	draw_rect(r, INK, false, lw)

## anlatı kutusu (sarı)
func narr(t: String, cx: float, cy: float, size := 14.0, comic_tip := true) -> Rect2:
	var f := comic_font if comic_tip else body_font
	var w := _gen(f, t, size) + size * 1.1
	var h := size * 1.7
	var r := Rect2(cx - w / 2.0, cy - h / 2.0, w, h)
	panel(r, NARR, 2.0, 2.0)
	_yaz(f, t, cx, cy + (size * 0.06 if comic_tip else 1.0), size, INK)
	return r

func button(r: Rect2, label: String, fill: Color, basili: bool, etkin := true) -> void:
	var o := 3.0 if basili else 0.0
	var a := 1.0 if etkin else 0.55
	var rr := Rect2(r.position + Vector2(o, o), r.size)
	if not basili: draw_rect(Rect2(rr.position + Vector2(3, 3), rr.size), Color(INK, a))
	draw_rect(rr, Color(fill, a))
	draw_rect(rr, Color(INK, a), false, 3.0)
	var size := minf(28.0, r.size.y * 0.56)
	_yaz_kontur(comic_font, label, rr.get_center().x, rr.get_center().y + size * 0.04, size, 5.0, Color(INK, a))
	_yaz(comic_font, label, rr.get_center().x, rr.get_center().y + size * 0.04, size, Color(1, 1, 1, a))

## metni en fazla 2 satıra böl
func wrap2(t: String, max_w: float, size: float) -> Array:
	if _gen(comic_font, t, size) <= max_w: return [t]
	var w := t.split(" ")
	var en := [t]
	var bd := 1e9
	for i in range(1, w.size()):
		var a := " ".join(w.slice(0, i))
		var b := " ".join(w.slice(i))
		var d := maxf(_gen(comic_font, a, size), _gen(comic_font, b, size))
		if d < bd:
			bd = d; en = [a, b]
	return en

static func _kesisir(a: Rect2, b: Rect2) -> bool:
	return a.size != Vector2.ZERO and b.size != Vector2.ZERO and a.intersects(b)

## yuvarlak köşeli dikdörtgen çokgeni
static func _yuvarlak(r: Rect2, rad: float) -> PackedVector2Array:
	var p := PackedVector2Array()
	var c := [r.position + Vector2(r.size.x - rad, rad), r.position + Vector2(r.size.x - rad, r.size.y - rad),
		r.position + Vector2(rad, r.size.y - rad), r.position + Vector2(rad, rad)]
	for k in 4:
		for i in 7:
			var a := -PI / 2.0 + (k + i / 6.0) * PI / 2.0
			p.append(c[k] + Vector2(cos(a), sin(a)) * rad)
	return p

func _cokgen(p: PackedVector2Array, dolgu: Color, kenar: float) -> void:
	if kenar > 0.0:
		var q := p.duplicate()
		q.append(p[0])
		draw_polyline(q, INK, kenar, true)
		for v in p: draw_circle(v, kenar / 2.0, INK)
	draw_colored_polygon(p, dolgu)

## konuşma balonu: (x, y) baş üstü; kuyruk oraya iner
func bubble(x: float, y: float, text: String, bg := Color.WHITE, kac := Rect2()) -> Rect2:
	var fs := 17.0
	var lines := wrap2(text, 170.0, fs)
	var lh := fs * 1.05
	var tw := 0.0
	for l in lines: tw = maxf(tw, _gen(comic_font, l, fs))
	var w := tw + 20.0
	var h := lines.size() * lh + 12.0
	var tail := 14.0
	var bx := clampf(x - w * 0.35, 8.0, W - w - 8.0)
	var by := y - tail - h
	if _kesisir(Rect2(bx, by, w, h), kac): by = kac.position.y - h - 6.0
	by = maxf(8.0, by)
	var tx := clampf(x, bx + 12.0, bx + w - 12.0)
	var govde := _yuvarlak(Rect2(bx, by, w, h), minf(h / 2.0, 14.0))
	var kuyruk := PackedVector2Array([Vector2(tx - 7, by + h - 2), Vector2(x, maxf(y, by + h + 6)), Vector2(tx + 7, by + h - 2)])
	_cokgen(kuyruk, bg, 6.0)
	_cokgen(govde, bg, 6.0)
	draw_colored_polygon(kuyruk, bg)
	for i in lines.size():
		_yaz(comic_font, lines[i], bx + w / 2.0, by + 6.0 + lh * (i + 0.5) + fs * 0.05, fs, INK)
	return Rect2(bx, by, w, h)

## bağırma balonu: dikenli; (x, y) baş üstü
func shout(text: String, x: float, y: float, dir: float, bas: Rect2) -> Rect2:
	var fs := 22.0
	var t := text.replace("i", "İ").replace("ı", "I").to_upper()
	var tw := _gen(comic_font, t, fs)
	var rx := tw / 2.0 + 26.0
	var ry := fs * 0.5 + 24.0
	var cx := clampf(x + dir * (rx * 0.55), rx + 12.0, W - rx - 12.0)
	var cy := maxf(ry + 12.0, y - ry - 18.0)
	if _kesisir(Rect2(cx - rx, cy - ry, rx * 2, ry * 2), bas): cy = maxf(ry + 12.0, bas.position.y - ry - 10.0)
	var tip := Vector2(x, maxf(y - 4.0, cy + ry + 6.0))
	var pts := PackedVector2Array()
	for i in 28:
		var a := float(i) / 28.0 * TAU
		var k := 0.82 if i % 2 else 1.0
		pts.append(Vector2(cx + cos(a) * rx * k * 1.08, cy + sin(a) * ry * k * 1.12))
	var ba := atan2(tip.y - cy, tip.x - cx)
	var kuyruk := PackedVector2Array([Vector2(cx + cos(ba - 0.25) * rx * 0.7, cy + sin(ba - 0.25) * ry * 0.7), tip,
		Vector2(cx + cos(ba + 0.25) * rx * 0.7, cy + sin(ba + 0.25) * ry * 0.7)])
	_cokgen(kuyruk, PAPER, 6.0)
	_cokgen(pts, PAPER, 6.0)
	draw_colored_polygon(kuyruk, PAPER)
	_yaz(comic_font, t, cx, cy + fs * 0.06, fs, INK)
	return Rect2(cx - rx * 1.08, cy - ry * 1.12, rx * 2.16, ry * 2.24)

## patlama yıldızı içinde efekt yazısı (ÇAT!, VIIIZ!, ...); baş ve balonla kesişmez
func sfx_kutu(bas: Rect2, kac: Rect2) -> Array:
	var r := W * 0.15
	var rx := r * 1.3
	var ry := r
	var cx := clampf(bas.position.x - rx - 6.0, 12.0 + rx, W - 12.0 - rx)
	var cy := maxf(12.0 + ry, minf(H * 0.45 - ry, bas.position.y - ry))
	var kutu := Rect2(cx - rx, cy - ry, rx * 2, ry * 2)
	for k in 2:
		for a in [bas, kac]:
			if _kesisir(kutu, a):
				cy = maxf(12.0 + ry, a.position.y - ry - 8.0)
				kutu = Rect2(cx - rx, cy - ry, rx * 2, ry * 2)
	if _kesisir(kutu, bas) or _kesisir(kutu, kac):   # üstte yer yoksa öbür yana
		var sag := maxf(bas.end.x, kac.end.x) if kac.size != Vector2.ZERO else bas.end.x
		cx = clampf(sag + rx + 6.0, 12.0 + rx, W - 12.0 - rx)
	return [cx, cy, r]

func sfx_ciz(f: Dictionary, pos: Array) -> void:
	var t: float = f.t
	if t > 0.98: return
	var s := 1.15 * t / 0.1 if t < 0.1 else (1.15 - 0.15 * (t - 0.1) / 0.08 if t < 0.18 else 1.0)
	var a := 1.0 if t < 0.78 else maxf(0.0, 1.0 - (t - 0.78) / 0.2)
	var r: float = pos[2] * s
	if r < 1.0: return
	draw_set_transform(Vector2(pos[0], pos[1]), f.rot, Vector2.ONE)
	var p := PackedVector2Array()
	for i in 24:
		var an := float(i) / 24.0 * TAU
		var rr := r * (0.66 if i % 2 else 1.0)
		p.append(Vector2(cos(an) * rr * 1.3, sin(an) * rr))
	_cokgen(p, Color(YEL, a), 4.0)
	var fs := r * 0.62
	var tw := _gen(comic_font, f.text, fs)
	if tw > r * 1.75: fs *= r * 1.75 / tw
	_yaz_kontur(comic_font, f.text, 0, fs * 0.04, fs, fs * 0.24, Color(INK, a))
	_yaz(comic_font, f.text, 0, fs * 0.04, fs, Color(RED, a))
	draw_set_transform(Vector2.ZERO, 0.0, Vector2.ONE)

# ---------- Çizgiler ----------
func hiz_cizgileri(o: Oyun) -> void:
	var k := o.reach / Oyun.RMAX
	if not o.holding or k < 0.6: return
	var p: Vector2 = ana.sahne.yansit(pose.ankB.x, pose.ankB.y)
	var red := k > 0.85
	var n := 5 if red else 3
	var l := 18.0 + 22.0 * minf(1.0, (k - 0.6) / 0.4)
	var col := RED if red else Color(INK, 0.7)
	for i in n:
		var jx := (_rng.randf() - 0.5) * 3.0 if red else 0.0
		var jy := (_rng.randf() - 0.5) * 3.0 if red else 0.0
		var y := p.y + (i - (n - 1) / 2.0) * 7.0 + jy
		var x1 := p.x - 16.0 - (i % 2) * 6.0 + jx
		draw_line(Vector2(x1 - l, y), Vector2(x1, y), col, 2.0, true)

func dusus_cizgileri(o: Oyun) -> void:
	if o.mode != "fall" or o.fall_t > 0.25: return
	var p := o.fall_t / 0.25
	var c: Vector2 = ana.sahne.yansit((pose.hip.x + pose.neck.x) / 2.0, (pose.hip.y + pose.neck.y) / 2.0)
	for k in 10:
		var a := k / 10.0 * TAU + 0.31
		var r0 := 60.0 + p * 26.0
		draw_line(c + Vector2(cos(a), sin(a)) * r0, c + Vector2(cos(a), sin(a)) * (r0 + 30.0), Color(INK, 1.0 - p), 2.0, true)

func zzz(x: float, y: float, t: float) -> void:
	for k in 2:
		var zt := fmod(t * 0.6 + k * 0.5, 1.0)
		var zx := x + SC * 0.1 + zt * SC * 0.15
		var zy := y - zt * SC * 0.35
		var fs := SC * 0.2
		_yaz_kontur(comic_font, "Z", zx, zy, fs, 4.0, Color(INK, 1.0 - zt))
		_yaz(comic_font, "Z", zx, zy, fs, Color(1, 1, 1, 1.0 - zt))

# ---------- Düğmeler ----------
func sessiz_dugme() -> Rect2:
	return Rect2(W - 56.0, 12.0, 44.0, 44.0)

func sessiz_icinde(p: Vector2) -> bool:
	return sessiz_dugme().grow(6.0).has_point(p)

func _sessiz_ciz(sessiz: bool) -> void:
	var c := sessiz_dugme().get_center()
	draw_circle(c, 19.0, PAPER)
	draw_arc(c, 19.0, 0, TAU, 32, INK, 3.0, true)
	draw_colored_polygon(PackedVector2Array([c + Vector2(-10, -4), c + Vector2(-5, -4), c + Vector2(1, -10), c + Vector2(1, 10),
		c + Vector2(-5, 4), c + Vector2(-10, 4)]), INK)
	if sessiz:
		draw_line(c + Vector2(4, -5), c + Vector2(11, 5), RED, 2.5, true)
		draw_line(c + Vector2(11, -5), c + Vector2(4, 5), RED, 2.5, true)
	else:
		draw_arc(c + Vector2(2, 0), 5.0, -0.9, 0.9, 8, INK, 2.5, true)
		draw_arc(c + Vector2(2, 0), 9.5, -0.9, 0.9, 10, INK, 2.5, true)

func over_dugme() -> Rect2:
	var cw := minf(W - 48.0, 330.0)
	var ch := 300.0 if ana.oyun.witness != "" else 272.0
	var cx := (W - cw) / 2.0
	var k := minf(1.0, ana.oyun.over_t / 0.35)
	var cy := H * 0.17 + (1.0 - k) * 40.0
	return Rect2(cx + 30.0, cy + ch - 72.0, cw - 60.0, 50.0)

# ---------- Ekranlar ----------
func _hud(o: Oyun) -> void:
	if o.mode == "play" or o.mode == "fall":
		comic(str(int(o.front())) + " m", W / 2.0, 56.0, 44.0, Color.WHITE, 7.0)
		if o.best > 0.0: narr("REKOR " + str(int(o.best)) + " m", W / 2.0, 96.0, 14.0)
	_sessiz_ciz(ana.sessiz)
	for p in o.popups:
		var a := maxf(0.0, 1.0 - p.t / 1.4)
		modulate_yaz(p.text, W / 2.0, H * 0.24 - p.t * 30.0, 46.0, a)
	if o.mode == "play" and o.steps < 3 and not o.paused:
		narr("Bırak: adım at!" if o.holding else "Basılı tut: bacağını uzat", W / 2.0, H * 0.91, 17.0, false)
	if o.paused:
		draw_rect(Rect2(0, 0, W, H), Color(INK, 0.45))
		var w := minf(W - 60.0, 300.0)
		panel(Rect2((W - w) / 2.0, H * 0.38, w, 120.0), PAPER, 4.0, 6.0)
		comic("DURAKLATILDI", W / 2.0, H * 0.38 + 46.0, 36.0, YEL, 6.0)
		txt("Devam etmek için dokun", W / 2.0, H * 0.38 + 92.0, 17.0)

func modulate_yaz(t: String, x: float, y: float, size: float, a: float) -> void:
	_yaz_kontur(comic_font, t, x + 3, y + 3 + size * 0.04, size, 7.0, Color(INK, a))
	_yaz(comic_font, t, x + 3, y + 3 + size * 0.04, size, Color(INK, a))
	_yaz_kontur(comic_font, t, x, y + size * 0.04, size, 7.0, Color(INK, a))
	_yaz(comic_font, t, x, y + size * 0.04, size, Color(YEL, a))

func _menu(o: Oyun) -> void:
	var fs := minf(64.0, W * 0.16)
	draw_set_transform(Vector2(W / 2.0, H * 0.14), deg_to_rad(-4.0), Vector2.ONE)
	comic("TERLİKLİ", 0, -fs * 0.48, fs, RED, 9.0, 5.0, YEL)
	comic("AMCA", 0, fs * 0.5, fs, RED, 9.0, 5.0, YEL)
	draw_set_transform(Vector2.ZERO, 0.0, Vector2.ONE)
	narr("Pazara yürüyoruz!", W / 2.0, H * 0.14 + fs * 1.42, 17.0)
	if o.best > 0.0: narr("REKOR " + str(int(o.best)) + " m", W / 2.0, H * 0.14 + fs * 1.42 + 38.0, 14.0)
	var bw := minf(W - 32.0, 360.0)
	var by := H * 0.835
	panel(Rect2((W - bw) / 2.0, by, bw, 62.0), NARR, 2.0, 3.0)
	var fz := minf(16.0, W * 0.042)
	txt("Basılı tut: bacak uzar · Bırak: adım at", W / 2.0, by + 20.0, fz)
	txt("Çatlağa, muza, suya ve kediye basma!", W / 2.0, by + 44.0, fz, Color("#b3202c"))
	var pulse := 1.0 + 0.04 * sin(o.time * 4.0)
	var b_w := 190.0 * pulse
	var b_h := 46.0 * pulse
	button(Rect2(W / 2.0 - b_w / 2.0, H * 0.935 - b_h / 2.0, b_w, b_h), "DOKUN, BAŞLA!", GREEN, false)

func _over(o: Oyun) -> void:
	var k := minf(1.0, o.over_t / 0.35)
	draw_rect(Rect2(0, 0, W, H), Color(INK, 0.35 * k))
	var cw := minf(W - 48.0, 330.0)
	var ch := 300.0 if o.witness != "" else 272.0
	var cx := (W - cw) / 2.0
	var cy := H * 0.17 + (1.0 - k) * 40.0
	draw_set_transform(Vector2(W / 2.0, cy + ch / 2.0), deg_to_rad(1.5), Vector2.ONE)
	var ox := -W / 2.0
	var oy := -(cy + ch / 2.0)
	var al := k
	draw_rect(Rect2(cx + ox + 6, cy + oy + 6, cw, ch), Color(INK, al))
	draw_rect(Rect2(cx + ox, cy + oy, cw, ch), Color(PAPER, al))
	draw_rect(Rect2(cx + ox, cy + oy, cw, ch), Color(INK, al), false, 4.0)
	# üstte anlatı kutusu: ne oldu
	var tip: String = Oyun.TIPS.get(o.reason, "")
	var tw := _gen(body_font, tip, 15.0) + 20.0
	panel(Rect2(cx + ox - 8, cy + oy - 14, tw, 30), NARR, 2.0, 2.0)
	txt(tip, cx + ox - 8 + tw / 2.0, cy + oy + 1.0, 15.0)
	comic(Oyun.LINES.get(o.reason, "Düştün!"), W / 2.0 + ox, cy + oy + 56.0, 30.0, RED, 5.0, 2.0)
	comic(str(int(o.front())) + " m", W / 2.0 + ox, cy + oy + 120.0, 52.0, YEL, 8.0, 4.0)
	if o.new_best: comic("YENİ REKOR!", W / 2.0 + ox, cy + oy + 172.0, 24.0, RED, 4.0, 2.0)
	else: txt("Rekor: " + str(int(o.best)) + " m", W / 2.0 + ox, cy + oy + 172.0, 17.0, Color("#555555"))
	if o.witness != "": txt(o.witness + " seni gördü!", W / 2.0 + ox, cy + oy + 204.0, 15.0, Color("#9b2c2c"))
	var b := over_dugme()
	button(Rect2(b.position + Vector2(ox, oy), b.size), "TEKRAR OYNA", GREEN, over_bas, o.over_t > 0.6)
	draw_set_transform(Vector2.ZERO, 0.0, Vector2.ONE)

func _konfeti(o: Oyun) -> void:
	for p in o.particles:
		if not p.screen: continue
		var a := minf(1.0, p.life * 2.0)
		draw_set_transform(Vector2(p.x * W, p.y * H), p.rot, Vector2.ONE)
		var r := Rect2(-p.r / 2.0, -p.r / 4.0, p.r, p.r / 2.0)
		draw_rect(r, Color(p.color, a))
		draw_rect(r, Color(INK, a), false, 1.5)
	draw_set_transform(Vector2.ZERO, 0.0, Vector2.ONE)

func _draw() -> void:
	var vs := get_viewport_rect().size
	W = vs.x; H = vs.y
	SC = minf(W / 3.8, H / 7.0)
	var o: Oyun = ana.oyun
	if pose.is_empty(): return
	var sahne: Sahne = ana.sahne
	# amcanın baş kutusu (ekranda): balon ve efekt yazısı bunu kapatmaz
	var a := sahne.yansit(pose.head.x - 0.3, pose.head.y + 0.3)
	var b := sahne.yansit(pose.head.x + 0.3, pose.head.y - 0.3)
	var bas := Rect2(minf(a.x, b.x), minf(a.y, b.y), absf(b.x - a.x), absf(b.y - a.y))
	if o.mode == "play": hiz_cizgileri(o)
	dusus_cizgileri(o)
	for h in o.hazards:
		if h.tip != "cat" or absf(h.x - o.cam_x) > 7.0: continue
		var t: float = h.hit_t
		var p := sahne.yansit(h.x + h.w / 2.0 + (t * 3.5 if h.hit else 0.0) + 0.3, 0.55 + (maxf(0.0, 3.0 * t - 4.9 * t * t) if h.hit else 0.0))
		if h.hit: bubble(p.x, p.y - SC * 0.1, "MİYAV!", Color("#fff4e0"), bas)
		else: zzz(p.x, p.y, o.time)
	for s in o.shops:
		if s.said == "" or absf(Oyun.keeper_x(s) - o.cam_x) > 7.0: continue
		var p := sahne.yansit(Oyun.keeper_x(s), 1.8 if s.tip in ["kahve", "bakkal"] else 2.1, Sahne.KEEPER_Z)
		bubble(p.x, p.y, s.said, Color.WHITE, bas)
	var bagir := Rect2()
	if o.mode == "fall" and o.reason != "":
		var p := sahne.yansit(pose.head.x, pose.head.y + 0.3)
		bagir = shout(Oyun.LINES[o.reason], p.x, p.y, 1.0, bas)
	if not o.sfx.is_empty() and o.mode != "menu":
		sfx_ciz(o.sfx, sfx_kutu(bas, bagir))
	_konfeti(o)
	if o.mode == "menu": _menu(o)
	_hud(o)
	if o.mode == "over": _over(o)
