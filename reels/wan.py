"""Wan 2.2 (açık kaynak, Apache 2.0) ile yapay zekâ video klibi üretimi — Hugging Face ZeroGPU Space'leri üzerinden, ücretsiz.

Space'lerin arayüzü farklı olabildiği için uç nokta ve parametreler view_api() ile otomatik bulunur.
Bir Space çalışmazsa (kota, kapalı, hata) sıradakine geçilir. HF_TOKEN ortam değişkeni varsa
kullanılır (ücretsiz hesap kotası, anonim kotadan yüksektir).
"""
from __future__ import annotations

import os
import shutil
import time
from pathlib import Path

SPACES = [  # metinden videoya (T2V) çalışan, ZeroGPU'lu Space'ler
    "KingNish/wan2-2-fast",  # FastWan2.2-TI2V-5B, 4 adım
    "Wan-AI/Wan-2.2-5B",
]
I2V_SPACES = [  # fotoğraftan videoya (I2V): gerçek bir yer fotoğrafını canlandırır, yer uydurmaz
    "zerogpu-aoti/wan2-2-fp8da-aoti-faster",  # Wan2.2-I2V-A14B, en popüler
    "r3gm/wan2-2-fp8da-aoti-preview",
    "KingNish/wan2-2-fast",
]

NEGATIVE = ("blurry, low quality, distorted, deformed hands, extra fingers, text, watermark, logo, subtitles, "
            "jpeg artifacts, static, overexposed")


def _log(msg: str) -> None:
    print(f"[wan] {msg}", flush=True)


def commons_photo(query: str) -> dict | None:
    """Wikimedia Commons'ta serbest lisanslı gerçek bir fotoğraf bulur (yer uydurmamak için I2V girdisi).
    Döner: {"url", "title", "license", "artist", "page"} — lisans/atıf bilgisi açıklamaya yazılmalı."""
    import json
    import re
    import urllib.parse
    import urllib.request
    q = urllib.parse.urlencode({"action": "query", "generator": "search", "gsrnamespace": 6, "gsrsearch": query + " filetype:bitmap",
                                "gsrlimit": 15, "prop": "imageinfo", "iiprop": "url|size|extmetadata|mime",
                                "iiurlwidth": 1280, "format": "json"})
    req = urllib.request.Request("https://commons.wikimedia.org/w/api.php?" + q, headers={"User-Agent": "reels-render/1.0"})
    for k in range(4):
        try:
            data = json.load(urllib.request.urlopen(req, timeout=30))
            break
        except Exception as e:  # noqa: BLE001
            _log(f"commons arama hatası ({e}), tekrar"); time.sleep(5 * (k + 1))
    else:
        return None
    pages = sorted((data.get("query") or {}).get("pages", {}).values(), key=lambda p: p.get("index", 99))
    for p in pages:
        ii = (p.get("imageinfo") or [{}])[0]
        m = ii.get("extmetadata", {})
        lic = (m.get("LicenseShortName") or {}).get("value", "")
        if ii.get("mime") not in ("image/jpeg", "image/png") or ii.get("width", 0) < 1000:
            continue
        if not any(x in lic.lower() for x in ("cc by", "cc0", "public domain", "cc-by")):
            continue
        artist = re.sub("<[^>]+>", "", (m.get("Artist") or {}).get("value", "")).strip()
        return {"url": ii.get("thumburl") or ii["url"], "title": p["title"], "license": lic, "artist": artist,
                "page": ii.get("descriptionurl", "")}
    return None


def prepare_image(src: str, portrait: bool = True) -> str:
    """URL'yi kendi User-Agent'ımızla indirir (Wikimedia, Space sunucularına 403 veriyor) ve 9:16 kırpar."""
    import tempfile
    import urllib.request
    from PIL import Image
    path = src
    if src.startswith("http"):
        req = urllib.request.Request(src, headers={"User-Agent": "reels-render/1.0 (stock image fetch)"})
        data = urllib.request.urlopen(req, timeout=60).read()
        path = tempfile.NamedTemporaryFile(suffix=".jpg", delete=False).name
        open(path, "wb").write(data)
    im = Image.open(path).convert("RGB")
    if portrait:
        w, h = im.size
        tw = min(w, int(h * 9 / 16))
        th = min(h, int(tw * 16 / 9))
        im = im.crop(((w - tw) // 2, (h - th) // 2, (w - tw) // 2 + tw, (h - th) // 2 + th)).resize((720, 1280), Image.LANCZOS)
    out = tempfile.NamedTemporaryFile(suffix=".jpg", delete=False).name
    im.save(out, quality=94)
    return out


def _pick_endpoint(api: dict):
    """Metin istemi alan video uç noktasını seçer: (ad, parametre listesi)."""
    best = None
    for name, info in (api.get("named_endpoints") or {}).items():
        params = info.get("parameters", [])
        names = [(p.get("parameter_name") or p.get("label") or "").lower() for p in params]
        if not any("prompt" in n and "neg" not in n for n in names):
            continue
        score = 0
        score += 3 if any(k in name.lower() for k in ("video", "generate", "t2v", "infer")) else 0
        score += 2 if any("duration" in n or "second" in n or "frame" in n for n in names) else 0
        score -= 5 if any(k in name.lower() for k in ("image", "t2i", "enhance", "example", "lambda")) and "video" not in name.lower() else 0
        if best is None or score > best[0]:
            best = (score, name, params)
    return (best[1], best[2]) if best else (None, None)


def _kwargs(params: list, prompt: str, seconds: float, portrait: bool, image=None) -> dict:
    kw = {}
    for p in params:
        n = (p.get("parameter_name") or "")
        ln = n.lower()
        if not n:
            continue
        if "prompt" in ln and "neg" in ln:
            kw[n] = (CARTOON_NEG if prompt.startswith(CARTOON_MOTION) else "") + NEGATIVE
        elif "prompt" in ln:
            kw[n] = prompt
        elif "image" in ln:
            kw[n] = image
        elif "video" in ln and "len" not in ln:
            kw[n] = None
        elif "duration" in ln or "second" in ln:
            kw[n] = seconds
        elif ln in ("height", "h") and portrait:
            kw[n] = 1024  # dikey 9:16'ya yakın, 32'nin katı (çoğu Space'in üst sınırı 1024)
        elif ln in ("width", "w") and portrait:
            kw[n] = 576
        elif ln == "steps" or "inference_steps" in ln:
            kw[n] = p.get("parameter_default") if p.get("parameter_has_default") else 4
        elif "seed" in ln and "random" not in ln:
            kw[n] = 42
        elif "random" in ln and "seed" in ln:
            kw[n] = False
        elif p.get("parameter_has_default"):
            kw[n] = p.get("parameter_default")
    return kw


def _find_mp4(res):
    if isinstance(res, str) and res.lower().endswith((".mp4", ".webm", ".mov")) and os.path.exists(res):
        return res
    if isinstance(res, dict):
        for k in ("video", "path", "value", "name"):
            if k in res:
                r = _find_mp4(res[k])
                if r:
                    return r
    if isinstance(res, (list, tuple)):
        for r in res:
            f = _find_mp4(r)
            if f:
                return f
    return None


EDIT_SPACES = [  # görsel düzenleme: fotoğrafı 2D çizgi film çizimine çevirir (yer gerçeğe sadık kalır)
    "multimodalart/Qwen-Image-Edit-Fast",  # Qwen-Image-Edit, Apache 2.0
    "Qwen/Qwen-Image-Edit",
]

CARTOON_EDIT = ("Redraw this photo as a flat 2D cartoon illustration: clean bold dark outlines, bright cheerful saturated colors, "
                "simple cel shading, soft gradient sky, children's animated travel show style. Keep exactly the same buildings, "
                "landmarks, composition and layout. No text, no people added.")
CARTOON_MOTION = "2D cartoon animation, flat cel-shaded style, bold outlines, smooth hand-drawn animation, "
CARTOON_NEG = "photorealistic, realistic photo, 3d render, live action, "


def _find_file(res, exts):
    if isinstance(res, str) and res.lower().endswith(exts) and os.path.exists(res):
        return res
    if isinstance(res, dict):
        for k in ("path", "value", "name", "image", "video"):
            if k in res:
                r = _find_file(res[k], exts)
                if r:
                    return r
    if isinstance(res, (list, tuple)):
        for r in res:
            f = _find_file(r, exts)
            if f:
                return f
    return None


def edit_image(image: str, instruction: str, out: str, spaces: list | None = None) -> str | None:
    """Fotoğrafı talimata göre düzenler (örn. 2D çizgi filme çevirir). Sonucu out'a PNG olarak yazar."""
    from gradio_client import Client, handle_file
    from PIL import Image

    token = os.environ.get("HF_TOKEN") or None
    src = prepare_image(image, True)
    for sp in spaces or EDIT_SPACES:
        try:
            t0 = time.time()
            client = Client(sp, token=token, verbose=False) if token else Client(sp, verbose=False)
            api = client.view_api(return_format="dict", print_info=False)
            ep, params = None, None
            for name, info in (api.get("named_endpoints") or {}).items():
                ns = [(q.get("parameter_name") or "").lower() for q in info.get("parameters", [])]
                if any("image" in n for n in ns) and any("prompt" in n for n in ns):
                    ep, params = name, info["parameters"]
                    if "infer" in name:
                        break
            if not ep:
                _log(f"{sp}: uygun uç nokta yok"); continue
            kw = {}
            for q in params:
                n = q.get("parameter_name") or ""
                ln = n.lower()
                if "image" in ln:
                    kw[n] = handle_file(src)
                elif "prompt" in ln and "rewrite" not in ln and "neg" not in ln:
                    kw[n] = instruction
                elif "rewrite" in ln or ("random" in ln and "seed" in ln):
                    kw[n] = False
                elif ln == "seed":
                    kw[n] = 7
                elif q.get("parameter_has_default"):
                    kw[n] = q.get("parameter_default")
            _log(f"{sp}{ep} düzenleme çağrılıyor ({list(kw)})")
            res = client.predict(api_name=ep, **kw)
            f = _find_file(res, (".png", ".jpg", ".jpeg", ".webp"))
            if not f:
                _log(f"{sp}: sonuçta görsel yok: {str(res)[:300]}"); continue
            Path(out).parent.mkdir(parents=True, exist_ok=True)
            Image.open(f).convert("RGB").save(out)
            _log(f"{sp}: çizim tamam ({time.time() - t0:.0f} sn) -> {out}")
            return out
        except Exception as e:  # noqa: BLE001
            _log(f"{sp}: hata: {type(e).__name__}: {str(e)[:400]}")
    return None


T2I_SPACES = ["black-forest-labs/FLUX.1-schnell"]  # FLUX.1-schnell, Apache 2.0 (ticari kullanım serbest)
STYLE_3D = ("3D animated cartoon movie still, stylized characters with big expressive eyes, soft global illumination, "
            "subsurface scattering, vibrant colors, shallow depth of field, high detail, cinematic composition, ")


STYLES = {  # yapay zekâ klip tarzları: (görsel tarifi öneki, hareket tarifi öneki, stop-motion fps ya da None)
    "3d": (STYLE_3D, "3D animated cartoon, smooth expressive character animation, ", None),
    "clay": ("claymation stop-motion film still, handmade plasticine clay figures with visible fingerprints and tool marks, "
             "matte clay texture, miniature handcrafted set with felt and cardboard props, soft studio lighting, "
             "shallow depth of field, warm colors, charming exaggerated character design, ",
             "claymation stop-motion animation, handmade plasticine figures, subtle clay texture shimmer, ", 12),
}


def make_image(prompt: str, out: str, width: int = 768, height: int = 1344, seed: int = 7) -> str | None:
    """Metinden görsel (FLUX.1-schnell). Dikey 9:16'ya yakın, 32'nin katı."""
    from gradio_client import Client
    from PIL import Image

    token = os.environ.get("HF_TOKEN") or None
    for sp in T2I_SPACES:
        try:
            t0 = time.time()
            client = Client(sp, token=token, verbose=False) if token else Client(sp, verbose=False)
            res = client.predict(prompt=prompt, seed=seed, randomize_seed=False, width=width, height=height,
                                 num_inference_steps=4, api_name="/infer")
            f = _find_file(res, (".png", ".jpg", ".jpeg", ".webp"))
            if not f:
                _log(f"{sp}: sonuçta görsel yok: {str(res)[:300]}"); continue
            Path(out).parent.mkdir(parents=True, exist_ok=True)
            Image.open(f).convert("RGB").save(out)
            _log(f"{sp}: görsel tamam ({time.time() - t0:.0f} sn) -> {out}")
            return out
        except Exception as e:  # noqa: BLE001
            _log(f"{sp}: hata: {type(e).__name__}: {str(e)[:400]}")
    return None


def generate(prompt: str, out: str, seconds: float = 3.0, portrait: bool = True, spaces: list | None = None,
             image: str | None = None) -> str | None:
    """Bir klip üretir, out yoluna yazar. Başarısızsa None. Hangi Space'in kullanıldığı loglanır.
    image (yol ya da URL) verilirse fotoğraf canlandırılır (I2V)."""
    from gradio_client import Client, handle_file

    try:
        img = handle_file(prepare_image(image, portrait)) if image else None
    except Exception as e:  # noqa: BLE001
        _log(f"görsel hazırlanamadı: {e}"); return None
    if image and not spaces:
        spaces = I2V_SPACES

    token = os.environ.get("HF_TOKEN") or None
    _log("HF_TOKEN " + ("var (hesap kotası)" if token else "yok (anonim kota, düşük)"))
    for sp in spaces or SPACES:
        try:
            t0 = time.time()
            client = Client(sp, token=token, verbose=False) if token else Client(sp, verbose=False)
            api = client.view_api(return_format="dict", print_info=False)
            ep, params = _pick_endpoint(api)
            if not ep:
                _log(f"{sp}: uygun uç nokta yok"); continue
            kw = _kwargs(params, prompt, seconds, portrait, img)
            _log(f"{sp}{ep} çağrılıyor: { {k: (v if not isinstance(v, str) or len(v) < 60 else v[:57] + '…') for k, v in kw.items()} }")
            res = client.predict(api_name=ep, **kw)
            mp4 = _find_mp4(res)
            if not mp4:
                _log(f"{sp}: sonuçta video yok: {str(res)[:300]}"); continue
            Path(out).parent.mkdir(parents=True, exist_ok=True)
            shutil.copy(mp4, out)
            _log(f"{sp}: tamam ({time.time() - t0:.0f} sn) -> {out}")
            return out
        except Exception as e:  # noqa: BLE001
            _log(f"{sp}: hata: {type(e).__name__}: {str(e)[:400]}")
    return None


LIPSYNC_SPACES = ["fffiloni/LatentSync"]  # LatentSync (ByteDance, Apache 2.0); çağrı başına 180 sn ZeroGPU


def lipsync(video: str, audio: str, out: str) -> str | None:
    """Videodaki ağzı sese göre yeniden çizer (LatentSync). Girdi: en fazla ~8 sn ses."""
    from gradio_client import Client, handle_file

    token = os.environ.get("HF_TOKEN") or None
    for sp in LIPSYNC_SPACES:
        try:
            t0 = time.time()
            client = Client(sp, token=token, verbose=False) if token else Client(sp, verbose=False)
            res = client.predict({"video": handle_file(video)}, handle_file(audio), api_name="/generate_lip_sync_video")
            f = _find_file(res, (".mp4", ".webm", ".mov"))
            if not f:
                _log(f"{sp}: sonuçta video yok: {str(res)[:300]}"); continue
            shutil.copy(f, out)
            _log(f"{sp}: dudak senkronu tamam ({time.time() - t0:.0f} sn) -> {out}")
            return out
        except Exception as e:  # noqa: BLE001
            _log(f"{sp}: dudak senkronu hatası: {type(e).__name__}: {str(e)[:400]}")
    return None
