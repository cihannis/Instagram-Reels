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

## 🎨 2.5D çizgi film modu (ücretsiz)

Görsel API'si kullanılmaz: arka planlar ve karakterler bilgisayarınızda çizilir. Konuşan karakterin
ağzı seslendirmeyle senkron oynar, karakterler göz kırpar ve zıplar. Görseller için **sıfır maliyet**.

```bash
python -m reels make examples/cizgi_film.json -o output/cizgi_film.mp4
```

| Alan | Açıklama |
|---|---|
| `characters` | `{"Ad": {"kind": "fox", "color": "#F97316", "accessory": "scarf", "voice": "Puck", "style": "..."}}` |
| `kind` | `child` (insan çocuk), `fox`, `cat`, `dog`, `bear`, `rabbit`, `owl`, `penguin`, `frog`, `blob` |
| `accessory` | `scarf`, `bowtie`, `glasses`, `hat`, `bow`, `crown`, `cape`, `mask`, `headband`, `backpack`, `badge`; birden fazla ve renkli: `"cape:#2563EB+badge"` |
| çocuk (`child`) | `color` = ten rengi; `hair`, `hair_style` (`short`, `curly`, `spiky`, `bob`, `ponytail`, `pigtails`, `long`), `shirt`, `pants`, `shoes`, `outfit` (`tshirt`, `dress`, `hoodie`), `freckles` |
| sahne `setting` | `meadow`, `forest`, `night`, `beach`, `city`, `space`, `room` |
| sahne `cast` | Sahnedeki karakterler: `"Pıtırcık"` ya da `{"name": "Pıtırcık", "mood": "...", "action": "...", "pose": "..."}` |
| `mood` | `happy`, `neutral`, `excited`, `surprised`, `sad`, `angry`, `sleepy` (boşsa konuşan mutlu) |
| `action` | `idle`, `jump`, `walk_in`, `walk_out`, `dance`, `shiver` |
| `pose` | `idle` (konuşurken el jestleri), `wave`, `cheer`, `point` |
| sahne `speaker` | Repliği söyleyen karakter: onun sesi kullanılır, ağzı oynar, diğerleri ona bakar |
| sahne `props` | `star`, `shooting_star`, `sparkles`, `hearts`, `rain`, `snow`, `confetti`, `zzz`, `music_notes` |
| sahne `transition` | Sonraki sahneye geçiş: `fade`, `circleopen`, `slideleft`, `wipeleft`, `none` … (varsayılan `transition`) |
| `karaoke` | `true`: altyazıda kelimeler söylendikçe renklenir |

Görünüm 2.5D'dir: karakterler ve nesneler gerçek bir ışık modeliyle (yan ışık, parlama, gece mavi /
gündüz sıcak kenar ışığı) aydınlatılır, parçalar birbirine yumuşak gölge düşürür, uzak plan hafif
bulanıktır ve kamera katmanlı (parallax) hareket eder.

Otomatik olarak: bulutlar akar, yıldızlar ışıldar, gece/ormanda ateş böcekleri uçar, kamera
konuşana doğru yavaşça yaklaşır, karakterler göz kırpar ve konuşurken el kol hareketi yapar.

### Ortak karakterler: `karakterler.json`

Ana karakterler (başrol **Can** ve **Bilge** baykuş) depo kökündeki `karakterler.json` dosyasında
tanımlıdır ve tüm senaryolar onları otomatik kullanır; senaryoda sadece adlarını yazmak yeterlidir.
Senaryodaki `characters` aynı adı tanımlarsa o alanlar üstüne yazılır. Örnek: `examples/can_gokyuzu.json`.

### Ücretsiz kota için: `"tts_mode": "single"`

Gemini TTS ücretsiz katmanında dakikalık ve günlük istek sınırı çok düşüktür. `"tts_mode": "single"`
ile tüm video **tek istekte** seslendirilir (en fazla 2 farklı ses, ör. anlatıcı + bir karakter),
ses sessizlik aralarından sahnelere bölünür. Varsayılan `per_scene` her sahne için ayrı istek atar.

### Konu nesneleri ve bilgi kartları
Sahneye `"objects": [{"type": "rainbow", "pos": "center", "size": 0.9, "anim": "float", "at": 0.4}]`
ve `"card": {"text": "7 RENK!", "sub": "Güneş ışığında", "at": 0.6}` eklenebilir.
Nesneler: octopus, bee, honey, volcano, moon_phases, rainbow, earth, heart, snowflake, storm_cloud,
fish, magnet, sun, question, lightbulb. Konumlar: center, left, right, top, low_left, low_right.
Hareketler: float, pulse, spin, shake, flash.

### Marka, ses efektleri, kapak
- `kanal.json`: `series` (köşedeki rozet), `username` (rozet altında `@ad`; sonda "TAKİP ET!" kartı), `tagline`.
- Ses efektleri her videoda otomatik: açılışta parıltı, geçişlerde whoosh, zıplamada kayma düdüğü + boing,
  yürüyüşte adımlar, şaşırmada "vuuup", titremede "brrr", nesnede pop (soru: tık-tık, bulut: gürleme,
  balık/ahtapot: blup), kartta "tada", sevinçte ve sonda çan. Efektsiz sahne kalmaz.
  Konuşma sırasında efektler ~6 dB kısılır (ducking) ki ses net kalsın. Seviye: `sfx_volume` (0.5).
- Her videonun yanında `<ad>_kapak.png` (1080x1920 kapak) üretilir. `"brand": false` hepsini kapatır.

### Altyazı-ses hizalaması
Gerçek seslendirmede faster-whisper (`WHISPER_MODEL`, varsayılan `small`) kelime zamanlarını bulur;
karaoke altyazı sesle tam eşleşir. Bulunamazsa sessizliklere göre bölmeye döner.
İş akışındaki "hizalama_testi" seçeneği Gemini kotası harcamadan bunu dener.

### Maliyet

- **Görüntü:** tamamen yerel, ücretsiz.
- **Ses:** Gemini TTS, AI Studio'nun ücretsiz katmanından (faturalandırma açmadan) alınan anahtarla
  günlük limit dahilinde kullanılır. Güncel limitler: https://ai.dev/rate-limit. Sesler `.cache/tts`
  içinde saklanır; videoyu tekrar üretmek kota harcamaz.

Yollar senaryo dosyasının bulunduğu klasöre göredir. Not: varsayılan font emoji içermez.
