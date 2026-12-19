"""Ücretsiz, lisansı açık müzik: Wikimedia Commons (kamu malı, CC0, CC BY, CC BY-SA).

"commons:File:Adı.ogg" biçimindeki müzik bu modülle indirilir (mp3 dönüşümü tercih edilir).
Lisans CC BY / CC BY-SA ise atıf metni döner; Instagram açıklamasına eklenir.
Aday listesi (search_candidates) seçim yapmak için başlık, süre, lisans ve kayıt kalitesi tahmini verir.
"""
from __future__ import annotations

import json
import time
import os
import re
import subprocess
import urllib.parse
import urllib.request
from pathlib import Path

import numpy as np

API = "https://commons.wikimedia.org/w/api.php"
UA = "reels-maker/1.0 (open-source video tool)"
CACHE = Path(os.environ.get("MUSIC_CACHE", ".cache/music"))
OK_LICENSES = re.compile(r"^(public domain|pd|cc0|cc[- ]by(-sa)?[- ]?[0-9.]*)", re.I)


def _get(url: str, timeout: int = 60, tries: int = 5) -> bytes:
    """Commons yoğunken 429 döner: artan beklemeyle tekrar dener, HTML hata sayfasını kabul etmez."""
    for k in range(tries):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": UA})
            with urllib.request.urlopen(req, timeout=timeout) as r:
                data = r.read()
                ctype = r.headers.get("Content-Type", "")
            if "api.php" not in url and ("text/html" in ctype or data[:15].lstrip().lower().startswith(b"<!doctype")):
                raise OSError("HTML hata sayfası döndü")
            time.sleep(1.0)
            return data
        except Exception as e:  # noqa: BLE001
            if k == tries - 1:
                raise
            print(f"  Commons meşgul ({e}); {10 * (k + 1)} sn bekleniyor…")
            time.sleep(10 * (k + 1))
    raise OSError("ulaşılamadı")


def _api(**params) -> dict:
    params.update(format="json", formatversion=2)
    return json.loads(_get(API + "?" + urllib.parse.urlencode(params)))


def _strip(html: str) -> str:
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", "", html or "")).strip()


def _info(pages: list[dict]) -> list[dict]:
    out = []
    for p in pages:
        vi = (p.get("videoinfo") or [{}])[0]
        meta = vi.get("extmetadata", {})
        lic = _strip(meta.get("LicenseShortName", {}).get("value", ""))
        mp3 = next((d["src"] for d in vi.get("derivatives", []) if d.get("type", "").startswith("audio/mpeg")), None)
        out.append({
            "title": p.get("title"), "duration": float(vi.get("duration") or 0), "license": lic,
            "artist": _strip(meta.get("Artist", {}).get("value", ""))[:80],
            "desc": _strip(meta.get("ImageDescription", {}).get("value", ""))[:160],
            "url": mp3 or vi.get("url"), "page": vi.get("descriptionurl"),
            "ok": bool(OK_LICENSES.match(lic)) and "nc" not in lic.lower() and "nd" not in lic.lower(),
        })
    return out


def search_candidates(query: str, limit: int = 25) -> list[dict]:
    data = _api(action="query", generator="search", gsrsearch=f"{query} filetype:audio", gsrnamespace=6,
                gsrlimit=limit, prop="videoinfo", viprop="url|size|mediatype|extmetadata|derivatives")
    pages = data.get("query", {}).get("pages", [])
    return [c for c in _info(pages) if c["ok"] and 35 <= c["duration"] <= 900]


def info(title: str) -> dict | None:
    data = _api(action="query", titles=title, prop="videoinfo", viprop="url|size|mediatype|extmetadata|derivatives")
    pages = data.get("query", {}).get("pages", [])
    got = _info(pages)
    return got[0] if got and got[0]["url"] else None


def quality(path: str, start: float = 5.0) -> dict:
    """Kaba kayıt kalitesi: yüksek frekans payı (eski/boğuk kayıtlarda düşük) ve sessizlik oranı."""
    raw = subprocess.run(["ffmpeg", "-v", "error", "-ss", str(start), "-t", "30", "-i", path, "-ac", "1", "-ar", "22050",
                          "-f", "f32le", "-"], capture_output=True).stdout
    a = np.frombuffer(raw, dtype=np.float32)
    if len(a) < 22050:
        return {"rolloff_hz": 0, "silence": 1.0}
    spec = np.abs(np.fft.rfft(a[: 22050 * 20] * np.hanning(min(len(a), 22050 * 20))))
    freqs = np.fft.rfftfreq(min(len(a), 22050 * 20), 1 / 22050)
    cum = np.cumsum(spec ** 2)
    roll = float(freqs[np.searchsorted(cum, 0.95 * cum[-1])])
    frames = a[: len(a) // 2205 * 2205].reshape(-1, 2205)
    rms = np.sqrt((frames ** 2).mean(axis=1))
    silence = float((rms < 0.01).mean())
    return {"rolloff_hz": round(roll), "silence": round(silence, 2)}


def fetch(ref: str) -> tuple[str | None, str]:
    """ref: 'commons:File:...'. (dosya yolu, atıf metni) döner."""
    title = ref.split(":", 1)[1]
    CACHE.mkdir(parents=True, exist_ok=True)
    meta_f = CACHE / (re.sub(r"[^A-Za-z0-9]+", "_", title)[:80] + ".json")
    meta = json.loads(meta_f.read_text()) if meta_f.exists() else None
    if not meta:
        try:
            meta = info(title)
        except Exception as e:  # noqa: BLE001
            print(f"  Müzik bilgisi alınamadı ({title}): {e}")
            return None, ""
        if not meta:
            print(f"  Müzik bulunamadı: {title}")
            return None, ""
        meta_f.write_text(json.dumps(meta, ensure_ascii=False))
    if not meta.get("ok"):
        print(f"  Müzik lisansı uygun değil ({meta.get('license')}): {title}")
        return None, ""
    ext = Path(urllib.parse.urlparse(meta["url"]).path).suffix or ".ogg"
    path = meta_f.with_suffix(ext)
    if not path.exists():
        try:
            path.write_bytes(_get(meta["url"], timeout=180))
        except Exception as e:  # noqa: BLE001
            print(f"  Müzik indirilemedi: {e}")
            return None, ""
    credit = ""
    lic = meta.get("license", "")
    if not re.match(r"^(public domain|pd|cc0)", lic, re.I):
        who = meta.get("artist") or "Wikimedia Commons"
        credit = f"Müzik: {title.removeprefix('File:').rsplit('.', 1)[0]} — {who} ({lic}, Wikimedia Commons)"
    return str(path), credit
