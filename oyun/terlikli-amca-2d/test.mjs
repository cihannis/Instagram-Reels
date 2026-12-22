// Çalıştır: node test.mjs   (Playwright + Chromium gerekir)
import { createRequire } from 'module'; import path from 'path'; import { fileURLToPath } from 'url';
const require = createRequire(import.meta.url), Y = require('./yuruyus.js'), DIR = path.dirname(fileURLToPath(import.meta.url));
const { chromium } = require('playwright'); let kotu = 0;
const test = async (ad, f) => { try { await f(); console.log('PASS', ad); } catch (e) { kotu++; console.log('FAIL', ad, '::', e.message); } };
const ol = (k, m) => { if (!k) throw new Error(m); }; const DT = 1 / 120;
const ilerle = (s, sn) => { for (let t = 0; t < sn && !s.dustu; t += DT) Y.adimla(s, DT); };
await test('dokunmazsan amca ayakta durur', () => { const s = Y.yeni(1); ilerle(s, 30); ol(!s.dustu, s.dustu); });
await test('basılı tutup bırakmazsan yüzüstü düşer', () => { const s = Y.yeni(1); Y.bas(s); ilerle(s, 5); ol(s.dustu === 'one', s.dustu); });
await test('makul adım ilerletir, erken basış hatırlanır', () => { const s = Y.yeni(1); Y.bas(s); ilerle(s, .5); Y.birak(s); ilerle(s, .03); Y.bas(s); ilerle(s, .08); ol(s.basili && Y.mesafe(s) > .4, JSON.stringify([s.basili, Y.mesafe(s)])); });
await test('her leke geçilebilir, tekdüze ritim ilerlemez', () => { for (let t = 1; t < 60; t++) { const s = Y.yeni(t); for (let m = 0; m < 200; m += 5) { s.ayak = [m, m + .4]; s.x = m; s.leke.length = 0; s.sonLeke = m; Y.bas(s); } } for (const h of [.2, .35, .5]) { let en = 0; for (let t = 1; t < 30; t++) { const s = Y.yeni(t); for (let n = 0; n < 100 && !s.dustu; n++) { Y.bas(s); ilerle(s, h); Y.birak(s); ilerle(s, .3); } en += Y.mesafe(s) / 29; } ol(en < 25, h + ' sn: ' + en); } });
const b = await chromium.launch(), hatalar = [];
const sayfa = async (w = 390, h = 844) => { const p = await b.newPage({ viewport: { width: w, height: h }, hasTouch: true }); p.on('pageerror', e => hatalar.push(e.message)); await p.goto('file://' + DIR + '/index.html'); await p.waitForTimeout(300); return p; };
const mod = p => p.evaluate(() => window.__oyun.S.mod);
await test('gerçek dokunuş: başla, adım at, düş, yeniden başla', async () => {
  const p = await sayfa(), c = await p.context().newCDPSession(p), T = (t, x = 195, y = 640) => c.send('Input.dispatchTouchEvent', { type: t, touchPoints: t === 'touchEnd' ? [] : [{ x, y }] });
  await T('touchStart'); await T('touchEnd'); ol(await mod(p) === 'oyun', 'başlamadı');
  await p.waitForTimeout(300); await T('touchStart'); await p.waitForTimeout(450); await T('touchEnd'); await p.waitForTimeout(250); ol(await p.evaluate(() => window.__oyun.S.y.adim) === 1, 'adım atılmadı');
  await T('touchStart'); await p.waitForFunction(() => window.__oyun.S.mod === 'son', null, { timeout: 9000 }); await T('touchEnd'); await p.waitForTimeout(400); await T('touchStart'); await T('touchEnd'); ol(await mod(p) === 'oyun', 'yeniden başlamadı');
  await p.evaluate(() => window.__oyun.geri()); ol(await p.evaluate(() => window.__oyun.S.dur), 'duraklamadı'); await p.evaluate(() => window.__oyun.geri()); ol(await mod(p) === 'menu', 'menüye dönmedi'); await p.close();
});
await test('oyalanınca terlik gelir; tüm düşüşler ekranda biter', async () => {
  const p = await sayfa(); const r = await p.evaluate(() => { const o = window.__oyun, F = n => { for (let i = 0; i < n; i++) { o.adim(1 / 60); o.ciz(); } }, c = []; o.elle(); o.basla(3); F(20); for (let i = 0; i < 4; i++) { o.Y.bas(o.S.y); F(30); o.Y.birak(o.S.y); F(20); } F(360); c.push(o.S.neden);
    for (const n of ['one', 'arka', 'ayrildi', 'leke', 'terlik']) { o.basla(4); F(20); o.Y.bas(o.S.y); F(20); o.dustu(n); F(170); const k = o.S.rag.p.bas; c.push([n, o.S.mod, k.y > 0 && k.y < 1.5, Math.abs(k.x - o.S.kam) < 2]); } return c; });
  ol(r[0] === 'terlik', 'terlik gelmedi: ' + r[0]); for (const x of r.slice(1)) ol(x[1] === 'son' && x[2] && x[3], JSON.stringify(x)); await p.close();
});
await test('kare süresi (4 kat yavaş işlemci)', async () => { const p = await sayfa(), c = await p.context().newCDPSession(p); await c.send('Emulation.setCPUThrottlingRate', { rate: 4 }); const ms = await p.evaluate(() => { const o = window.__oyun; o.elle(); o.basla(2); for (let i = 0; i < 20; i++) o.ciz(); const t = performance.now(); for (let i = 0; i < 100; i++) { o.adim(1 / 60); o.ciz(); } return (performance.now() - t) / 100; }); console.log('     ', ms.toFixed(1), 'ms/kare'); ol(ms < 12, ms + ' ms'); await p.close(); });
await test('küçük ve geniş ekran açılır, sayfa hatası yok', async () => { for (const [w, h] of [[320, 568], [820, 1180]]) await (await sayfa(w, h)).close(); ol(!hatalar.length, hatalar.join(' | ')); });
await b.close(); process.exit(kotu ? 1 : 0);
