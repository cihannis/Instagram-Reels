"""Gemini ile çizgi film tarzı sahne görselleri üretir."""
from __future__ import annotations

import base64
import json
import os
import time
import urllib.error
import urllib.request
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

API_URL = "https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
DEFAULT_MODEL = os.environ.get("GEMINI_IMAGE_MODEL", "gemini-2.5-flash-image")
DEFAULT_ART_STYLE = (
    "Colorful 2D cartoon illustration for kids, bold clean outlines, flat cel shading, "
    "soft pastel background, expressive big-eyed characters, vertical 9:16 composition, "
    "leave the lower-middle area visually simple for subtitles, no text, no letters, no watermark"
)


def _mime(path: str) -> str:
    ext = Path(path).suffix.lower()
    return {".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".webp": "image/webp"}.get(ext, "image/png")


def generate(prompt: str, out_path: str, *, art_style: str = DEFAULT_ART_STYLE,
             characters: str | None = None, references: list[str] | None = None,
             model: str = DEFAULT_MODEL, api_key: str | None = None, retries: int = 4) -> str:
    api_key = api_key or os.environ.get("GEMINI_API_KEY") or os.environ.get("GOOGLE_API_KEY")
    if not api_key:
        raise RuntimeError("GEMINI_API_KEY ortam değişkeni tanımlı değil.")

    text = f"{art_style}.\n"
    if characters:
        text += f"Characters (keep their look exactly consistent): {characters}\n"
    if references:
        text += "Use the attached reference image(s) for the characters' design and the art style.\n"
    text += f"Scene: {prompt}"

    parts: list[dict] = [{"text": text}]
    for ref in references or []:
        parts.append({"inlineData": {"mimeType": _mime(ref),
                                     "data": base64.b64encode(Path(ref).read_bytes()).decode()}})
    body = {
        "contents": [{"parts": parts}],
        "generationConfig": {"responseModalities": ["IMAGE"], "imageConfig": {"aspectRatio": "9:16"}},
    }
    req = urllib.request.Request(
        API_URL.format(model=model), data=json.dumps(body).encode(),
        headers={"Content-Type": "application/json", "x-goog-api-key": api_key}, method="POST")

    last_err: Exception | None = None
    for attempt in range(retries):
        try:
            with urllib.request.urlopen(req, timeout=300) as resp:
                data = json.load(resp)
            for part in data["candidates"][0]["content"]["parts"]:
                inline = part.get("inlineData")
                if inline and inline.get("mimeType", "").startswith("image/"):
                    Path(out_path).write_bytes(base64.b64decode(inline["data"]))
                    return out_path
            last_err = RuntimeError(f"Yanıtta görsel yok: {json.dumps(data)[:300]}")
        except urllib.error.HTTPError as e:
            last_err = RuntimeError(f"Gemini görsel HTTP {e.code}: {e.read().decode(errors='replace')[:500]}")
            if e.code not in (429, 500, 502, 503, 504):
                break
        except (urllib.error.URLError, KeyError, IndexError, TimeoutError) as e:
            last_err = e
        time.sleep(2 ** attempt * 2)
    raise RuntimeError(f"Görsel üretimi başarısız: {last_err}")


def placeholder(prompt: str, out_path: str, **_: object) -> str:
    """API'siz test için: prompt'u gösteren basit bir yer tutucu görsel."""
    w, h = 1080, 1920
    img = Image.new("RGB", (w, h), (186, 230, 253))
    d = ImageDraw.Draw(img)
    d.rectangle([0, int(h * 0.72), w, h], fill=(134, 239, 172))           # çimen
    d.ellipse([w - 330, 120, w - 110, 340], fill=(253, 224, 71))           # güneş
    cx, cy = w // 2, int(h * 0.52)                                          # basit karakter
    d.ellipse([cx - 170, cy - 170, cx + 170, cy + 170], fill=(251, 146, 60), outline="black", width=8)
    for ex in (-60, 60):
        d.ellipse([cx + ex - 30, cy - 70, cx + ex + 30, cy - 10], fill="white", outline="black", width=6)
        d.ellipse([cx + ex - 12, cy - 50, cx + ex + 12, cy - 26], fill="black")
    d.arc([cx - 80, cy - 20, cx + 80, cy + 90], 20, 160, fill="black", width=8)
    font = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", 34)
    words, line, y = prompt.split(), "", 420
    for wd in words:
        if d.textlength(line + " " + wd, font=font) > w - 160:
            d.text((80, y), line.strip(), fill=(30, 41, 59), font=font)
            line, y = "", y + 46
        line += " " + wd
    d.text((80, y), line.strip(), fill=(30, 41, 59), font=font)
    img.save(out_path)
    return out_path
