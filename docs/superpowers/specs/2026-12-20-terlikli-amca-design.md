# Terlikli Amca — web oyunu (1. aşama) tasarımı

## Amaç
Google Play'de ücretsiz yayınlanıp AdMob reklamıyla gelir getirecek basit, fizik tabanlı mobil oyun.
1. aşama: telefonda linkten oynanabilen web oyunu. 2. aşama (ayrı iş): Android paketi (Capacitor) + AdMob.
Komik düşüşler Instagram Reels için de içerik olur.

## Oynanış (onaylandı)
- Tür: adım atma / ragdoll yürüme (Steppy Pants türünde) — ama ÖZGÜN: ad, karakter, görünüm kopyalanmaz.
- Kontrol: bas-tut-bırak. Basılı tutunca öndeki bacak kalkar ve ileri uzanır (tuttukça adım uzar); bırakınca ayak yere iner. Sonra sıra diğer bacağa geçer.
- Karakter: bıyıklı, terlikli, elinde file poşetli amca; mahalle arasından pazara yürüyor.
- Zemin: kaldırım taşları. Basılmaması gerekenler: taş çatlakları, muz kabuğu, su birikintisi, uyuyan kedi. İleride: bozuk kaldırım, merdiven, simitçi tezgâhı.
- Yanlış basınca / dengesini kaybedince ragdoll fiziğiyle komik düşüş → oyun biter.
- Sonsuz: skor = metre, en iyi skor cihazda (localStorage). Yavaş yavaş zorlaşır.
- 2. aşamada: "Reklam izle, kaldığın yerden devam et" (ödüllü reklam).

## Kısıtlar
- Tamamen ücretsiz; dış kütüphane/CDN yok, çevrimdışı çalışır.
- Tek HTML dosyası, dikey ekran, dokunmatik öncelikli (fare/klavye de çalışır).
- Kodla üretilen yumuşak sesler (WebAudio), çizimler kodla (canvas). Arayüz Türkçe.

## Yaklaşımlar
- **A) HTML5 web oyunu → sonra Capacitor + AdMob** — seçildi (linkten anında denenir, GitHub Actions'ta paketlenir).
- B) Godot — derle-kur döngüsü telefondan yavaş. C) TWA — AdMob yok, elendi.

## Yapımcıya bırakılan (benim kararlarım)
- Fizik: kendi küçük Verlet ragdoll motoru (noktalar + çubuk kısıtları + zemin çarpışması), sabit zaman adımı.
- Yürürken gövde kinematik/yarı-fizik sürülür; düşüşte tam ragdoll'a geçilir (kontrol edilebilirlik için).
- Dosya: `oyun/terlikli-amca/index.html`; oynanabilir link claude.ai artifact olarak yayınlanır.
- Doğrulama: Playwright ile otomatik oynayan test (doğru zamanlamayla engel atlayıp ilerleyebildiğini, tehlikeye basınca düştüğünü) + ekran görüntüsü kontrolü.
