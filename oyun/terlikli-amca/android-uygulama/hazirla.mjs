// Oyunun web dosyalarını www/ klasörüne kopyalar (Capacitor bunu uygulamaya gömer).
// Gerçek AdMob reklam birimi kimlikleri ortam değişkenlerinden gelir; yoksa Google'ın test kimlikleri kalır.
import fs from 'fs';
import path from 'path';
import { fileURLToPath } from 'url';

const here = path.dirname(fileURLToPath(import.meta.url));
const oyun = path.join(here, '..');
const www = path.join(here, 'www');
fs.rmSync(www, { recursive: true, force: true });
fs.mkdirSync(www, { recursive: true });
for (const f of ['index.html', 'sahne3d.js', 'modeller.js']) fs.copyFileSync(path.join(oyun, f), path.join(www, f));
for (const d of ['vendor', 'fonts']) fs.cpSync(path.join(oyun, d), path.join(www, d), { recursive: true });

const kimlik = {};
if (process.env.ADMOB_ODULLU) kimlik.odullu = process.env.ADMOB_ODULLU;
if (process.env.ADMOB_GECIS) kimlik.gecis = process.env.ADMOB_GECIS;
fs.writeFileSync(path.join(www, 'reklam-kimlikleri.js'), 'window.REKLAM_KIMLIK=' + JSON.stringify(kimlik) + ';\n');
let html = fs.readFileSync(path.join(www, 'index.html'), 'utf8');
html = html.replace('<script src="vendor/three.min.js"></script>', '<script src="reklam-kimlikleri.js"></script>\n<script src="vendor/three.min.js"></script>');
if (!html.includes('reklam-kimlikleri.js')) throw new Error('index.html içinde three.min.js satırı bulunamadı');
fs.writeFileSync(path.join(www, 'index.html'), html);
console.log('www hazır', Object.keys(kimlik).length ? '(gerçek reklam kimlikleri)' : '(test reklam kimlikleri)');
