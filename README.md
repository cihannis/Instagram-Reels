# Instagram Reels Üretici (Gemini TTS)

JSON senaryodan **1080x1920, 30fps, H.264/AAC** dikey Reels videosu üretir:

1. Her sahnenin metni **Gemini TTS** ile seslendirilir (önbelleğe alınır, tekrar ücretlendirilmez).
2. Arka plan: renk / gradyan, görsel (Ken Burns yakınlaşma) veya video (döngülü, kırpılmış).
3. Konuşmayla senkron, kelime grupları halinde "pop" animasyonlu altyazılar + üstte kanca (hook) yazısı.
4. İsteğe bağlı arka plan müziği (kısık ses, sonda fade-out).

## Kurulum

Gerekenler: Python 3.10+, `ffmpeg` (libass ile), Pillow.

```bash
pip install -r requirements.txt
export GEMINI_API_KEY="..."   # https://aistudio.google.com/apikey
```

## Kullanım

```bash
python -m reels make examples/ornek.json -o output/ornek.mp4
python -m reels make examples/ornek.json --dry-run     # API'siz, sessiz sesle hızlı önizleme
python -m reels tts "Merhaba!" --voice Puck --style "Neşeli söyle" -o merhaba.wav
python -m reels voices                                 # Gemini ses listesi
```

## Senaryo formatı

```json
{
  "voice": "Kore",
  "style": "Enerjik ve samimi bir Türkçe ile söyle",
  "hook": "Bunu bilmiyordun!",
  "music": "assets/muzik.mp3",
  "scenes": [
    { "text": "Seslendirilecek metin.", "background": "gradient:#0f172a,#7c3aed" },
    { "text": "İkinci sahne.", "background": "assets/foto.jpg", "style": "Fısıldayarak söyle" },
    { "text": "Üçüncü sahne.", "background": "assets/klip.mp4", "caption": "Ekranda farklı yazı" }
  ]
}
```

| Alan | Varsayılan | Açıklama |
|---|---|---|
| `voice` | `Kore` | Gemini hazır sesi (`python -m reels voices`) |
| `style` | – | Doğal dille ton/üslup talimatı (sahne bazında da verilebilir) |
| `model` | `gemini-2.5-flash-preview-tts` | `GEMINI_TTS_MODEL` ortam değişkeniyle de değişir (ör. `gemini-2.5-pro-preview-tts`) |
| `hook` | – | İlk sahne boyunca üstte gösterilen kanca yazısı |
| `music`, `music_volume` | –, `0.12` | Arka plan müziği ve seviyesi |
| `pause` | `0.35` | Sahneler arası sessizlik (sn) |
| `font`, `fonts_dir`, `font_size` | DejaVu Sans, 82 | Altyazı fontu (kendi .ttf'lerinizi `assets/fonts` içine koyup `fonts_dir` verin) |
| `words_per_caption` | `4` | Ekranda aynı anda gösterilecek en fazla kelime |
| `highlight_color` | `#FFD60A` | Hook kutusu rengi |

| `caption_position` | `center` | `center` veya `bottom` (çizgi filmde karakteri kapatmaz) |

## 🎨 Çizgi film modu

Sahnelere `image_prompt` yazınca her sahne için **Gemini** (`gemini-2.5-flash-image`) ile 9:16 çizgi film
görseli çizilir, görsel kamera hareketiyle canlandırılır. Karakterlere ayrı sesler verilebilir.

```bash
python -m reels make examples/cizgi_film.json -o output/cizgi_film.mp4
```

| Alan | Açıklama |
|---|---|
| `art_style` | Tüm görsellere uygulanan çizim tarzı (İngilizce yazmak daha iyi sonuç verir) |
| `characters` | `{"Ad": {"voice": "Puck", "style": "...", "look": "karakterin görünüşü"}}` |
| sahne `speaker` | Repliği söyleyen karakter: o karakterin sesi ve tonu kullanılır |
| sahne `image_prompt` | Sahnenin ne gösterdiği |
| sahne `motion` | `zoom-in`, `zoom-out`, `pan-left`, `pan-right`, `shake`, `none` (boşsa sırayla) |
| `reference_images` | Karakter tasarımı için kendi görselleriniz (en fazla 3) |
| `consistent_characters` | `true` ise ilk sahnenin görseli sonraki sahnelerde referans olur; karakter aynı kalır |
| `image_model` | `GEMINI_IMAGE_MODEL` ile de değişir |

Görseller `.cache/images` içinde saklanır. Beğenmediğiniz bir sahneyi yeniden çizdirmek için o sahnenin
`image_prompt`'unu değiştirin. `--dry-run` görsel yerine basit bir yer tutucu çizer.

Yollar senaryo dosyasının bulunduğu klasöre göredir. Not: varsayılan font emoji içermez.
