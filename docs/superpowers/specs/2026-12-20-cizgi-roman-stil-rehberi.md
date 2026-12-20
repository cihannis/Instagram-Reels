# Terlikli Amca — Çizgi Roman Stil Rehberi (kalıcı stil)

Tarih: 2026-12-20 · Yön: **sade ve cilalı çizgi roman**: kalın kontur, düz ve canlı renkler, nokta deseni yok denecek kadar az. Öncelik: telefonda okunurluk.
Uygulayan: Görsel uzmanı · Doğrulayan: QA · Kod: `oyun/terlikli-amca/sahne3d.js` (INK dalı), `index.html` (HUD).
Ölçüler **CSS pikseli** (390x844 dikey görünüm) cinsindendir. Fiziksel piksel = CSS px x DPR.

## 0. Tek stil
- Hamur ve piksel stilleri kaldırılır: `STILLER`, `STIL_AD`, `STIL_KEY`, `STIL_BTN`, menüdeki `🎨` düğmesi ve `inBtn(e, STIL_BTN())` dalı silinir. `Sahne3D` her zaman `stil: 'ink'` ile çağrılır.
- Eski `terlikliAmca.stil` anahtarı okunmaz (gerekirse bir kez `removeItem`).
- `stil !== 'hamur'` koşulları (ör. `drawSfx` çağrısı) koşulsuz hâle gelir.

## 1. Renk paleti
Kural: **karakterler ve tehlikeler doygun/koyu, arka plan açık/orta doygunlukta.** Ön plan her zaman arka plandan "öne çıkar".

| Grup | Renkler |
|---|---|
| Gökyüzü (3 durak, düz geçiş) | üst `#7cc6ee`, orta `#cfeefa`, ufuk `#fff1cf` |
| Binalar `HOUSE_COLS` (6) | `#f2b880` kayısı, `#f0d78c` hardal, `#a7c4a0` adaçayı, `#f2a7a2` gül, `#cbb9dc` lila, `#e8dcc6` kum |
| Bina ayrıntı | çatı `#b5523b`, kapı `#6b4226`, pencere çerçeve `#fff6e5`, cam `#4f6f8f`, yanan cam `#ffe08a` |
| Kaldırım `TILE_COLS` | `#dcd3c2`, `#d2c8b5`, `#e4dccd`, `#d6ccb9`; derz `#a99d88`; bordür `#b3b3b3`; yol `#4d525a`, şerit `#f2f2f2` |
| Amca | ten `#f1c27d`, gömlek `#9cc3e6`, yelek `#6e4526` (eskisinden koyu), pantolon `#34445f` / uzak bacak `#29364c`, terlik `#9b6530` + taban `#5c3a1c`, bıyık/saç `#4a4a4a` / `#d9d9d9` |
| Esnaf | önlük beyaz `#f4f4f4`, manav `#2a9d4a`, kahveci `#355070` / `#6d597a`; ten `#f1c27d`; tabela zemin `#1f2a44`, yazı `#ffd166` |
| Tehlike: çatlak | boşluk `#120e0c`, kırık taşlar `#8c806b` / `#9a8c74` (kaldırımdan belirgin koyu) |
| Tehlike: muz | kabuk `#ffd21f`, iç `#fff3b0`, uçlar `#4a3418` |
| Tehlike: su | **opak** `#2a6fc0`, kenar `#1d4f80`, halka `#ffffff` |
| Tehlike: kedi | gövde `#f08a24`, çizgiler `#b85c12`, burun `#e46a8a` |
| Uyarı çerçevesi | `#e63946` |
| Arayüz | mürekkep `#141014`, kağıt `#fffaf0`, kırmızı `#e63946`, sarı `#ffd93b`, anlatı kutusu `#ffe9a8`, yeşil düğme `#2a9d4a`, ödüllü reklam düğmesi `#7b4fd6` |

- Su birikintisi şu an `transparent: true` → normal geçişinde gizleniyor, **konturu yok**. Çizgi roman stilinde opak yapılır (yalnız halkalar saydam kalır).
- Muz ve kedinin altına temas gölgesi: elips, `#000` %30, tehlike genişliği x 1.1. Parlaklık kontrastı düşük olan tehlikelere yerel kontrast sağlar.
- Kaldırım rengi mesafeyle değişmez (bkz. QA: "15 m sonra beyaza dönme" hatası).

## 2. Kontur
| Sınıf | Kalınlık | Renk |
|---|---|---|
| Ön plan: amca, esnaflar, tehlikeler | **3 CSS px** (±0.5) | `#141014` tam opak |
| Orta plan: dükkân vitrinleri, tabelalar, bordür | 2 CSS px | `#141014` |
| Arka plan: binalar, pencereler, çatılar | **1.5 CSS px** | `#3a3340`, %70 karışım |

- Uygulama: shader'da `px` = `bufSize.y / 844 * 1` (şu an `/760`); örnek ofseti `o = px * k / res`, k ön plan 1.5, arka plan 0.75. Sınıf ayrımı doğrusal derinlikle: `ld < 9.6` (kameradan amca/kaldırım düzlemi ≈ 7.9–9) ön plan; `ld > 10.5` arka plan; arası yumuşak geçiş. Derinlik yetmezse normal hedefinin alfa kanalına "ön plan" bayrağı yazılır (ön plan nesnelerinde ayrı override malzemesi).
- Normal kenar eşiği (`smoothstep(0.75, 0.45, ...)`) arka planda kapatılır: binaların iç çizgileri yalnızca derinlik farkından gelsin, kalabalık olmasın.
- El çizimi titreşimi (`j`) genliği `0.9` → **`0.35`**, sıklık 12 → **8 Hz**; arka planda 0. "Cilalı" his için çizgi kaynamaz, yalnızca hafif canlıdır.
- Ölçüm (QA): 390x844, DPR 3 ekran görüntüsü; amcanın sırtı ve kaldırım arasında kenara dik 5 noktada koyu (L < 20) piksel sayısı / 3 = CSS kalınlığı. Ön plan ort. 2.5–3.5, arka plan 1–2.

## 3. Gölgelendirme ve doku
- Toon: **3 ton** (aydınlık 1.0, orta 0.78, gölge 0.55 çarpanı). Yumuşak geçiş yok; ton sınırı keskin.
- Doygunluk: `1.25` → **`1.10`** (palet zaten canlı; 1.25 ten rengini turuncuya kaydırıyor).
- Yarım ton: yalnızca **gölgede** (`lum < 0.35`), nokta yarıçapı en fazla `0.30` (şimdi 0.48), karışım `0.35` (şimdi 0.85), ızgara aralığı 6 CSS px. Yüzlerde, gökyüzünde, arayüzde, tehlikelerin üstünde **yok** (tehlikeler zaten koyu değil; gölgeleri temas elipsi).
- Kağıt dokusu: `0.97 + 0.03*h` → **`0.985 + 0.015*h`** (±%1.5), statik (kare başına değişmez).

## 4. Arayüz (index.html)
**Yazı tipi:** Başlık, skor ve efekt yazıları için **Bangers** (Vernon Adams, SIL Open Font License 1.1). `woff2` dosyası `oyun/terlikli-amca/fonts/` altına `OFL.txt` ile birlikte gömülür (ağdan çekilmez; çevrimdışı çalışmalı). Gövde metni (talimat, ipucu) sistem fontu `800`.
- Önce Türkçe glif testi: `ŞĞİÇÖÜ şğıçöü`. Eksik glif varsa yedek: sistem fontu `italic 900` + iki kat kontur (dış `#141014` 0.22 x boyut, iç beyaz 0.08 x boyut) + 3 px sert gölge; bu da çizgi roman hissini verir.
- Ortak "sert gölge": bulanıklık yok, `(+3, +3)` px `#141014`. Yuvarlak köşe en fazla 4 px; paneller düz köşeli.

| Öğe | Kural |
|---|---|
| Skor (`drawHud`) | üst orta, y = 56, Bangers 44 px, beyaz dolgu, 5 px `#141014` kontur, sert gölge. Rekor altında anlatı kutusu (`#ffe9a8`, 2 px kenar, 14 px yazı "REKOR 123 m"). |
| Ses düğmesi | sağ üst 44x44 dokunma alanı; dolu daire `#fffaf0` + 3 px kenar (şimdiki yarı saydam siyah daire yerine). |
| Menü başlığı (`drawMenu`) | "TERLİKLİ / AMCA" iki satır, Bangers 64 px (`W*0.16` en çok), −4° eğik, dolgu `#e63946`, 6 px kontur, `(+5,+5)` `#ffd93b` sert gölge. Talimatlar anlatı kutusunda; emoji yerine basit çizilmiş ok/el ikonu isteğe bağlı. Stil düğmesi **yok**. |
| Konuşma balonu (`bubble`) | beyaz elips/yuvarlatılmış dikdörtgen, 3 px `#141014` kenar, ağza doğru 14 px tabanlı üçgen kuyruk (kuyruk kenarı da konturlu, birleşim yerinde çizgi yok). İç boşluk 10x6 px, en fazla 2 satır, yazı 16–18 px. |
| Bağırma balonu | düşüşte `LINES` için: 14 dikenli balon, diken derinliği %18, dolgu `#fffaf0`, 3 px kenar, yazı büyük harf. Tehlike uyarısı 3D `warnFrame` ile kalır; ek balon yok (ekran kalabalığı). |
| Oyun sonu (`drawOver`, `card`) | çizgi roman paneli: düz köşe, 4 px kenar, +1.5° eğik, `(+6,+6)` sert gölge, zemin `#fffaf0`. Üstte anlatı kutusu: `TIPS[reason]`; ortada `LINES[reason]` kırmızı Bangers 30 px; skor 52 px. Düğmeler: dikdörtgen, 3 px kenar, sert gölge; basınca gölge 0'a iner, düğme +3 px kayar. |
| Ödüllü reklam düğmesi | panelde, "Tekrar oyna"nın **üstünde değil altında**; mor `#7b4fd6`, metin "Reklam izle: kaldığın yerden devam" (Reklam kelimesi açık yazılır). Geçiş reklamı yalnızca panel kapanıp yeni oyun başlarken, en sık 3 oyunda bir ve ilk 2 dakikada hiç. Reklam düğmesi oyun düğmesi gibi görünüp kandırmaz. |

**Efekt yazıları (`drawSfx`, `SFX`):**
- Eşleşme sabit: çatlak `ÇAT!`, muz `VIIIZ!`, su `ŞLAP!`, kedi `PAT!`, split `CIRRT!`. Yeni yazı eklenmez (kapsam).
- Yıldız çapı `0.30 x W` (390'da ~117 px), 12 köşe, dolgu `#ffd93b`, 4 px kenar; yazı Bangers, kırmızı `#e63946`, 0.12 x r kontur.
- Zamanlama: 0→1.15 ölçek 100 ms, 1.15→1.0 80 ms, 600 ms sabit, 200 ms solma = **~0.98 s**. Rastgele açı −8°…+8°.
- Yer: ekranın üst %45'i içinde, amcanın **başının karşı tarafında**; konuşma balonu başın önünde-üstünde ise efekt arkada-üstte. Yıldız kutusu baş kutusu (başın izdüşümü ± 0.3 birim) ve balon kutusuyla **kesişmez**; kesişirse yukarı kaydırılır, ekran dışına taşarsa kenara kenetlenir (12 px pay).

## 5. Hareket hissi
- **Bacak uzatırken hız çizgileri:** `S.reach` en büyük erişimin %60'ını geçince salınan ayağın arkasında 3 yatay çizgi, uzunluk 18→40 px (erişimle doğrusal), 2 px `#141014` %70. %85 üstünde (split riski) çizgiler `#e63946` ve 5 adet, ±1.5 px titrer. Bu aynı zamanda split uyarısıdır.
- **Düşerken:** amcanın etrafında 10 ışınsal çizgi, iç yarıçap 60 px, uzunluk 30 px, 2 px, 250 ms içinde dışarı kayıp solar.
- **Kare donması:** yere çarpmada (`R.hitGround`) **70 ms** donma (mantık `dt = 0`, çizim devam). Toplam düşüşte bir kez.
- **Sarsıntı:** `S.shake = 1`, sönüm `dt*3` → **`dt*4`** (~250 ms); genlik çarpanı `0.12` → **`0.08`** birim. Ekran flaşı yok (ışığa duyarlılık).
- Ayarlardaki "hareket azalt" ileride eklenirse: sarsıntı 0, donma kalır.

## 6. Okunurluk kuralları ve QA ölçütleri
Görünüm: Chrome DevTools 390x844, DPR 3 + gerçek orta sınıf Android (4 GB RAM).
1. Amcanın dış konturu **her karede** kapalı ve görünür (koşu, uzatma, düşüş; 10 rastgele kare ekran görüntüsünde kopuk kontur yok). Saydam nesne amcanın konturunu silmez.
2. Tehlike–kaldırım: parlaklık kontrastı **≥ 3:1** (çatlak boşluğu ~12:1, su `#2a6fc0` ~3.4:1) **veya** tam ön plan konturu + temas gölgesi (muz, kedi). QA: her tehlike tipi 3 m mesafeden, ekran görüntüsünde 0.5 sn bakışla 5 kişiden ≥ 4'ü doğru adlandırır.
3. Balon ve efekt yıldızı amcanın yüzünü (baş kutusu) **hiçbir karede** kapatmaz; esnaf balonları esnafın yüzünü kapatmaz.
4. Skor ve düğmeler 3D sahne üstünde her arka plan renginde okunur (beyaz yazı + 5 px kontur; skor 1 m'den okunur).
5. Arka plan binalarının konturu ön plandakinden görünür biçimde ince (bkz. §2 ölçüm).
6. Yarım ton nokta yüz, gökyüzü ve tehlike üstünde görülmez (yakın çekim ekran görüntüsü).
7. Türkçe harfler (Ş, Ğ, İ, ı) tüm yazılarda doğru çizilir, kutu/yedek glif yok.

**Mesafe kontrol listesi** (her biri ekran görüntüsü ile):
| | 20 m | 60 m | 150 m |
|---|---|---|---|
| Kaldırım taşı rengi palette (`#d2c8b5`–`#e4dccd`), beyaza dönmüyor | ✓ | ✓ | ✓ |
| Dükkânlar bina alt katında, kapı/pencere kapatmıyor, önünde ayrı dükkân yok | ✓ | ✓ | ✓ |
| Her tehlike tipi konturlu ve ayrışıyor; su opak ve konturlu | ✓ | ✓ | ✓ |
| Hız çizgileri %60 / %85 eşiğinde doğru renkte | ✓ | ✓ | ✓ |
| Kontur kalınlığı değişmiyor (hız artınca titreme/kopma yok) | ✓ | ✓ | ✓ |
| Efekt yazısı + balon çakışmıyor (her tehlikeyle bir düşüş) | ✓ | ✓ | ✓ |

**Performans:** 390x844'te, orta sınıf Android'de 60 sn oyun: ortalama **≥ 50 fps**, kare süresi p95 **≤ 25 ms**; DevTools 4x CPU kısıtında ≥ 40 fps. `autoQuality` düşük moda geçebilir ama kontur kaybolmaz (yalnız gölge haritası ve MSAA düşer). Piksel oranı en fazla 2. Font yüklemesi ilk karede ≤ 150 ms gecikme; yüklenene kadar yedek fontla çizilir, ekran boş kalmaz.

## 7. Kapsam dışı
- Hamur ve piksel stilleri, stil seçici, stil başına ayrı palet.
- Sayfa/panel bölmeli ekran düzeni, sepya/eski kâğıt filtresi, yoğun tarama (crosshatch), tam ekran yarım ton.
- Yeni efekt yazıları, ekran flaşı, kalıcı kenar çerçevesi (vinyet).
- Ücretli veya lisansı belirsiz fontlar (ör. işletim sistemine ait çizgi roman fontları); yalnız OFL.
- Var olan çizgi roman/oyun karakterlerine, logolarına veya tanınmış imza görünümlerine benzetme. Amca, esnaflar ve kedi bu oyuna özgü kalır.
- Oyun mekaniği ve zorluk sayıları (bu belge yalnız görünüm; mekanik için ana tasarım belgesi).
