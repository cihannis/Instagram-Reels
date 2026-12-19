"""Sahneleri 1080x1920 Reels videosuna dönüştürür (ffmpeg + libass)."""
from __future__ import annotations

import hashlib
import json
import os
import re
import shutil
import subprocess
import wave

import numpy as np
from concurrent.futures import ProcessPoolExecutor
from dataclasses import dataclass, field
from pathlib import Path

from PIL import Image, ImageDraw

from . import align, brand, cartoon, sfx, tts
from . import motion as mograph
from . import music as music_src

W, H, FPS = 1080, 1920, 30
IMAGE_EXT = {".jpg", ".jpeg", ".png", ".webp", ".bmp"}
VIDEO_EXT = {".mp4", ".mov", ".webm", ".mkv", ".m4v"}
DEFAULT_FONTS_DIR = "/usr/share/fonts/truetype/dejavu"


@dataclass
class Scene:
    text: str
    background: str = "gradient:#1e1b4b,#7c3aed"
    style: str | None = None
    caption: str | None = None  # ekranda farklı yazı göstermek için
    speaker: str | None = None  # characters içindeki karakter adı
    voice: str | None = None
    motion: str | None = None  # zoom-in, zoom-out, pan-left, pan-right, shake
    setting: str | None = None  # ücretsiz çizgi film: meadow, forest, night, beach, city, space, room
    cast: list = field(default_factory=list)  # sahnedeki karakter adları
    props: list = field(default_factory=list)  # star, shooting_star, sparkles, hearts, rain, snow, confetti
    objects: list = field(default_factory=list)  # konu nesneleri: [{"type": "octopus", "pos": "center", ...}]
    card: dict | None = None  # bilgi kartı: {"text": "3 KALP!", "sub": "Ahtapotun", "at": 0.5}
    transition: str | None = None  # sonraki sahneye geçiş: fade, circleopen, slideleft, wipeleft, none …
    audio: str = ""
    duration: float = 0.0
    words: list | None = None  # Whisper'dan kelime zamanları (sahne başına göre), JSON'da verilmez
    stock: str | list | None = None  # stok video arama sözcüğü (İngilizce daha çok sonuç verir)
    graphics: list = field(default_factory=list)  # kod tabanlı hareketli grafikler (reels/mograph/engine.js)
    bleep: list = field(default_factory=list)  # biiplenecek kelime sıraları ({...} ile yazılanlar)
    display: str | None = None  # altyazıda gösterilecek metin (küfürler #@!% olarak)
    ai: dict | list | None = None  # yapay zekâ 3D klip(ler): {"image": "...", "motion": "...", "seed": 7}; {Ad} -> karakter görünümü


@dataclass
class Project:
    scenes: list[Scene]
    voice: str = "Kore"
    style: str | None = None
    model: str = tts.DEFAULT_MODEL
    hook: str | None = None
    music: str | None = None
    music_volume: float = 0.12
    music_start: float = 0.0  # müziğin başından atlanacak saniye (sessiz giriş varsa)
    pause: float = 0.35
    font: str = "DejaVu Sans"
    fonts_dir: str = DEFAULT_FONTS_DIR
    font_size: int = 82
    words_per_caption: int = 4
    caption_position: str = "center"  # center | bottom
    highlight_color: str = "#FFD60A"
    tts_mode: str = "per_scene"  # per_scene | single (tüm video tek istek: ücretsiz kota dostu)
    karaoke: bool = True  # altyazıda kelimeler söylendikçe renklenir
    max_duration: float = 62.0  # aşılırsa ses en fazla %15 hızlandırılır
    brand: bool = True  # köşe logosu, kullanıcı adı, "Takip et" kartı, kapak
    sound_effects: bool = True
    sfx_volume: float = 0.5
    accent: str = "#FACC15"  # hareketli grafik vurgu rengi
    kaynaklar: list = field(default_factory=list)
    music_credit: str = ""  # bilgi kaynakları (videoya girmez, kayıt için)
    instagram: dict = field(default_factory=dict)  # {"caption": ..., "hashtags": [...]} (videoya etkisi yok)
    transition: str = "fade"
    transition_duration: float = 0.35
    progress_bar: bool = False
    characters: dict = field(default_factory=dict)  # ad -> {voice, style, look}
    ai_style: str = "3d"  # yapay zekâ klip tarzı: 3d | clay (claymation)
    base_dir: Path = field(default_factory=Path.cwd)
    dry_run: bool = False

    @classmethod
    def load(cls, path: str) -> "Project":
        p = Path(path)
        data = json.loads(p.read_text(encoding="utf-8"))
        scenes = [Scene(**s) if isinstance(s, dict) else Scene(text=s) for s in data.pop("scenes")]
        # ortak karakterler: senaryonun klasöründen yukarı doğru ilk karakterler.json
        shared: dict = {}
        for folder in [p.parent.resolve(), *p.parent.resolve().parents]:
            lib = folder / "karakterler.json"
            if lib.exists():
                shared = json.loads(lib.read_text(encoding="utf-8"))
                break
        chars = {name: dict(v) for name, v in shared.items()}
        for name, v in data.pop("characters", {}).items():
            chars[name] = {**chars.get(name, {}), **v}
        known = set(cls.__dataclass_fields__)
        extra = [k for k in data if k not in known]
        if extra:
            print(f"Uyarı: bilinmeyen alanlar yok sayıldı: {', '.join(extra)}")
        data = {k: v for k, v in data.items() if k in known}
        return cls(scenes=scenes, base_dir=p.parent.resolve(), characters=chars, **data)

    def resolve(self, path: str) -> str:
        q = Path(path)
        return str(q if q.is_absolute() else (self.base_dir / q))


def run(cmd: list[str]) -> None:
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode != 0:
        raise RuntimeError(f"ffmpeg hatası:\n{' '.join(cmd)}\n{r.stderr[-2000:]}")


# ---------- Arka planlar ----------

def _hex(c: str) -> tuple[int, int, int]:
    c = c.strip().lstrip("#")
    return tuple(int(c[i:i + 2], 16) for i in (0, 2, 4))  # type: ignore[return-value]


def _gradient_png(spec: str, out: str) -> str:
    colors = [_hex(c) for c in spec.split(",")]
    if len(colors) == 1:
        colors *= 2
    img = Image.new("RGB", (W, H))
    draw = ImageDraw.Draw(img)
    segs = len(colors) - 1
    for y in range(H):
        t = y / (H - 1) * segs
        i = min(int(t), segs - 1)
        f = t - i
        a, b = colors[i], colors[i + 1]
        draw.line([(0, y), (W, y)], fill=tuple(int(a[k] + (b[k] - a[k]) * f) for k in range(3)))
    img.save(out)
    return out


def _norm(w: str) -> str:
    return w.lower().replace("i̇", "i").strip(",.!?;:'\"()…-")


def _resolve_on(proj: Project) -> None:
    """Grafiklerde (ve idcard alanlarında) "on": "kelime" verilmişse, anlatımda o kelimenin söylendiği an "at" olur."""
    for sc in proj.scenes:
        ws = [_norm(w) for w in sc.text.split()]
        if not sc.words or len(sc.words) != len(ws):
            continue

        def when(key, lead=0.12):
            key = _norm(key)
            for k, w in enumerate(ws):
                if w.startswith(key):
                    return round(max(0.05, float(sc.words[k][0]) - lead), 2)
            return None

        for g in sc.graphics or []:
            if g.get("on"):
                t = when(g["on"], 0.35)
                if t is not None:
                    g["at"] = t
            for f in g.get("fields", []) or []:
                if isinstance(f, dict) and f.get("on"):
                    t = when(f["on"])
                    if t is not None:
                        f["at"] = t


def _add_social(proj: Project, channel: dict) -> None:
    """Seyahat temasında son sahneye 'Beğen · Paylaş · Takip et' hatırlatıcısı ekler.
    Anlatımda 'beğen' kelimesi geçiyorsa tam o ana, yoksa sahnenin son 3 saniyesine yerleşir."""
    if not proj.brand or channel.get("style") != "travel" or not proj.scenes:
        return
    sc = proj.scenes[-1]
    if not (sc.stock or sc.graphics) or any(g.get("type") == "social" for g in sc.graphics):
        return
    at = max(0.2, sc.duration - 3.0)
    ws = sc.text.split()
    if sc.words and len(sc.words) == len(ws):
        for k, w in enumerate(ws):
            if w.lower().strip(",.!?;:").startswith(("beğen", "begen")):
                at = max(0.1, float(sc.words[k][0]) - 0.15)
                break
    sc.graphics = list(sc.graphics) + [{"type": "social", "at": round(at, 2), "y": channel.get("social_y", 0.135),
                                        "follow": channel.get("cta", "TAKİP ET")}]


def _scene_clip(proj: Project, scene: Scene, idx: int, work: Path, extra: float = 0.0,
                wipe_in: bool = False, wipe_out: bool = False) -> str:
    out = str(work / f"scene_{idx:03d}.mp4")
    bg = scene.background.strip()
    frames = max(1, round((scene.duration + extra) * FPS))
    enc = ["-r", str(FPS), "-c:v", "libx264", "-preset", "medium", "-crf", "20",
           "-pix_fmt", "yuv420p", "-an", out]

    if scene.stock or scene.graphics:
        return mograph.render_scene(out, duration=scene.duration + extra, stock_query=scene.stock,
                                   graphics=scene.graphics, idx=idx, accent=proj.accent,
                                   wipe_in=wipe_in, wipe_out=wipe_out,
                                   progress=(sum(s.duration for s in proj.scenes[:idx]), sum(s.duration for s in proj.scenes))
                                   if proj.progress_bar else None)

    if scene.setting or scene.cast:
        cast = []
        for entry in scene.cast:
            entry = {"name": entry} if isinstance(entry, str) else dict(entry)
            c = proj.characters.get(entry["name"], {})
            kind = entry.get("kind") or c.get("kind", "blob")
            cast.append({"name": entry["name"], "kind": kind,
                         "color": entry.get("color") or c.get("color", cartoon.DEFAULT_COLORS.get(kind, "#22C55E")),
                         "accessory": entry.get("accessory", c.get("accessory", "")),
                         "mood": entry.get("mood") or c.get("mood"),
                         "action": entry.get("action"), "pose": entry.get("pose"),
                         "extra": tuple(sorted((k, v) for k, v in {**c, **entry}.items()
                                               if k in cartoon.HUMAN_KEYS))})
        return cartoon.render_scene(out, duration=scene.duration, audio=scene.audio,
                                    setting=scene.setting or "meadow", cast=cast,
                                    speaker=scene.speaker, props=scene.props, seed=idx * 7 + 1,
                                    fake_audio=proj.dry_run, extra=extra, objects=scene.objects,
                                    card=scene.card)

    if bg.startswith("#") or bg.startswith("gradient:"):
        png = _gradient_png(bg.removeprefix("gradient:"), str(work / f"bg_{idx:03d}.png"))
        bg, ext = png, ".png"
    else:
        bg = proj.resolve(bg)
        ext = Path(bg).suffix.lower()
        if not os.path.exists(bg):
            raise FileNotFoundError(f"Arka plan bulunamadı: {bg}")

    if ext in IMAGE_EXT:
        # Kamera hareketi (titremeyi önlemek için önce 2x büyütülür)
        motions = ["zoom-in", "pan-right", "zoom-out", "pan-left"]
        motion = scene.motion or motions[idx % len(motions)]
        n = frames
        zin, zout = f"1+0.15*on/{n}", f"1.15-0.15*on/{n}"
        cx, cy = "iw/2-(iw/zoom/2)", "ih/2-(ih/zoom/2)"
        z, x, y = {
            "zoom-in": (zin, cx, cy),
            "zoom-out": (zout, cx, cy),
            "pan-right": ("1.15", f"(iw-iw/zoom)*on/{n}", cy),
            "pan-left": ("1.15", f"(iw-iw/zoom)*(1-on/{n})", cy),
            "shake": ("1.1", f"{cx}+18*sin(on*1.7)", f"{cy}+14*cos(on*2.3)"),
            "none": ("1", "0", "0"),
        }.get(motion, (zin, cx, cy))
        vf = (f"scale={W*2}:{H*2}:force_original_aspect_ratio=increase,crop={W*2}:{H*2},"
              f"zoompan=z='{z}':d={frames}:x='{x}':y='{y}':s={W}x{H}:fps={FPS},setsar=1")
        run(["ffmpeg", "-y", "-loop", "1", "-i", bg, "-vf", vf, "-frames:v", str(frames), *enc])
    elif ext in VIDEO_EXT:
        vf = f"scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H},setsar=1,fps={FPS}"
        run(["ffmpeg", "-y", "-stream_loop", "-1", "-i", bg, "-vf", vf,
             "-frames:v", str(frames), *enc])
    else:
        raise ValueError(f"Desteklenmeyen arka plan: {bg}")
    return out


# ---------- Altyazılar (ASS) ----------

def _ass_color(hex_color: str, alpha: int = 0) -> str:
    r, g, b = _hex(hex_color)
    return f"&H{alpha:02X}{b:02X}{g:02X}{r:02X}"


def _ts(t: float) -> str:
    cs = int(round(t * 100))
    h, cs = divmod(cs, 360000)
    m, cs = divmod(cs, 6000)
    s, cs = divmod(cs, 100)
    return f"{h}:{m:02d}:{s:02d}.{cs:02d}"


def _esc(s: str) -> str:
    return s.replace("\\", "\\\\").replace("{", "(").replace("}", ")").replace("\n", " ")


def _chunks(text: str, n: int) -> list[str]:
    words = text.split()
    out, cur = [], []
    for w in words:
        cur.append(w)
        if len(cur) >= n or re.search(r"[.!?,;:…]$", w) or len(" ".join(cur)) > 22:
            out.append(" ".join(cur))
            cur = []
    if cur:
        out.append(" ".join(cur))
    return out


def build_ass(proj: Project, out: str) -> str:
    hi = _ass_color(proj.highlight_color)
    # "bottom": Reels arayüzüne (alt ~%20) çakışmayacak yükseklikte
    align, margin_v = (2, 440) if proj.caption_position == "bottom" else (5, 0)
    lines = [
        "[Script Info]", "ScriptType: v4.00+", f"PlayResX: {W}", f"PlayResY: {H}",
        "WrapStyle: 0", "ScaledBorderAndShadow: yes", "",
        "[V4+ Styles]",
        "Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, "
        "BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, "
        "BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding",
        f"Style: Caption,{proj.font},{proj.font_size},{hi if proj.karaoke else '&H00FFFFFF'},"
        f"{'&H00FFFFFF' if proj.karaoke else hi},&H00000000,&H80000000,"
        f"-1,0,0,0,100,100,0,0,1,6,3,{align},90,90,{margin_v},1",
        f"Style: Hook,{proj.font},64,&H00000000,&H00000000,{_ass_color(proj.highlight_color)},"
        "&H00000000,-1,0,0,0,100,100,0,0,3,18,0,8,80,80,300,1",
        "", "[Events]",
        "Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text",
    ]
    t = 0.0
    if proj.hook:
        end = proj.scenes[0].duration
        lines.append(f"Dialogue: 1,{_ts(0)},{_ts(end)},Hook,,0,0,0,,{_esc(proj.hook)}")
    pop = r"{\fscx85\fscy85\t(0,90,\fscx100\fscy100)}"
    for sc in proj.scenes:
        speech = sc.duration - proj.pause
        chunks = _chunks(sc.caption or sc.display or sc.text, proj.words_per_caption)
        timed = sc.words if (sc.words and not sc.caption and len(sc.words) == len(sc.text.split())) else None
        if timed:  # gerçek kelime zamanları (Whisper)
            wi = 0
            for ci, c in enumerate(chunks):
                ws = c.split()
                wt = timed[wi: wi + len(ws)]
                start = wt[0][0]
                end = timed[wi + len(ws)][0] if wi + len(ws) < len(timed) else min(speech + proj.pause, wt[-1][1] + 0.35)
                if proj.karaoke:
                    parts, cur = [], start
                    for w, (ws_, we_) in zip(ws, wt):
                        nxt = max(we_, cur + 0.05)
                        parts.append(f"{{\\kf{max(1, int((nxt - cur) * 100))}}}{_esc(w)}")
                        cur = nxt
                    body = " ".join(parts)
                else:
                    body = _esc(c)
                lines.append(f"Dialogue: 0,{_ts(t + start)},{_ts(t + max(end, start + 0.2))},Caption,,0,0,0,,{pop}{body}")
                wi += len(ws)
            t += sc.duration
            continue
        total = sum(len(c) + 3 for c in chunks)
        ct = t
        for c in chunks:
            d = speech * (len(c) + 3) / total
            if proj.karaoke:
                words = c.split()
                wtotal = sum(len(w) + 1 for w in words)
                body = " ".join(f"{{\\kf{max(1, int(d * 100 * (len(w) + 1) / wtotal))}}}{_esc(w)}" for w in words)
            else:
                body = _esc(c)
            lines.append(f"Dialogue: 0,{_ts(ct)},{_ts(ct + d)},Caption,,0,0,0,,{pop}{body}")
            ct += d
        t += sc.duration
    Path(out).write_text("\n".join(lines) + "\n", encoding="utf-8")
    return out



# ---------- Biip (sansür) ----------

BLEEP_WORD = "biip"
GRAWLIX = "#@!%"


def _prepare_bleeps(sc: Scene) -> None:
    """Metinde {kelime} ile işaretli küfürler: seslendirmeye "biip" gider (küfür Gemini'ye hiç gönderilmez),
    altyazıda #@!% görünür, son videoda o kelimenin üstüne biip sesi basılır."""
    if "{" not in sc.text:
        return
    tts_words, shown, idx = [], [], []
    for i, w in enumerate(sc.text.split()):
        m = re.match(r"^([^{]*)\{[^}]*\}(.*)$", w)
        if m:
            idx.append(i)
            tts_words.append(m.group(1) + BLEEP_WORD + m.group(2))
            shown.append(m.group(1) + GRAWLIX + m.group(2))
        else:
            tts_words.append(w)
            shown.append(w)
    sc.text, sc.display, sc.bleep = " ".join(tts_words), " ".join(shown), idx


def _word_times(proj: Project, sc: Scene) -> list[tuple[float, float]]:
    ws = sc.text.split()
    if sc.words and len(sc.words) == len(ws):
        return [tuple(x) for x in sc.words]
    speech = max(0.1, sc.duration - proj.pause)
    total = sum(len(w) + 1 for w in ws) or 1
    out, t = [], 0.0
    for w in ws:
        d = speech * (len(w) + 1) / total
        out.append((t, t + d))
        t += d
    return out


def _apply_bleeps(proj: Project, wav_path: str) -> int:
    """Anlatım sesinde işaretli kelimeleri susturup yerine 1 kHz biip koyar."""
    with wave.open(wav_path, "rb") as w:
        params = w.getparams()
        a = np.frombuffer(w.readframes(params.nframes), dtype=np.int16).astype(np.float32)
    rate, n, t0 = params.framerate, 0, 0.0
    for sc in proj.scenes:
        if sc.bleep:
            times = _word_times(proj, sc)
            for i in sc.bleep:
                st, en = times[i]
                i0, i1 = int((t0 + st - 0.03) * rate), int((t0 + en + 0.03) * rate)
                i0, i1 = max(0, i0), min(len(a), max(i1, i0 + int(0.25 * rate)))
                k = np.arange(i1 - i0)
                env = np.minimum(1, np.minimum(k, k[::-1]) / (0.006 * rate))
                a[i0:i1] = np.sin(2 * np.pi * 1000 * k / rate) * env * 0.32 * 32767
                n += 1
        t0 += sc.duration
    with wave.open(wav_path, "wb") as w:
        w.setparams(params)
        w.writeframes(np.clip(a, -32768, 32767).astype(np.int16).tobytes())
    return n

# ---------- Ses ----------

def _concat_audio(proj: Project, out: str) -> str:
    with wave.open(proj.scenes[0].audio, "rb") as w0:
        params = w0.getparams()
    with wave.open(out, "wb") as o:
        o.setparams(params)
        for sc in proj.scenes:
            with wave.open(sc.audio, "rb") as w:
                if w.getframerate() != params.framerate:
                    raise RuntimeError("Sahne sesleri farklı örnekleme hızında.")
                o.writeframes(w.readframes(w.getnframes()))
            o.writeframes(b"\x00" * int(params.framerate * proj.pause) * params.sampwidth)
    return out


# ---------- Tek istekte seslendirme ----------

def _label(name: str) -> str:
    tr = str.maketrans("çğıöşüÇĞİÖŞÜ", "cgiosuCGIOSU")
    return re.sub(r"[^A-Za-z0-9]", "", name.translate(tr)) or "Speaker"


def _single_request_tts(proj: Project, synth, cache_dir: str, work_dir: Path, voice_of,
                        dry_run: bool, log) -> None:
    """Tüm videoyu tek Gemini isteğiyle seslendirir (en fazla 2 farklı ses), sonra sahnelere böler."""
    voices = [voice_of(sc) for sc in proj.scenes]
    distinct = list(dict.fromkeys(v for v, _ in voices))
    if len(distinct) > 2:
        raise ValueError(f"tts_mode=single en fazla 2 farklı sesle çalışır, senaryoda {len(distinct)} var: "
                         f"{', '.join(distinct)}. Bir karakterin sesini diğeriyle aynı yapın.")

    if len(distinct) == 1:
        style = proj.style or voices[0][1]
        text = "\n\n".join(sc.text for sc in proj.scenes)
        prompt_style = (f"{style}. Her paragraftan sonra kısa bir duraklama yap" if style
                        else "Her paragraftan sonra kısa bir duraklama yap")
        voice_arg: str | dict = distinct[0]
    else:
        labels: dict[str, str] = {}
        for sc, (v, _) in zip(proj.scenes, voices):
            labels.setdefault(v, _label(sc.speaker or v))
        if len(set(labels.values())) < 2:
            labels = {v: f"{lbl}{k + 1}" for k, (v, lbl) in enumerate(labels.items())}
        notes = []
        for v, lbl in labels.items():
            st = next((s for (vv, s) in voices if vv == v and s), None)
            if st:
                notes.append(f"{lbl} şöyle konuşur: {st.rstrip('.')}.")
        text = "\n".join(f"{labels[v]}: {sc.text}" for sc, (v, _) in zip(proj.scenes, voices))
        prompt_style = ("Aşağıdaki Türkçe konuşmayı seslendir, her replikten sonra kısa bir duraklama yap. "
                        + " ".join(notes) + " Konuşma").strip()
        voice_arg = {lbl: v for v, lbl in labels.items()}

    key = hashlib.sha1(json.dumps([text, voice_arg, prompt_style, proj.model, dry_run],
                                  ensure_ascii=False).encode()).hexdigest()[:16]
    full = os.path.join(cache_dir, f"full_{key}.wav")
    if not os.path.exists(full):
        log(f"Tüm video tek istekte seslendiriliyor ({len(proj.scenes)} sahne, {len(distinct)} ses)…")
        synth(text, full, voice=voice_arg, style=prompt_style, model=proj.model)
    else:
        log("Seslendirme önbellekten")
    outs = [str(work_dir / f"voice_{i:03d}.wav") for i in range(len(proj.scenes))]
    words = [sc.text.split() for sc in proj.scenes]
    times = None
    if not dry_run:
        log("Whisper ile kelime zamanları bulunuyor…")
        hyp = align.transcribe(full, " ".join(sc.text for sc in proj.scenes))
        times = align.align([w for ws in words for w in ws], hyp) if hyp else None
    if times:
        cuts = align.scene_boundaries(words, times)
        tts.split_at(full, cuts, outs)
        starts = [0.0] + cuts
        idx = 0
        for k, sc in enumerate(proj.scenes):
            sc.words = [(s - starts[k], e - starts[k]) for s, e in times[idx: idx + len(words[k])]]
            idx += len(words[k])
        log(f"  Hizalama tamam: sahne sınırları {', '.join(f'{c:.1f}' for c in cuts)} sn")
    if os.environ.get("REELS_ALIGN_DEBUG"):
        log("WHISPER: " + " | ".join(f"{w}@{a:.1f}" for w, a, _ in (hyp or [])))
        if times:
            flat = [w for ws in words for w in ws]
            log("ESLESME: " + " | ".join(f"{w}@{a:.1f}" for w, (a, _) in zip(flat, times)))
        raise SystemExit("Yalnızca hizalama denemesi (REELS_ALIGN_DEBUG).")
    else:
        tts.split_on_silences(full, [len(sc.text) + 8 for sc in proj.scenes], outs)
    for sc, o in zip(proj.scenes, outs):
        sc.audio = o


def _ai_clips(proj: Project, log=print) -> None:
    """"ai" alanı olan sahnelere FLUX + Wan 2.2 ile 3D klip üretir (önbellekli: .cache/wan) ve stok yerine koyar."""
    import hashlib
    todo = [sc for sc in proj.scenes if sc.ai]
    if not todo:
        return
    from . import wan
    cache = Path(os.environ.get("WAN_CACHE", ".cache/wan"))
    cache.mkdir(parents=True, exist_ok=True)

    def fill(t: str) -> str:
        for name, c in proj.characters.items():
            t = t.replace("{" + name + "}", c.get("look", name))
        return t

    for k, sc in enumerate(todo):
        clips = []
        for spec in (sc.ai if isinstance(sc.ai, list) else [sc.ai]):
            img_p, mot = fill(spec["image"]), fill(spec.get("motion", ""))
            seed = int(spec.get("seed", 7))
            pre_img, pre_mot, stop_fps = wan.STYLES.get(proj.ai_style, wan.STYLES["3d"])
            tag = "" if proj.ai_style == "3d" else proj.ai_style + "|"  # 3d anahtarları eskisiyle aynı kalsın
            key = hashlib.sha1(f"v1|{tag}{img_p}|{mot}|{seed}".encode()).hexdigest()[:16]
            mp4, png = cache / f"{key}.mp4", cache / f"{key}.png"
            if not mp4.exists():
                log(f"  3D klip üretiliyor: {spec['image'][:70]}…")
                if not png.exists() and not wan.make_image(pre_img + img_p, str(png), seed=seed):
                    raise RuntimeError("Görsel üretilemedi (kota?)")
                raw = str(mp4) + ".raw.mp4" if stop_fps else str(mp4)
                if not wan.generate(pre_mot + (mot or img_p), raw, image=str(png), seconds=float(spec.get("seconds", 5))):
                    raise RuntimeError("Klip üretilemedi (ZeroGPU kotası dolmuş olabilir)")
                if stop_fps:  # stop-motion hissi: kareleri seyrelt (saniyede 12 poz)
                    subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", raw, "-vf", f"fps={stop_fps}", "-c:v", "libx264",
                                    "-crf", "15", "-pix_fmt", "yuv420p", str(mp4)], check=True)
            else:
                log(f"  3D klip önbellekten: {key}")
            clips.append("file:" + str(mp4.resolve()))
            if spec.get("lipsync"):
                sc._lipsync = len(clips) - 1  # sesten sonra bu klibe dudak senkronu uygulanacak
        sc.stock = {"clips": clips} if len(clips) > 1 else clips[0]


def _lipsync(proj: Project, log=print) -> None:
    """"lipsync": true işaretli yapay zekâ klibinin ağzını sahnenin sesine göre yeniden çizer (LatentSync).
    Önbellekli; başarısızsa (kota) klip olduğu gibi kalır, video yine üretilir."""
    import hashlib
    from . import wan
    cache = Path(os.environ.get("WAN_CACHE", ".cache/wan"))
    for sc in proj.scenes:
        k = getattr(sc, "_lipsync", None)
        if k is None or not sc.audio:
            continue
        clips = sc.stock["clips"] if isinstance(sc.stock, dict) else [sc.stock]
        src = clips[k][5:]
        dur = min(8.0, tts.wav_duration(sc.audio))
        key = hashlib.sha1((Path(src).name + "|" + hashlib.sha1(open(sc.audio, "rb").read()).hexdigest()).encode()).hexdigest()[:16]
        out = cache / f"{key}_ls.mp4"
        if not out.exists():
            log(f"  Dudak senkronu: {sc.speaker or ''} — {sc.text[:40]}…")
            vin, ain = str(cache / f"{key}_in.mp4"), str(cache / f"{key}_in.wav")
            # klibi ses süresine uydur (gerekirse ileri-geri oynatarak uzat), 25 fps
            subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", src, "-filter_complex",
                            "[0:v]split[a][b];[b]reverse[r];[a][r]concat=n=2:v=1,fps=25,loop=3:size=400[v]", "-map", "[v]",
                            "-t", f"{dur:.2f}", "-c:v", "libx264", "-crf", "16", "-pix_fmt", "yuv420p", vin], check=True)
            subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", sc.audio, "-t", f"{dur:.2f}", "-ac", "1", "-ar", "16000", ain], check=True)
            if not wan.lipsync(vin, ain, str(out)):
                log("  Dudak senkronu yapılamadı (kota?), klip olduğu gibi kullanılıyor.")
                continue
        clips[k] = "file:" + str(out.resolve())
        sc.stock = {"clips": clips} if len(clips) > 1 else clips[0]


# ---------- Ana akış ----------

def make(script_path: str, output: str, *, dry_run: bool = False, keep_work: bool = False,
         cache_dir: str = ".cache/tts", log=print) -> str:
    proj = Project.load(script_path)
    proj.dry_run = dry_run
    _ai_clips(proj, log)
    for sc in proj.scenes:
        _prepare_bleeps(sc)
    synth = tts.synthesize_silent if dry_run else tts.synthesize
    os.makedirs(cache_dir, exist_ok=True)
    work = Path(output).with_suffix("").as_posix() + "_work"
    work_dir = Path(work)
    work_dir.mkdir(parents=True, exist_ok=True)

    # 1) Seslendirme (önbellekli: aynı metin tekrar ücretlendirilmez)
    def voice_of(sc: Scene) -> tuple[str, str | None]:
        char = proj.characters.get(sc.speaker or "", {})
        return (sc.voice or char.get("voice") or proj.voice,
                sc.style or char.get("style") or proj.style)

    if proj.tts_mode == "single":
        _single_request_tts(proj, synth, cache_dir, work_dir, voice_of, dry_run, log)
    else:
        for i, sc in enumerate(proj.scenes, 1):
            voice, style = voice_of(sc)
            key = hashlib.sha1(json.dumps([sc.text, voice, style, proj.model, dry_run]).encode()).hexdigest()[:16]
            sc.audio = os.path.join(cache_dir, f"{key}.wav")
            who = f" ({sc.speaker}/{voice})" if sc.speaker else ""
            if not os.path.exists(sc.audio):
                log(f"[{i}/{len(proj.scenes)}] Seslendiriliyor{who}: {sc.text[:50]}…")
                synth(sc.text, sc.audio, voice=voice, style=style, model=proj.model)
            else:
                log(f"[{i}/{len(proj.scenes)}] Ses önbellekten{who}: {sc.text[:50]}…")
        if not dry_run:
            for sc in proj.scenes:
                hyp = align.transcribe(sc.audio, sc.text)
                sc.words = align.align(sc.text.split(), hyp) if hyp else None
    for sc in proj.scenes:
        sc.duration = tts.wav_duration(sc.audio) + proj.pause

    # süre sınırı: biraz uzunsa sesi fark ettirmeden hızlandır
    total = sum(sc.duration for sc in proj.scenes)
    if total > proj.max_duration:
        factor = total / proj.max_duration
        if factor <= 1.15:
            log(f"Süre {total:.1f}s > {proj.max_duration:.0f}s: ses {factor:.2f}x hızlandırılıyor")
            for i, sc in enumerate(proj.scenes):
                fast = str(work_dir / f"fast_{i:03d}.wav")
                run(["ffmpeg", "-y", "-i", sc.audio, "-filter:a", f"atempo={factor:.4f}", fast])
                sc.audio = fast
                sc.duration = tts.wav_duration(fast) + proj.pause
                if sc.words:
                    sc.words = [(a / factor, b / factor) for a, b in sc.words]
        else:
            log(f"UYARI: video {total:.1f}s, sınır {proj.max_duration:.0f}s. Metni kısaltın.")

    # 2) Sahne videoları (paralel); geçiş için her sahne (sonuncusu hariç) biraz uzun çizilir
    T = proj.transition_duration
    trans = [(sc.transition or proj.transition) for sc in proj.scenes]
    # "wipe": kod tabanlı perde geçişi; perde sahne içinde çizilir, kesme perdenin arkasında kalır
    extras = [T if (i < len(proj.scenes) - 1 and trans[i] not in ("none", "wipe")) else 0.0 for i in range(len(proj.scenes))]
    last = len(proj.scenes) - 1
    channel = brand.load_channel(proj.base_dir)
    _lipsync(proj, log)
    _resolve_on(proj)
    _add_social(proj, channel)
    log(f"{len(proj.scenes)} sahne çiziliyor…")
    with ProcessPoolExecutor(max_workers=max(1, min(len(proj.scenes), os.cpu_count() or 2))) as ex:
        futs = [ex.submit(_scene_clip, proj, sc, i, work_dir, extras[i],
                          i > 0 and trans[i - 1] == "wipe", i < last and trans[i] == "wipe")
                for i, sc in enumerate(proj.scenes)]
        clips = [f.result() for f in futs]

    # 3) Ses + altyazı + müzik
    narration = _concat_audio(proj, str(work_dir / "narration.wav"))
    if any(sc.bleep for sc in proj.scenes):
        log(f"Biip: {_apply_bleeps(proj, narration)} kelime sansürlendi.")
    ass = build_ass(proj, str(work_dir / "captions.ass"))
    total = sum(s.duration for s in proj.scenes)
    sub_filter = f"subtitles=filename='{ass}':fontsdir='{proj.resolve(proj.fonts_dir)}'"

    cmd = ["ffmpeg", "-y"]
    for c in clips:
        cmd += ["-i", c]
    na = len(clips)
    cmd += ["-i", narration]
    nxt = na + 1
    sfx_idx = ov_idx = ec_idx = None
    if proj.sound_effects:
        sfx_wav = sfx.render(sfx.events_for(proj.scenes, trans), total, str(work_dir / "sfx.wav"), proj.sfx_volume)
        cmd += ["-i", sfx_wav]
        sfx_idx, nxt = nxt, nxt + 1
    if proj.brand:
        ov = brand.overlay(channel, str(work_dir / "overlay.png"))
        ec = brand.endcard(channel, str(work_dir / "endcard.png"))
        cmd += ["-loop", "1", "-t", f"{total:.3f}", "-i", ov, "-loop", "1", "-t", f"{total:.3f}", "-i", ec]
        ov_idx, ec_idx, nxt = nxt, nxt + 1, nxt + 2
    vparts, prev, offset = [], "[0:v]", 0.0
    for i in range(1, len(clips)):
        offset += proj.scenes[i - 1].duration
        lab = f"[x{i}]"
        if extras[i - 1] > 0:
            vparts.append(f"{prev}[{i}:v]xfade=transition={trans[i - 1]}:duration={T}:offset={offset:.3f}{lab}")
        else:
            vparts.append(f"{prev}[{i}:v]concat=n=2:v=1:a=0{lab}")
        prev = lab
    if proj.brand:
        ec_start = max(0.0, total - min(3.0, proj.scenes[-1].duration))
        vparts.append(f"{prev}[{ov_idx}:v]overlay=0:0[vb]")
        vparts.append(f"[{ec_idx}:v]format=rgba,fade=t=in:st={ec_start:.2f}:d=0.35:alpha=1[ecf]")
        vparts.append(f"[vb][ecf]overlay=0:0:enable='gte(t,{ec_start:.2f})'[vc]")
        prev = "[vc]"
    vchain = (";".join(vparts) + ";") if vparts else ""
    vfilter = f"{vchain}{prev}{sub_filter},fade=t=in:st=0:d=0.25,fade=t=out:st={max(0, total - 0.4):.2f}:d=0.4[v]"
    amix_in = [f"[{na}:a]"]
    apre = ""
    if sfx_idx is not None:
        # Konuşma sırasında efektleri biraz kıs (ducking): ses hep net duyulsun, aralarda efektler parlasın.
        apre = (f"[{na}:a]asplit=2[nv][nk];[{sfx_idx}:a]aresample=48000[sx];"
                f"[nk]aresample=48000[nk2];"
                f"[sx][nk2]sidechaincompress=threshold=0.06:ratio=2:attack=8:release=250:makeup=1[sxd];")
        amix_in = ["[nv]", "[sxd]"]
    music_path = None
    if proj.music:
        if proj.music.startswith("commons:"):
            music_path, credit = music_src.fetch(proj.music)
            if credit:
                proj.music_credit = credit
                log(credit)
        else:
            music_path = proj.resolve(proj.music)
    if music_path:
        cmd += ["-ss", f"{proj.music_start:.2f}", "-stream_loop", "-1", "-i", music_path]
        fade = max(0.0, total - 2.0)
        # müzik: ses seviyesi eşitlenir, konuşma sırasında kısılır (ducking), başta/sonda yumuşak geçiş
        if amix_in[0] == "[nv]":
            apre = apre.replace("asplit=2[nv][nk]", "asplit=3[nv][nk][nm]")
        else:
            apre += f"[{na}:a]asplit=2[nv][nm];"
            amix_in[0] = "[nv]"
        apre += (f"[{nxt}:a]aresample=48000,loudnorm=I=-18:TP=-2:LRA=11,volume={proj.music_volume * 4:.3f},"
                 f"afade=t=in:st=0:d=1.2,afade=t=out:st={fade:.2f}:d=2[mraw];[nm]aresample=48000[nm2];"
                 f"[mraw][nm2]sidechaincompress=threshold=0.03:ratio=5:attack=30:release=450[m];")
        amix_in.append("[m]")
    if len(amix_in) > 1:
        afilter = f"{apre}{''.join(amix_in)}amix=inputs={len(amix_in)}:duration=first:normalize=0[a]"
    else:
        afilter = f"{amix_in[0]}anull[a]"
    cmd += ["-filter_complex", f"{vfilter};{afilter}",
            "-map", "[v]", "-map", "[a]", "-t", f"{total:.3f}",
            "-c:v", "libx264", "-preset", "medium", "-crf", "20", "-pix_fmt", "yuv420p",
            "-profile:v", "high", "-c:a", "aac", "-b:a", "192k", "-ar", "48000",
            "-movflags", "+faststart", output]
    cartoon_mode = any(sc.cast or sc.setting for sc in proj.scenes)
    cover_path = str(Path(output).with_suffix("")) + "_kapak.png"
    if proj.brand and cartoon_mode:
        brand.cover(proj, channel, cover_path)
        log(f"Kapak: {cover_path}")
    log("Final video oluşturuluyor…")
    run(cmd)
    if proj.brand and not cartoon_mode:  # gerçek video: kanca sahnesi tam açıldığı an kapak olur
        at = max(0.5, proj.scenes[0].duration - 0.9)  # geçiş bulanıklığından önce
        run(["ffmpeg", "-y", "-v", "error", "-ss", f"{at:.2f}", "-i", output, "-frames:v", "1", cover_path])
        log(f"Kapak: {cover_path}")
    if not keep_work:
        shutil.rmtree(work_dir, ignore_errors=True)
    if proj.music_credit:
        Path(str(Path(output).with_suffix("")) + "_atif.txt").write_text(proj.music_credit + "\n", encoding="utf-8")
    log(f"Hazır: {output} ({total:.1f}s)")
    return output
