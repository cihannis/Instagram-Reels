// Yürüyüş fiziği: uzun bacaklı ters sarkaç. Ölçüler metre ve saniye; çizimden bağımsızdır (node'da da çalışır).
// Basınca arkadaki ayak kalkar ve öne savrulur, gövde öndeki ayağın üstünden öne devrilir; bırakınca ayak basar.
(function (kok) {
'use strict';
const G = 5.2, INIS = 0.07;                       // yumuşak yerçekimi (okunaklı tempo), ayağın yere inme süresi
const A = { it: 0.34, w: 2.15, ayir: 1.12, z: 45, t: 0.45, l: 0.75, ek: 0.3, inis0: 0.8, inis1: 0.9, k0: 7, k1: 5, c0: 4.2, c1: 3, bos0: 1.7, bos1: 0.75, en: 0.45 };   // ayarlar: 0 başta, 1 en zorda
const ara = (a, b, z) => a + (b - a) * z;
const AYAK = 0.09, PAY = 0.03;                    // ayağın yarı boyu, lekeye izin verilen örtüşme
const zor = d => 1 - Math.exp(-Math.max(0, d) / A.z);
const bacak = d => 1.3 + A.l * zor(d);           // yürüdükçe bacaklar uzar
const tempo = d => 1 + A.t * zor(d);              // ve zaman hızlanır
function rasgele(a) { return () => { a |= 0; a = a + 0x6D2B79F5 | 0; let t = Math.imul(a ^ a >>> 15, 1 | a); t = t + Math.imul(t ^ t >>> 7, 61 | t) ^ t; return ((t ^ t >>> 14) >>> 0) / 4294967296; }; }
// mürekkep lekeleri: 5 m'den sonra; aralarında her zaman basacak yer kalır
function lekeUret(s, kadar) {
  while (s.sonLeke < kadar) {
    const z = zor(s.sonLeke), en = 0.22 + s.r() * A.en * (0.4 + 0.6 * z);
    s.leke.push({ x: s.sonLeke, en, tohum: Math.floor(s.r() * 1e6), basildi: false });
    s.sonLeke += en + ara(A.bos0, A.bos1, z) + s.r() * ara(2, 0.9, z);
  }
  while (s.leke.length && s.leke[0].x < s.x - 8) s.leke.shift();
}
const lekede = (s, x) => s.leke.find(l => Math.min(x + AYAK, l.x + l.en) - Math.max(x - AYAK, l.x) > PAY) || null;
function yeni(tohum = 1) { const s = { leke: [], sonLeke: 5.5, r: rasgele(tohum), x: 0.18, v: 0, ayak: [0, 0.42], on: 1, L: bacak(0), basili: false, aci: 0, sx: 0, sy: 0, inis: null, adim: 0, dustu: null, bekle: 0, istek: false }; lekeUret(s, 12); return s; }
const omega = s => Math.sqrt(G / s.L);
const ondeki = s => s.ayak[s.on], arkadaki = s => s.ayak[1 - s.on];
const mesafe = s => Math.max(0, ondeki(s) - 0.42);
function bas(s) {
  if (s.dustu || s.basili) return;
  if (s.inis) { s.istek = true; return; }
  const f = ondeki(s), a = Math.max(0, f - s.x);
  s.basili = true; s.istek = false; s.bekle = 0;
  s.aci = Math.asin(Math.max(-0.9, Math.min(0.9, (arkadaki(s) - s.x) / s.L)));
  s.v = Math.max(s.v * A.ek * zor(mesafe(s)), 0) + a * omega(s) * 1.08 + A.it;  // arka ayakla itiş: ayağın üstünden aşacak kadar
}
function birak(s) {
  if (s.inis) { s.istek = false; return; }
  if (!s.basili) return;
  s.basili = false; s.inis = { t: 0, x: s.sx, y: s.sy };
}
const yakala = s => s.x + s.v / omega(s);         // gövdenin durabilmesi için ayağın basması gereken en geri nokta
const guvenli = s => s.basili && s.sx > yakala(s) - 0.1 * s.L && s.sx > ondeki(s) + 0.05 && !lekede(s, s.sx) && s.sx - ondeki(s) < A.ayir * s.L;
function adimla(s, dt0) {
  if (s.dustu) return;
  const dt = dt0 * tempo(mesafe(s)), w2 = G / s.L, f = ondeki(s);
  if (s.basili || s.inis) {
    s.v += w2 * (s.x - f) * dt;
    if (s.basili) {
      s.aci = Math.min(0.8, s.aci + A.w * dt);
      const k = Math.cos(s.aci);
      s.sx = s.x + Math.sin(s.aci) * s.L * 0.96; s.sy = Math.max(0.05, 0.2 * k * s.L * 0.8);
    } else {
      s.inis.t += dt; s.sy = s.inis.y * Math.max(0, 1 - s.inis.t / INIS);
      if (s.inis.t >= INIS) {
        const n = 1 - s.on; s.ayak[n] = s.inis.x; s.inis = null; if (s.ayak[n] > s.ayak[1 - n]) s.on = n;
        s.adim++; if (Math.abs(s.ayak[1] - s.ayak[0]) > A.ayir * s.L) { s.dustu = 'ayrildi'; return; }
        const lk = lekede(s, s.ayak[n]); if (lk) { lk.basildi = true; s.dustu = 'leke'; return; }
        lekeUret(s, ondeki(s) + 12); s.v *= ara(A.inis0, A.inis1, zor(mesafe(s))); s.L += (bacak(mesafe(s)) - s.L) * 0.5;
        if (s.istek) bas(s);
      }
    }
  } else {
    const l = arkadaki(s), m = (l + f) / 2; s.bekle += dt0;
    if (s.x > f) s.v += w2 * (s.x - f) * 1.0 * dt; else if (s.x < l) s.v += w2 * (s.x - l) * dt; else { const z = zor(mesafe(s)); s.v += (-ara(A.k0, A.k1, z) * (s.x - m) - ara(A.c0, A.c1, z) * s.v) * dt; }
  }
  s.x += s.v * dt;
  const f2 = ondeki(s);
  if (s.x - f2 > 0.6 * s.L) s.dustu = 'one'; else if (s.x < arkadaki(s) - 0.5 * s.L) s.dustu = 'arka';
}
const api = { A, G, lekede, AYAK, INIS, zor, bacak, tempo, yeni, omega, ondeki, arkadaki, mesafe, bas, birak, yakala, guvenli, adimla };
if (typeof module !== 'undefined') module.exports = api; else kok.Yuruyus = api;
})(this);
