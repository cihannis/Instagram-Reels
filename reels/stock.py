"""Ücretsiz stok video: Pixabay (ticari kullanım serbest, kaynak gösterme zorunlu değil).

PIXABAY_API_KEY ortam değişkeni yoksa veya indirme başarısızsa None döner; çağıran taraf
renkli hareketli bir arka plana geçer. İndirilen videolar .cache/stock altında saklanır
(Pixabay kuralı: aramaları önbelleğe al, doğrudan bağlantı verme).
"""
from __future__ import annotations

import hashlib
import json
import os
import urllib.parse
import urllib.request
from pathlib import Path

CACHE = Path(os.environ.get("STOCK_CACHE", ".cache/stock"))
_used: set[str] = set()


def _get(url: str, timeout: int = 60) -> bytes:
    req = urllib.request.Request(url, headers={"User-Agent": "reels-maker/1.0"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read()


def search(query: str) -> list[dict]:
    key = os.environ.get("PIXABAY_API_KEY")
    if not key:
        return []
    CACHE.mkdir(parents=True, exist_ok=True)
    qf = CACHE / f"q_{hashlib.sha1(query.encode()).hexdigest()[:12]}.json"
    if qf.exists():
        return json.loads(qf.read_text())
    url = "https://pixabay.com/api/videos/?" + urllib.parse.urlencode(
        {"key": key, "q": query, "per_page": 20, "safesearch": "true", "order": "popular"})
    try:
        hits = json.loads(_get(url)).get("hits", [])
    except Exception as e:  # noqa: BLE001
        print(f"  Pixabay araması başarısız ({query}): {e}")
        return []
    qf.write_text(json.dumps(hits))
    return hits


def by_id(vid: int, hint: str = "") -> dict | None:
    """Önce önbellekteki arama sonuçlarında (aday sayfası aramaları) arar; yoksa API'ye sorar.
    Dönen videonun numarası istenenle aynı değilse kullanılmaz."""
    CACHE.mkdir(parents=True, exist_ok=True)
    for qf in CACHE.glob("q_*.json"):
        try:
            for h in json.loads(qf.read_text()):
                if int(h.get("id", -1)) == vid:
                    return h
        except Exception:  # noqa: BLE001
            continue
    if hint:
        for h in search(hint):
            if int(h.get("id", -1)) == vid:
                return h
    key = os.environ.get("PIXABAY_API_KEY")
    if not key:
        return None
    try:
        hits = json.loads(_get(f"https://pixabay.com/api/videos/?key={key}&id={vid}")).get("hits", [])
    except Exception as e:  # noqa: BLE001
        print(f"  Pixabay id {vid} alınamadı: {e}")
        return None
    hit = next((h for h in hits if int(h.get("id", -1)) == vid), None)
    if not hit:
        print(f"  Pixabay id {vid} bulunamadı (aday aramasında görünen bir video seçin).")
    return hit


def _download(h: dict) -> str | None:
    vids = h.get("videos", {})
    v = next((vids[k] for k in ("large", "medium", "small") if vids.get(k, {}).get("url")), None)
    if not v:
        return None
    out = CACHE / f"v_{h['id']}.mp4"
    if not out.exists():
        try:
            out.write_bytes(_get(v["url"], timeout=180))
        except Exception as e:  # noqa: BLE001
            print(f"  Video indirilemedi ({h['id']}): {e}")
            return None
    return str(out)


def fetch(query: str, min_duration: float = 3.0, seed: int = 0) -> str | None:
    """"pixabay:123" belirli videoyu; düz metin ise aramada kullanılmamış ilk uygun videoyu indirir."""
    if query.startswith("file:"):  # yerel klip (örn. yapay zekâ ile üretilmiş)
        return query[5:] if os.path.exists(query[5:]) else None
    if query.startswith("pixabay:"):
        ref, _, hint = query.split(":", 1)[1].partition("|")  # "pixabay:123|arama" -> 123, "arama"
        h = by_id(int(ref), hint)
        if h:
            _used.add(str(h["id"]))
            return _download(h)
        return None
    hits = [h for h in search(query) if h.get("duration", 0) >= min_duration * 0.6]
    if not hits:
        hits = search(query)
    if not hits:
        return None
    hits = sorted(hits, key=lambda h: (str(h["id"]) in _used, (h["id"] * 7 + seed) % 13))
    for h in hits:
        path = _download(h)
        if path:
            _used.add(str(h["id"]))
            return path
    return None


def contact_sheet(queries: list[str], out_png: str, per_query: int = 12) -> str:
    """Aday videoların küçük resimlerini numaralarıyla tek görselde toplar (seçim yapmak için)."""
    from PIL import Image, ImageDraw, ImageFont
    font = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 22)
    rows = []
    for q in queries:
        hits = search(q)[:per_query]
        row = Image.new("RGB", (per_query * 240, 190), (20, 20, 30))
        d = ImageDraw.Draw(row)
        for k, h in enumerate(hits):
            vids = h.get("videos", {})
            thumb = next((vids[k].get("thumbnail") for k in ("tiny", "small", "medium") if vids.get(k, {}).get("thumbnail")), "")
            try:
                import io
                im = Image.open(io.BytesIO(_get(thumb, 30))).convert("RGB")
                im.thumbnail((236, 140))
                row.paste(im, (k * 240 + 2, 2))
            except Exception:  # noqa: BLE001
                pass
            d.text((k * 240 + 4, 146), f"{h['id']} {h.get('duration', 0)}s", font=font, fill=(250, 204, 21))
            d.text((k * 240 + 4, 168), (h.get("tags", "")[:26]), font=ImageFont.truetype(
                "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", 14), fill=(200, 200, 210))
        label = Image.new("RGB", (per_query * 240, 34), (60, 60, 80))
        ImageDraw.Draw(label).text((8, 4), q, font=font, fill="white")
        rows += [label, row]
    sheet = Image.new("RGB", (per_query * 240, sum(r.height for r in rows) or 10), (0, 0, 0))
    y = 0
    for r in rows:
        sheet.paste(r, (0, y))
        y += r.height
    sheet.save(out_png)
    return out_png
