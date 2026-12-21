// modeller/*.glb dosyalarını tek bir JS dosyasına (modeller.js) gömer: oyun file:// ve tek istekte açılsın.
// Kullanım: node araclar/modelleri-paketle.mjs
import fs from 'fs'; import path from 'path'; import { fileURLToPath } from 'url';
const kok = path.join(path.dirname(fileURLToPath(import.meta.url)), '..');
const dir = path.join(kok, 'modeller');
const out = {};
for (const f of fs.readdirSync(dir).filter(f => f.endsWith('.glb')).sort()) out[f.replace(/\.glb$/, '')] = fs.readFileSync(path.join(dir, f)).toString('base64');
fs.writeFileSync(path.join(kok, 'modeller.js'), '// Otomatik üretildi: araclar/modelleri-paketle.mjs. Modeller: amca (Blender, özgün) + Kenney (CC0), bkz. modeller/KAYNAK.md\nwindow.MODELLER=' + JSON.stringify(out) + ';\n');
console.log(Object.keys(out).length, 'model', fs.statSync(path.join(kok, 'modeller.js')).size, 'bayt');
