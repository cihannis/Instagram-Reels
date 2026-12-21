# Android uygulaması (Capacitor + AdMob)

Oyunun web dosyaları (`../index.html`, `sahne3d.js`, `modeller.js`, `vendor/`, `fonts/`) Capacitor ile Android uygulamasına
gömülür. Derleme GitHub Actions'ta yapılır: `.github/workflows/terlikli-amca-android.yml`.
Yayın adımları ve mağaza metinleri: `../magaza/YAYIN-REHBERI.md`.

| Dosya | Görevi |
|---|---|
| `hazirla.mjs` | oyunu `www/` içine kopyalar; AdMob reklam birimi kimliklerini (`ADMOB_ODULLU`, `ADMOB_GECIS`) sayfaya ekler |
| `android-yamala.mjs` | `cap add android` sonrası: AdMob uygulama kimliği, dikey ekran, sürüm numarası, imza ayarı |
| `anahtar-turet.py` | Play yükleme anahtarını `ANAHTAR_SIFRE` parolasından türetir (dosya saklanmaz, depo herkese açık) |
| `assets/` | simge ve açılış ekranı kaynakları (`araclar/simge-blender.py` + `araclar/magaza-gorselleri.py`) |

Yerelde (Node 24 + JDK 21 + Android SDK): `npm ci && node hazirla.mjs && npx cap add android && npx capacitor-assets generate --android && node android-yamala.mjs && npx cap sync android && (cd android && ./gradlew assembleDebug)`.
