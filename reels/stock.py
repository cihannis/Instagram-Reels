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


def fetch(query: str, min_duration: float = 3.0, seed: int = 0) -> str | None:
    """Sorguya uyan, daha önce kullanılmamış bir videoyu indirip yolunu verir."""
    hits = [h for h in search(query) if h.get("duration", 0) >= min_duration * 0.6]
    if not hits:
        hits = search(query)
    if not hits:
        return None
    hits = sorted(hits, key=lambda h: (str(h["id"]) in _used, (h["id"] * 7 + seed) % 13))
    for h in hits:
        vids = h.get("videos", {})
        v = next((vids[k] for k in ("large", "medium", "small") if vids.get(k, {}).get("url")), None)
        if not v:
            continue
        out = CACHE / f"v_{h['id']}.mp4"
        if not out.exists():
            try:
                out.write_bytes(_get(v["url"], timeout=180))
            except Exception as e:  # noqa: BLE001
                print(f"  Video indirilemedi ({h['id']}): {e}")
                continue
        _used.add(str(h["id"]))
        return str(out)
    return None
