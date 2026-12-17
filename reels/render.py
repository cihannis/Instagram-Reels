"""Sahneleri 1080x1920 Reels videosuna dönüştürür (ffmpeg + libass)."""
from __future__ import annotations

import hashlib
import json
import os
import re
import shutil
import subprocess
import wave
from dataclasses import dataclass, field
from pathlib import Path

from PIL import Image, ImageDraw

from . import cartoon, images, tts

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
    image_prompt: str | None = None  # Gemini ile çizgi film görseli üret
    speaker: str | None = None  # characters içindeki karakter adı
    voice: str | None = None
    motion: str | None = None  # zoom-in, zoom-out, pan-left, pan-right, shake
    setting: str | None = None  # ücretsiz çizgi film: meadow, forest, night, beach, city, space, room
    cast: list = field(default_factory=list)  # sahnedeki karakter adları
    props: list = field(default_factory=list)  # star, shooting_star, sparkles, hearts, rain, snow, confetti
    audio: str = ""
    duration: float = 0.0


@dataclass
class Project:
    scenes: list[Scene]
    voice: str = "Kore"
    style: str | None = None
    model: str = tts.DEFAULT_MODEL
    hook: str | None = None
    music: str | None = None
    music_volume: float = 0.12
    pause: float = 0.35
    font: str = "DejaVu Sans"
    fonts_dir: str = DEFAULT_FONTS_DIR
    font_size: int = 82
    words_per_caption: int = 4
    caption_position: str = "center"  # center | bottom
    highlight_color: str = "#FFD60A"
    tts_mode: str = "per_scene"  # per_scene | single (tüm video tek istek: ücretsiz kota dostu)
    art_style: str = images.DEFAULT_ART_STYLE
    image_model: str = images.DEFAULT_MODEL
    characters: dict = field(default_factory=dict)  # ad -> {voice, style, look}
    reference_images: list = field(default_factory=list)
    consistent_characters: bool = True
    base_dir: Path = field(default_factory=Path.cwd)
    dry_run: bool = False

    @classmethod
    def load(cls, path: str) -> "Project":
        p = Path(path)
        data = json.loads(p.read_text(encoding="utf-8"))
        scenes = [Scene(**s) if isinstance(s, dict) else Scene(text=s) for s in data.pop("scenes")]
        return cls(scenes=scenes, base_dir=p.parent.resolve(), **data)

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


def _scene_clip(proj: Project, scene: Scene, idx: int, work: Path) -> str:
    out = str(work / f"scene_{idx:03d}.mp4")
    bg = scene.background.strip()
    frames = max(1, round(scene.duration * FPS))
    enc = ["-r", str(FPS), "-c:v", "libx264", "-preset", "medium", "-crf", "20",
           "-pix_fmt", "yuv420p", "-an", out]

    if (scene.setting or scene.cast) and not scene.image_prompt:
        cast = []
        for name in scene.cast:
            c = proj.characters.get(name, {})
            kind = c.get("kind", "blob")
            cast.append({"name": name, "kind": kind,
                         "color": c.get("color", cartoon.DEFAULT_COLORS.get(kind, "#22C55E")),
                         "accessory": c.get("accessory", "")})
        return cartoon.render_scene(out, duration=scene.duration, audio=scene.audio,
                                    setting=scene.setting or "meadow", cast=cast,
                                    speaker=scene.speaker, props=scene.props, seed=idx * 7 + 1,
                                    fake_audio=proj.dry_run)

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
        f"Style: Caption,{proj.font},{proj.font_size},&H00FFFFFF,{hi},&H00000000,&H80000000,"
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
        chunks = _chunks(sc.caption or sc.text, proj.words_per_caption)
        total = sum(len(c) + 3 for c in chunks)
        ct = t
        for c in chunks:
            d = speech * (len(c) + 3) / total
            lines.append(f"Dialogue: 0,{_ts(ct)},{_ts(ct + d)},Caption,,0,0,0,,{pop}{_esc(c)}")
            ct += d
        t += sc.duration
    Path(out).write_text("\n".join(lines) + "\n", encoding="utf-8")
    return out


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
    tts.split_on_silences(full, [len(sc.text) + 8 for sc in proj.scenes], outs)
    for sc, o in zip(proj.scenes, outs):
        sc.audio = o


# ---------- Ana akış ----------

def make(script_path: str, output: str, *, dry_run: bool = False, keep_work: bool = False,
         cache_dir: str = ".cache/tts", log=print) -> str:
    proj = Project.load(script_path)
    proj.dry_run = dry_run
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
    for sc in proj.scenes:
        sc.duration = tts.wav_duration(sc.audio) + proj.pause

    # 1b) Çizgi film görselleri (önbellekli)
    img_cache = os.path.join(os.path.dirname(cache_dir) or ".", "images")
    os.makedirs(img_cache, exist_ok=True)
    gen = images.placeholder if dry_run else images.generate
    looks = "; ".join(f"{n}: {c['look']}" for n, c in proj.characters.items() if c.get("look")) or None
    refs = [proj.resolve(r) for r in proj.reference_images]
    for i, sc in enumerate(proj.scenes, 1):
        if not sc.image_prompt:
            continue
        key = hashlib.sha1(json.dumps([sc.image_prompt, proj.art_style, looks, refs,
                                       proj.image_model, dry_run]).encode()).hexdigest()[:16]
        path = os.path.join(img_cache, f"{key}.png")
        if not os.path.exists(path):
            log(f"[{i}/{len(proj.scenes)}] Görsel çiziliyor: {sc.image_prompt[:50]}…")
            gen(sc.image_prompt, path, art_style=proj.art_style, characters=looks,
                references=refs[:3], model=proj.image_model)
        else:
            log(f"[{i}/{len(proj.scenes)}] Görsel önbellekten")
        sc.background = os.path.abspath(path)
        if proj.consistent_characters and not refs and not dry_run:
            refs = [os.path.abspath(path)]  # ilk görsel sonrakiler için karakter referansı

    # 2) Sahne videoları
    clips = []
    for i, sc in enumerate(proj.scenes):
        log(f"Sahne {i + 1} işleniyor ({sc.duration:.1f}s)")
        clips.append(_scene_clip(proj, sc, i, work_dir))
    concat_list = work_dir / "clips.txt"
    concat_list.write_text("".join(f"file '{Path(c).resolve()}'\n" for c in clips))
    joined = str(work_dir / "joined.mp4")
    run(["ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", str(concat_list), "-c", "copy", joined])

    # 3) Ses + altyazı + müzik
    narration = _concat_audio(proj, str(work_dir / "narration.wav"))
    ass = build_ass(proj, str(work_dir / "captions.ass"))
    total = sum(s.duration for s in proj.scenes)
    sub_filter = f"subtitles=filename='{ass}':fontsdir='{proj.resolve(proj.fonts_dir)}'"

    cmd = ["ffmpeg", "-y", "-i", joined, "-i", narration]
    if proj.music:
        cmd += ["-stream_loop", "-1", "-i", proj.resolve(proj.music)]
        fade = max(0.0, total - 1.5)
        afilter = (f"[2:a]volume={proj.music_volume},afade=t=out:st={fade:.2f}:d=1.5[m];"
                   f"[1:a][m]amix=inputs=2:duration=first:normalize=0[a]")
    else:
        afilter = "[1:a]anull[a]"
    cmd += ["-filter_complex", f"[0:v]{sub_filter}[v];{afilter}",
            "-map", "[v]", "-map", "[a]", "-t", f"{total:.3f}",
            "-c:v", "libx264", "-preset", "medium", "-crf", "20", "-pix_fmt", "yuv420p",
            "-profile:v", "high", "-c:a", "aac", "-b:a", "192k", "-ar", "48000",
            "-movflags", "+faststart", output]
    log("Final video oluşturuluyor…")
    run(cmd)
    if not keep_work:
        shutil.rmtree(work_dir, ignore_errors=True)
    log(f"Hazır: {output} ({total:.1f}s)")
    return output
