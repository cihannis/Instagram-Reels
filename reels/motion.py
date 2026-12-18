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


WHIP = 0.26  # kamera savurması süresi (sn), kesmenin her iki yanında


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


def render_scene(out: str, *, duration: float, stock_query: str | list | None, graphics: list, idx: int,
                 accent: str = "#FACC15", fallback: tuple[str, str] = ("#0F172A", "#1D4ED8"),
                 shade: bool = True, darken: float = 0.12, wipe_in: bool = False, wipe_out: bool = False,
                 progress: tuple[float, float] | None = None) -> str:
    dur = max(0.5, duration)
    queries = stock_query if isinstance(stock_query, list) else ([stock_query] if stock_query else [])
    clip = None
    for q in queries:
        clip = stock.fetch(q, min_duration=dur, seed=idx)
        if clip:
            break

    spec = {"duration": dur, "fps": FPS, "elements": graphics or [], "accent": accent, "shade": shade,
            "wipe": wipe_out, "wipe_in": wipe_in, "wipe_dir": 1}
    if progress:  # (sahnenin videodaki başlangıcı, video toplam süresi) — üstteki uçuş çizgisi için
        spec["progress"] = {"start": progress[0], "total": progress[1]}
    with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False, encoding="utf-8") as f:
        json.dump(spec, f, ensure_ascii=False)
        spec_path = f.name

    cmd = ["ffmpeg", "-y", "-v", "error"]
    if clip:
        src_d = _probe_duration(clip)
        start = max(0.0, min(src_d - dur, src_d * 0.15)) if src_d > dur else 0.0
        cmd += ["-ss", f"{start:.2f}", "-stream_loop", "-1", "-i", clip]
        # dikey kapla, hafif yakınlaş ve yatay kay (her sahnede farklı yön)
        d = 1 if idx % 2 == 0 else -1
        crop0 = _cropdetect(clip, start)
        bg = (f"[0:v]fps={FPS},{crop0}scale=w='if(gt(a,{W}/{H}),-2,{int(W * 1.12)})':h='if(gt(a,{W}/{H}),{int(H * 1.12)},-2)',"
              f"crop={W}:{H}:x='(iw-{W})/2+{d}*(iw-{W})/2*0.8*(t/{dur:.3f}-0.5)':y='(ih-{H})/2',"
              f"eq=brightness={-darken:.2f}:saturation=1.12,setsar=1[bg]")
    else:
        c0, c1 = fallback
        cmd += ["-f", "lavfi", "-i", f"gradients=s={W}x{H}:c0={c0}:c1={c1}:x0=0:y0=0:x1={W}:y1={H}:speed=0.02:r={FPS}"]
        bg = f"[0:v]setsar=1[bg]"
    cmd += ["-f", "image2pipe", "-framerate", str(FPS), "-c:v", "png", "-i", "-",
            "-filter_complex", f"{bg};[bg][1:v]overlay=0:0:format=auto:shortest=1,format=yuv420p{_whip(dur, wipe_in, wipe_out)}[v]",
            "-map", "[v]", "-t", f"{dur:.3f}", "-r", str(FPS), "-c:v", "libx264", "-preset", "medium", "-crf", "19",
            "-pix_fmt", "yuv420p", "-an", out]
    env = dict(os.environ)
    node = subprocess.Popen(["node", str(HERE / "render.js"), spec_path], stdout=subprocess.PIPE, env=env)
    try:
        subprocess.run(cmd, stdin=node.stdout, check=True)
    finally:
        node.stdout.close()
        rc = node.wait()
        os.unlink(spec_path)
    if rc != 0:
        raise RuntimeError(f"Grafik çizimi başarısız (sahne {idx}).")
    return out
