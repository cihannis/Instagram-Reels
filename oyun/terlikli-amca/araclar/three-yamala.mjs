// GLTFLoader'ın WebP/AVIF test görsellerini (data: URI) çıkarır; artifact incelemesi bunları okuyamıyor.
// WebP her modern tarayıcıda var (destekli say), AVIF kullanmıyoruz (desteksiz say).
import fs from 'fs';
const f = new URL('../vendor/three.min.js', import.meta.url);
let s = fs.readFileSync(f, 'utf8');
const re = /let (\w)=new Image;\1\.src="data:image\/(webp|avif);base64,[A-Za-z0-9+/=]+",\1\.onload=\1\.onerror=function\(\)\{(\w)\(\1\.height===1\)\}/g;
let n = 0;
s = s.replace(re, (m, img, fmt, res) => { n++; return `${res}(${fmt === 'webp' ? '!0' : '!1'})`; });
if (n !== 2) throw new Error('beklenen 2 yama, bulunan ' + n);
fs.writeFileSync(f, s);
console.log('yamalandı:', n);
