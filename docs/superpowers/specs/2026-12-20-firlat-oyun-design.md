# Fırlat — web oyunu (1. aşama) tasarımı

## Amaç
Google Play'de ücretsiz yayınlanıp AdMob reklamıyla gelir getirecek basit, fizik tabanlı bir mobil oyun.
1. aşama: telefonda linkten oynanabilen web oyunu. 2. aşama (ayrı iş): Android paketi + AdMob.

## Hedefler
- Tek kontrol: topa bas, geri çek, bırak (sapan mantığı). Çekme miktarı = güç.
- Çekerken noktalı yörünge önizlemesi.
- Top yer çekimiyle uçar, duvar/engellerden seker; kovaya girince bölüm biter.
- 10 bölüm: 1–3 düz atış, 4–7 duvarlar/sektirme, 8–10 hareketli engel + zıplatan yay.
- Atış sayısına göre 1–3 yıldız; ilerleme cihazda saklanır (localStorage).
- Dikey ekran, sade renkli görünüm, kodla üretilen yumuşak sesler (WebAudio), başarıda konfeti.
- Arayüz Türkçe.

## Hedef dışı
- Reklam, mağaza, hesap, internet bağlantısı (1. aşamada yok).
- Var olan bir oyunun kopyası (karakter, görsel, bölüm) — özgün tasarım.

## Kısıtlar
- Tamamen ücretsiz; dış kütüphane/CDN yok (çevrimdışı çalışmalı, Android'e sarılabilmeli).
- Tek HTML dosyası; dokunmatik öncelikli, fareyle de çalışır.
- Farklı ekran boyutlarında aynı oynanış (sabit mantıksal dünya, ölçekleme).

## Yaklaşımlar
- **A) HTML5 web oyunu → sonra Capacitor ile Android + AdMob eklentisi** — seçildi. Linkten anında denenir, hızlı yineleme, GitHub Actions'ta paketlenebilir.
- B) Godot — fizik güçlü ama her denemede derle-kur gerekir, AdMob topluluk eklentisi; telefondan çalışan kullanıcıya yavaş.
- C) TWA (web sarmalayıcı) — AdMob desteklemiyor, elendi.

## Yapımcıya bırakılan (benim kararlarım)
- Fizik: küçük, kendi yazdığımız çember–doğru parçası çarpışma motoru (sabit zaman adımı), Matter.js yok.
- Dosya: `oyun/firlat/index.html`; oynanabilir link claude.ai artifact olarak yayınlanır.
- Doğrulama: Playwright ile her bölümün çözülebilir olduğunu (en az bir atışın kovaya girdiğini) otomatik test.
