# Günlük bölüm üretimi (Claude için talimat)

Her gün bir "Can Merak Ediyor" bölümü üretilir ve videosu sohbete gönderilir.

1. `git pull` (dal: claude/sleepy-euler-x9t04z).
2. `konular.md`'den sıradaki işaretlenmemiş konuyu seç.
3. `bolumler/NNN-kisa-ad.json` yaz (bir önceki bölümü örnek al). Kurallar:
   - Sadece iki konuşan: **Can** (soran, şaşıran, sevinen) ve **Bilge** (anlatan). `tts_mode: single`.
   - Toplam **110–130 kelime**, 9–12 sahne, her sahne en fazla ~20 kelime. Video ~50–60 sn.
   - 1. sahne: Can'ın merak uyandıran kanca sorusu ("…? Cevabı beni çok şaşırttı!" gibi). `hook` aynı soru.
   - Bilgiler **doğru** ve çocuk diliyle; bir "vay be" anı, sonda bir yan soru ile ikinci bir şaşırtma.
   - Son sahne: yorumlara soru yazma çağrısı.
   - Mekân, duygu, hareket, poz, efekt ve geçişleri çeşitlendir; aynı mekânı 3 sahneden fazla kullanma.
   - Video **60 sn'yi geçmez** (`max_duration: 62`); dry-run süresi 45–55 sn olmalı.
   - En az 4 sahnede konuyu gösteren **nesne** (`objects`, bkz. `reels/objects.py`), en az 2 **bilgi kartı**
     (`card`, en fazla 3 kelime, BÜYÜK harf: "7 RENK!"). Nesne yoksa en yakın olanı seç (sun, earth, lightbulb…).
   - **Ses efektleri zorunlu:** `sound_effects: false` asla kullanılmaz. Efektler sahne bilgisinden gelir; her bölümde
     en az 1 `jump`, 1 `walk_in`, 2 `surprised`, 1 `cheer` veya `confetti` olsun (kayma düdüğü+boing, adımlar,
     "vuuup", çan). Nesne çıkınca "pop" (+ soru işaretinde tık-tık, bulutta gürleme, balık/ahtapotta blup),
     kart açılınca "tada", geçişlerde "whoosh", açılışta parıltı, sonda çan çalar.
   - Mekânlar: meadow, forest, night, beach, city, space, room, underwater, sunset, kitchen, classroom, lab.
   - `instagram.caption` (emoji'li, kısa) ve 8–12 `hashtags`.
4. `python -m reels make bolumler/NNN-….json --dry-run -o output/test.mp4` ile dene, bir kareye bak.
5. `konular.md`'de konuyu `[x]` yap, dosya yolunu yaz; commit + push.
6. İş akışını başlat:
   `gh api -X POST repos/cihannis/Instagram-Reels/actions/workflows/video.yml/dispatches -f ref=claude/sleepy-euler-x9t04z -f 'inputs[senaryo]=bolumler/NNN-….json'`
7. Bitene kadar bekle. Hata: günlük kota (429 PerDay) ise kullanıcıya söyle ve 1 saat sonra tekrar dene;
   başka hata ise düzelt.
8. Release'teki MP4'ü indir (`gh api repos/.../releases/tags/video-N`, sonra
   `gh api -H 'Accept: application/octet-stream' repos/.../releases/assets/ID > output/…mp4`),
   kapağı da (`…_kapak.png`) indir; ikisini sohbete gönder; mesajda Instagram açıklamasını ve etiketleri kopyalanabilir şekilde ver.

Kanal bilgisi `kanal.json`'da (seri adı, `@kullanıcı adı`). Kullanıcı adı boşsa videoda sadece seri adı görünür.
