// "cap add android" sonrası Android projesine oyunun ayarlarını işler:
// AdMob uygulama kimliği, dikey ekran, sürüm numarası ve (varsa) yayın imzası. Ortam değişkenleri:
//   ADMOB_UYGULAMA  AdMob uygulama kimliği (ca-app-pub-...~...); yoksa Google'ın test kimliği
//   SURUM_KODU      artan tam sayı (GitHub Actions çalıştırma numarası); SURUM  görünen sürüm, ör. 1.0.3
//   ANAHTAR_DOSYA, ANAHTAR_SIFRE, ANAHTAR_TAKMA  yükleme anahtarı (PKCS#12, anahtar-turet.py) ve parolası; yoksa imzasız
import fs from 'fs';
import path from 'path';
import { fileURLToPath } from 'url';

const here = path.dirname(fileURLToPath(import.meta.url));
const app = path.join(here, 'android', 'app');
const yaz = (f, fn) => { const p = path.join(app, f); const s = fs.readFileSync(p, 'utf8'); const t = fn(s); if (t === s) throw new Error('değişmedi: ' + f); fs.writeFileSync(p, t); };

const ADMOB = process.env.ADMOB_UYGULAMA || 'ca-app-pub-3940256099942544~3347511713';
yaz('src/main/AndroidManifest.xml', s => s
  .replace('android:launchMode="singleTask"', 'android:launchMode="singleTask"\n            android:screenOrientation="portrait"')
  .replace('    </application>', '        <meta-data\n            android:name="com.google.android.gms.ads.APPLICATION_ID"\n            android:value="@string/admob_app_id" />\n    </application>')
  .replace('</manifest>', '    <uses-permission android:name="android.permission.VIBRATE" />\n</manifest>'));
yaz('src/main/res/values/strings.xml', s => s.replace('</resources>', `    <string name="admob_app_id">${ADMOB}</string>\n</resources>`));

const kod = parseInt(process.env.SURUM_KODU || '1', 10), ad = process.env.SURUM || '1.0.' + kod;
yaz('build.gradle', s => {
  s = s.replace(/versionCode \d+/, 'versionCode ' + kod).replace(/versionName "[^"]*"/, `versionName "${ad}"`);
  if (process.env.ANAHTAR_DOSYA) {
    s = s.replace('    buildTypes {\n        release {', `    signingConfigs {
        release {
            storeFile file(System.getenv("ANAHTAR_DOSYA"))
            storeType "pkcs12"
            storePassword System.getenv("ANAHTAR_SIFRE")
            keyAlias System.getenv("ANAHTAR_TAKMA")
            keyPassword System.getenv("ANAHTAR_SIFRE")
        }
    }
    buildTypes {
        release {
            signingConfig signingConfigs.release`);
  }
  return s;
});
console.log('android yamalandı: sürüm', kod, ad, process.env.ANAHTAR_DOSYA ? '(imzalı)' : '(imzasız)', process.env.ADMOB_UYGULAMA ? '(gerçek AdMob)' : '(test AdMob)');
