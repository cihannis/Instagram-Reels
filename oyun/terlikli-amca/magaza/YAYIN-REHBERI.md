# Terlikli Amca: Google Play'e yayın rehberi (telefondan)

Hepsi tarayıcıdan, bilgisayarsız yapılır. Ücret çıkaran tek adım: Google Play geliştirici hesabı
**tek seferlik 25 $** kayıt ücreti ister (Google'ın kuralı; yerine geçecek ücretsiz bir yol yok). AdMob, GitHub
Actions ve diğer her şey ücretsizdir.

## 1. AdMob (reklam geliri)
1. https://admob.google.com → Google hesabınla kaydol, ödeme bilgilerini gir (gelir buraya yatar).
2. **Uygulamalar → Uygulama ekle → Android**, “Google Play'de yayımlandı mı?” → Hayır, ad: *Terlikli Amca*.
3. Uygulamanın **Uygulama kimliği**ni kopyala (`ca-app-pub-...~...`).
4. **Reklam birimleri → Ödüllü** (ad: *Devam*) ve **Geçiş** (ad: *Oyun arası*) oluştur; iki **birim kimliği**ni kopyala (`ca-app-pub-.../...`).

## 2. GitHub sırları
GitHub'da depo → **Settings → Secrets and variables → Actions → New repository secret**:

| Ad | Değer |
|---|---|
| `ADMOB_UYGULAMA` | AdMob uygulama kimliği (`~` içeren) |
| `ADMOB_ODULLU` | ödüllü reklam birimi |
| `ADMOB_GECIS` | geçiş reklamı birimi |
| `ANAHTAR_SIFRE` | **uzun, rastgele bir parola** (en az 24 karakter ya da 6 rastgele kelime). Play'e yükleme anahtarı bundan türetilir. Parolayı güvenli bir yere de yaz: kaybolursa Play destekten yükleme anahtarı sıfırlatılır. |

Sırlar girilmezse uygulama yine derlenir, ama Google'ın **test reklamlarını** gösterir ve AAB imzasız olur.

## 3. Derleme
Depoda **Actions → Terlikli Amca Android → Run workflow**. Ayrıca `oyun/terlikli-amca` değişince kendiliğinden çalışır.
Bitince çalıştırmanın sayfasında **Artifacts**:
- `terlikli-amca-deneme-apk`: zip'i aç, `app-debug.apk`'yı telefona kurup dene (bilinmeyen kaynak izni gerekir).
- `terlikli-amca-play-aab`: Play Console'a yüklenecek `app-release.aab`.

## 4. Play Console
1. https://play.google.com/console → geliştirici hesabı aç (25 $), kimlik doğrulaması yap.
2. **Uygulama oluştur**: ad *Terlikli Amca*, varsayılan dil Türkçe, Oyun, Ücretsiz.
3. **Uygulama imzalama**: Play App Signing açık kalsın (varsayılan). İlk AAB yüklenince bizim anahtar “yükleme anahtarı” olur.
4. **Mağaza girişi** (metinler aşağıda), görseller bu klasörde:
   - Uygulama simgesi: `simge-512.png`
   - Öne çıkan görsel: `tanitim-1024x500.png`
   - Telefon ekran görüntüleri: `ekran-1.png` … `ekran-6.png` (1080×1920)
5. **Gizlilik politikası URL'si**: `gizlilik.html` sayfasının herkese açık bağlantısı (içindeki `[iletişim e-postası]` yerine kendi e-postanı yaz).
6. **Uygulama içeriği** formları:
   - Reklam içeriyor mu: **Evet**
   - Hedef kitle: **13 yaş ve üstü** (13 altı seçilirse Aileler politikası ve çocuklara uygun reklam ayarı gerekir)
   - İçerik derecelendirmesi anketi: şiddet yok, komik düşmeler (çizgi film tarzı): genelde **3+/PEGI 3**
   - **Veri güvenliği**: “Cihaz veya diğer kimlikler” → *Toplanıyor*, amaç *Reklam veya pazarlama*, paylaşılıyor (Google AdMob), şifreli aktarım *Evet*, silme talebi: uygulama hesap tutmaz. Başka veri toplanmıyor.
   - Reklam kimliği (AD_ID) kullanımı: **Evet, reklam için**.
7. **Test → Kapalı test**: Google yeni kişisel hesaplardan üretime geçmeden önce **12 test kullanıcısıyla 14 gün** kapalı test ister. AAB'yi önce buraya yükle, arkadaşlarını test kullanıcısı olarak ekle.
8. 14 gün sonra **Üretim** için başvur.

## Mağaza metinleri

**Uygulama adı (30):** Terlikli Amca

**Kısa açıklama (80):** Bas, bacağını uzat, bırak! Muz kabuğuna basmadan mahalleyi turla.

**Tam açıklama:**

Terlikli Amca pazara gidiyor… ama yol tehlikelerle dolu!

Ekrana basılı tut, amcanın bacağı uzasın; bırak, adımını atsın. Çok kısa adım çatlağa, çok uzun adım “cırrt!” diye pantolona gider. Muz kabuğu, su birikintisi, uyuyan kedi, ıslak zemin, çocukların topu, güvercinler… Hepsinden kaçın, en uzağa yürü!

• Terliğini geri isteyen teyze peşinde: oyalanırsan yakalar!
• Altın taşların tam ortasına bas, kombo yap, simitleri katla
• Tek dokunuşla oynanır, fizik temelli komik düşüşler
• Bakkal Hasan, manav Ali, simitçi, berber ve kahvedeki dayılar amcayı görünce selam verir, düşünce de güler
• Çarşıdan sahile, sahilden pazara: yürüdükçe mahalle ve günün saati değişir, gece ışıklar yanar
• Yoldaki simitleri topla, kasket, yelek ve terlik al; kırmızı fes ve altın terlik seni bekliyor
• Her gün yeni 3 görev, tamamladıkça simit ödülü
• Düştün mü? İstersen kısa bir reklam izle, kaldığın yerden devam et

İnternetsiz de oynanır (reklamlar için internet gerekir). Hesap açmak yok, kişisel bilgi istemez.
