"""Gerçek video + kod tabanlı hareketli grafik sahnesi.

Arka plan: stok video (yoksa renkli hareketli degrade), dikey kırpılır, yavaş kayar.
Üst katman: reels/mograph/engine.js grafiklerini Chromium'da kare kare çizer (şeffaf PNG),
ffmpeg ikisini birleştirir.
"""
from __future__ import annotations

import json
import os
import subprocess
import tempfile
from pathlib import Path

from . import stock

W, H, FPS = 1080, 1920, 30
HERE = Path(__file__).parent / "mograph"


def _probe_duration(path: str) -> float:
    try:
        out = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", path],
                             capture_output=True, text=True, check=True).stdout
        return float(out.strip())
    except Exception:  # noqa: BLE001
        return 0.0


def _cropdetect(path: str, start: float) -> str:
    """Kaynaktaki siyah bantları bulur (letterbox); 'crop=w:h:x:y,' döner ya da boş."""
    try:
        err = subprocess.run(["ffmpeg", "-v", "info", "-ss", f"{start + 0.5:.2f}", "-i", path, "-t", "2",
                              "-vf", "cropdetect=limit=24:round=2", "-f", "null", "-"],
                             capture_output=True, text=True).stderr
        crops = [ln.split("crop=")[-1].strip() for ln in err.splitlines() if "crop=" in ln]
        if not crops:
            return ""
        w, h, x, y = map(int, crops[-1].split(":"))
        return f"crop={w}:{h}:{x}:{y}," if w > 100 and h > 100 else ""
    except Exception:  # noqa: BLE001
        return ""


SCALE = float(os.environ.get("MOGRAPH_SCALE", "2"))  # grafik süper örnekleme katsayısı (1 = kapalı)
WHIP = 0.26  # kamera savurması süresi (sn), kesmenin her iki yanında


BAR_X, BAR_Y, BAR_L = 70, 46, W - 140


def _bar_assets() -> tuple[str, str, str]:
    """Üstteki uçuş çizgisi için hazır görseller (bir kez üretilir): kesik çizgi, dolu şerit (2L), uçak."""
    from PIL import Image, ImageDraw, ImageFilter, ImageFont
    d = Path(tempfile.gettempdir()) / "reels_bar_v1"
    d.mkdir(exist_ok=True)
    dash, strip, plane = d / "dash.png", d / "strip.png", d / "plane.png"
    if not dash.exists():
        im = Image.new("RGBA", (BAR_L, 8), (0, 0, 0, 0))
        dr = ImageDraw.Draw(im)
        for x in range(0, BAR_L, 20):
            dr.rectangle([x, 2, x + 11, 5], fill=(255, 255, 255, 140))
        im.save(dash)
        im = Image.new("RGBA", (BAR_L * 2, 8), (0, 0, 0, 0))
        ImageDraw.Draw(im).rounded_rectangle([0, 2, BAR_L, 5], 2, fill=(255, 255, 255, 255))
        im.save(strip)
        k = 3
        im = Image.new("RGBA", (70 * k, 70 * k), (0, 0, 0, 0))
        f = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 46 * k)
        sh = Image.new("RGBA", im.size, (0, 0, 0, 0))
        ImageDraw.Draw(sh).text((35 * k, 38 * k), "✈", font=f, anchor="mm", fill=(0, 0, 0, 150))
        im = Image.alpha_composite(im, sh.filter(ImageFilter.GaussianBlur(3 * k)))
        ImageDraw.Draw(im).text((35 * k, 35 * k), "✈", font=f, anchor="mm", fill=(255, 255, 255, 255))
        im.resize((70, 70), Image.LANCZOS).save(plane)
    return str(dash), str(strip), str(plane)


def _ov_scale() -> str:
    if SCALE > 1:
        return f"[1:v]scale={W}:{H}:flags=lanczos,format=rgba[ov];"
    return "[1:v]format=rgba[ov];"


def _whip(dur: float, wipe_in: bool, wipe_out: bool) -> str:
    """Kesmeyi gizleyen yatay hareket bulanıklığı (whip pan). Kesme, bulanıklığın en yoğun anına denk gelir."""
    parts = []
    if wipe_out:
        parts.append(f"pow(clip((T-{dur - WHIP:.3f})/{WHIP},0,1),2)")
    if wipe_in:
        parts.append(f"pow(clip(1-T/{WHIP},0,1),2)")
    if not parts:
        return ""
    k = parts[0] if len(parts) == 1 else f"max({parts[0]},{parts[1]})"
    return (f",split[wa][wb];[wb]scale=40:{H}:flags=area,scale={W}:{H}:flags=bicubic[wbb];"
            f"[wa][wbb]blend=all_expr='A*(1-{k})+B*{k}'")


XF = 0.3  # sahne içi klip geçişi (çapraz geçiş, sn)


def _bg_filter(clip: str, dur: float, idx: int, darken: float, src_in: str = "[0:v]") -> tuple[list, str]:
    """Bir stok klibi dikey kaplayan, hafif kayan arka plan filtresi (girdi argümanları, filtre)."""
    src_d = _probe_duration(clip)
    start = max(0.0, min(src_d - dur, src_d * 0.15)) if src_d > dur else 0.0
    if "/.cache/wan/" in clip or clip.startswith(".cache/wan/"):
        start = 0.0  # yapay zekâ klipleri baştan oynar (dudak senkronu sesle hizalı kalsın)
    d = 1 if idx % 2 == 0 else -1
    crop0 = _cropdetect(clip, start)
    args = ["-ss", f"{start:.2f}", "-stream_loop", "-1", "-i", clip]
    flt = (f"{src_in}fps={FPS},{crop0}scale=w='if(gt(a,{W}/{H}),-2,{int(W * 1.12)})':h='if(gt(a,{W}/{H}),{int(H * 1.12)},-2)',"
           f"crop={W}:{H}:x='(iw-{W})/2+{d}*(iw-{W})/2*0.8*(t/{dur:.3f}-0.5)':y='(ih-{H})/2',"
           f"eq=brightness={-darken:.2f}:saturation=1.12,setsar=1")
    return args, flt


def _multi_bg(clips: list, dur: float, idx: int, darken: float) -> str | None:
    """Sahne içinde birden çok klip: her biri kendi payında, aralarında kısa çapraz geçiş. Tek mp4 döner."""
    items = []
    for c in clips:
        c = {"q": c} if isinstance(c, str) else dict(c)
        path = stock.fetch(c["q"], min_duration=dur / max(1, len(clips)), seed=idx + len(items))
        if path:
            items.append((path, c.get("at")))
    if not items:
        return None
    n = len(items)
    starts = [a if a is not None else dur * k / n for k, (_, a) in enumerate(items)]
    starts[0] = 0.0
    bounds = starts[1:] + [dur]
    cmd = ["ffmpeg", "-y", "-v", "error"]
    parts = []
    for k, (path, _) in enumerate(items):
        seg = bounds[k] - starts[k] + (XF if k < n - 1 else 0)
        args, flt = _bg_filter(path, seg, idx + k, darken, f"[{k}:v]")
        cmd += args
        parts.append(f"{flt},trim=duration={seg:.3f},setpts=PTS-STARTPTS[s{k}]")
    chain, last = "", "[s0]"
    for k in range(1, n):
        # önceki parça XF kadar uzun tutuldu: geçiş tam sınırda başlar
        chain += f";{last}[s{k}]xfade=transition=fade:duration={XF}:offset={starts[k]:.3f}[x{k}]"
        last = f"[x{k}]"
    out = tempfile.NamedTemporaryFile(suffix=".mp4", delete=False).name
    cmd += ["-filter_complex", ";".join(parts) + chain, "-map", last, "-t", f"{dur:.3f}", "-r", str(FPS),
            "-c:v", "libx264", "-preset", "veryfast", "-crf", "14", "-pix_fmt", "yuv420p", "-an", out]
    subprocess.run(cmd, check=True)
    return out


def render_scene(out: str, *, duration: float, stock_query: str | list | None, graphics: list, idx: int,
                 accent: str = "#FACC15", fallback: tuple[str, str] = ("#0F172A", "#1D4ED8"),
                 shade: bool = True, darken: float = 0.12, wipe_in: bool = False, wipe_out: bool = False,
                 progress: tuple[float, float] | None = None) -> str:
    dur = max(0.5, duration)
    clip, multi = None, None
    if isinstance(stock_query, dict) and stock_query.get("clips"):  # {"clips": [...]} = sahne içi kesmeler
        multi = _multi_bg(stock_query["clips"], dur, idx, darken)
    else:
        queries = stock_query if isinstance(stock_query, list) else ([stock_query] if stock_query else [])
        for q in queries:
            clip = stock.fetch(q, min_duration=dur, seed=idx)
            if clip:
                break

    spec = {"duration": dur, "fps": FPS, "elements": graphics or [], "accent": accent, "shade": shade,
            "wipe": wipe_out, "wipe_in": wipe_in, "wipe_dir": 1, "scale": SCALE}
    if progress:  # (sahnenin videodaki başlangıcı, video toplam süresi) — üstteki uçuş çizgisi için
        spec["progress"] = {"start": progress[0], "total": progress[1]}
    with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False, encoding="utf-8") as f:
        json.dump(spec, f, ensure_ascii=False)
        spec_path = f.name

    cmd = ["ffmpeg", "-y", "-v", "error"]
    if multi:
        cmd += ["-i", multi]
        bg = f"[0:v]fps={FPS},tpad=stop_mode=clone:stop_duration=1,setsar=1[bg]"
    elif clip:
        # dikey kapla, hafif yakınlaş ve yatay kay (her sahnede farklı yön)
        args, flt = _bg_filter(clip, dur, idx, darken)
        cmd += args
        bg = flt + "[bg]"
    else:
        c0, c1 = fallback
        cmd += ["-f", "lavfi", "-i", f"gradients=s={W}x{H}:c0={c0}:c1={c1}:x0=0:y0=0:x1={W}:y1={H}:speed=0.02:r={FPS}"]
        bg = f"[0:v]setsar=1[bg]"
    cmd += ["-f", "image2pipe", "-framerate", str(FPS), "-c:v", "png", "-i", "-"]
    bar = ""
    if progress and progress[1] > 0:
        dash, strip, plane = _bar_assets()
        for f in (dash, strip, plane):
            cmd += ["-loop", "1", "-framerate", str(FPS), "-i", f]
        st, tot = progress
        pexp = f"min(1,({st:.3f}+t)/{tot:.3f})"
        bar = (f";[2:v]format=rgba[bd];[3:v]format=rgba,crop=w={BAR_L}:h=8:x='{BAR_L}*(1-{pexp})':y=0[bs];[4:v]format=rgba[bp];"
               f"[vw][bd]overlay={BAR_X}:{BAR_Y - 4}:shortest=1[v1];[v1][bs]overlay={BAR_X}:{BAR_Y - 4}:shortest=1[v2];"
               f"[v2][bp]overlay=x='{BAR_X}+{BAR_L}*{pexp}-35':y={BAR_Y - 35}:shortest=1")
    tail = ("[vw]" + bar) if bar else ""
    cmd += [
            "-filter_complex", f"{bg};{_ov_scale()}[bg][ov]overlay=0:0:format=auto:shortest=1,format=yuv420p{_whip(dur, wipe_in, wipe_out)}{tail}[v]",
            "-map", "[v]", "-t", f"{dur:.3f}", "-r", str(FPS), "-c:v", "libx264", "-preset", "veryfast", "-crf", "15",
            "-pix_fmt", "yuv420p", "-an", out]
    env = dict(os.environ)
    node = subprocess.Popen(["node", str(HERE / "render.js"), spec_path], stdout=subprocess.PIPE, env=env)
    try:
        subprocess.run(cmd, stdin=node.stdout, check=True)
    finally:
        node.stdout.close()
        rc = node.wait()
        os.unlink(spec_path)
        if multi:
            os.unlink(multi)
    if rc != 0:
        raise RuntimeError(f"Grafik çizimi başarısız (sahne {idx}).")
    return out
