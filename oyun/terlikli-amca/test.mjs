// Terlikli Amca otomatik testleri: node oyun/terlikli-amca/test.mjs
import { createRequire } from 'module';
import path from 'path';
import { fileURLToPath } from 'url';
const require = createRequire(import.meta.url);
const { chromium } = require('playwright');

const here = path.dirname(fileURLToPath(import.meta.url));
const url = 'file://' + path.join(here, 'index.html');
const FOOT = 0.12;

let failed = 0, sira = 0;
const results = [];
async function test(name, fn) {
  if (process.env.ONLY && !name.includes(process.env.ONLY)) return;
  if (process.env.PARCA) { const [i, n] = process.env.PARCA.split('/').map(Number); if (sira++ % n !== i) return; }   // PARCA=0/4 … 3/4: takımı böl, yan yana koş
  const browser = await chromium.launch({ args: ['--use-gl=angle', '--use-angle=swiftshader', '--enable-unsafe-swiftshader'] });
  const ctx = await browser.newContext({ viewport: { width: 390, height: 844 }, hasTouch: true });
  const page = await ctx.newPage();
  const errors = [];
  page.on('pageerror', e => errors.push(e.message));
  try {
    await page.goto(url);
    await page.waitForFunction(() => !!window.__game, null, { timeout: 5000 });
    await fn(page);
    if (errors.length) throw new Error('Sayfa hatası: ' + errors.join(' | '));
    results.push('PASS ' + name);
  } catch (e) {
    failed++;
    results.push('FAIL ' + name + ' :: ' + e.message);
  } finally {
    await browser.close();
  }
}
function assert(c, m) { if (!c) throw new Error(m); }

const G = (page, expr, ...a) => page.evaluate(([expr, a]) => {
  const g = window.__game;
  return new Function('g', 'a', 'return (' + expr + ')')(g, a);
}, [expr, a]);

// Güvenli inişi hesaplayıp bir adım atar.
async function safeStep(page) {
  const s = await G(page, 'g.state()');
  const hz = await G(page, 'g.hazards()');
  const ok = r => {
    const x = s.front + r;
    return hz.every(h => x + FOOT + 0.05 <= h.x || x - FOOT - 0.05 >= h.x + h.w);
  };
  let best = null;
  for (let r = 0.55; r <= 1.25; r += 0.01) if (ok(r)) { best = r; break; }
  if (best === null) for (let r = 0.54; r >= 0.12; r -= 0.01) if (ok(r)) { best = r; break; }
  assert(best !== null, 'güvenli iniş yok, front=' + s.front);
  const t = (best - 0.10) / s.speed;
  await G(page, 'g.press()');
  await G(page, 'g.tick(a[0])', t);
  await G(page, 'g.release()');
  await G(page, 'g.tick(0.3)');
}

// Aynı güvenli oyuncu, tek çağrıda sayfanın içinde: uzun yürüyüşler hızlı koşar.
async function yuru(page, hedef, enCok = 300) {
  const s = await G(page, `(() => {
    const F = 0.12;
    for (let i = 0; i < a[1]; i++) {
      const s = g.state(); if (s.mode !== 'play' || s.dist >= a[0]) return s;
      const hz = g.hazards(), ok = r => { const x = s.front + r; return hz.every(h => x + F + 0.05 <= h.x || x - F - 0.05 >= h.x + h.w); };
      let best = null;
      for (let r = 0.55; r <= 1.25; r += 0.01) if (ok(r)) { best = r; break; }
      if (best === null) for (let r = 0.54; r >= 0.12; r -= 0.01) if (ok(r)) { best = r; break; }
      if (best === null) return Object.assign(s, { mode: 'çıkmaz' });
      g.press(); g.tick((best - 0.10) / s.speed); g.release(); g.tick(0.3);
    }
    return g.state();
  })()`, hedef, enCok);
  assert(s.mode === 'play' && s.dist >= hedef, hedef + " m'ye varamadı: " + s.mode + ' ' + s.reason + ' @' + s.dist);
}

async function startPlay(page, seed = 7) {
  await G(page, 'g.manual(true)');
  await G(page, 'g.reset(a[0])', seed);
  const s = await G(page, 'g.state()');
  assert(s.mode === 'play', 'reset sonrası mod play olmalı, ' + s.mode);
}

await test('bacaklar adımda yer değiştirmez, yerdeki ayak kaymaz', async page => {
  await G(page, 'g.manual(true, true)');
  await G(page, 'g.reset(a[0])', 7);
  const FR = 1 / 60;
  let prev = null, maxJump = 0, maxSlide = 0, info = '';
  const frame = async () => {
    const r = await G(page, '(g.tick(a[0]), g.draw(a[0]), { legs: g.legs3d(), st: g.state(), p: g.pose() })', FR);
    if (r.st.mode !== 'play') return r;
    const L = r.legs;
    if (prev) for (let i = 0; i < 2; i++) {
      const j = Math.hypot(L[i].x - prev[i].x, L[i].y - prev[i].y, L[i].z - prev[i].z);
      if (j > maxJump) { maxJump = j; info = 'bacak ' + i + ' @' + r.st.front.toFixed(2); }
    }
    // yerdeki ayaklar: öndeki her zaman; adım yoksa ikisi de
    const planted = r.p.holding || r.p.landing ? [r.p.frontIdx] : [0, 1];
    for (const i of planted) {
      // i. fiziksel bacağın çizilen ayağı, oyundaki yerinde durmalı
      const d = Math.hypot(L[i].x - r.p.feet[i], L[i].y - 0.07);
      maxSlide = Math.max(maxSlide, d);
    }
    prev = L;
    return r;
  };
  for (let k = 0; k < 10; k++) await frame();
  for (let st = 0; st < 6; st++) {
    const s = await G(page, 'g.state()');
    const hz = await G(page, 'g.hazards()');
    let best = null;
    for (let r = st % 2 ? 1.15 : 0.5; r <= 1.3; r += 0.01) { const x = s.front + r; if (hz.every(h => x + FOOT + 0.05 <= h.x || x - FOOT - 0.05 >= h.x + h.w)) { best = r; break; } }
    assert(best !== null, 'güvenli iniş yok');
    await G(page, 'g.press()');
    let r;
    do { r = await frame(); } while (r.st.reach < best);
    await G(page, 'g.release()');
    for (let k = 0; k < 40; k++) r = await frame();
    assert(r.st.mode === 'play', 'düştü: ' + r.st.reason);
  }
  assert(maxJump < 0.4, 'bacak ışınlandı: ' + maxJump.toFixed(3) + ' m (' + info + ')');
  assert(maxSlide < 0.015, 'yerdeki ayak kaydı: ' + maxSlide.toFixed(3) + ' m');
});

await test('menüde başlar, dokununca oyun başlar', async page => {
  let s = await G(page, 'g.state()');
  assert(s.mode === 'menu', 'ilk mod menu olmalı: ' + s.mode);
  await page.touchscreen.tap(195, 500);
  s = await G(page, 'g.state()');
  assert(s.mode === 'play', 'dokununca play olmalı: ' + s.mode);
});

await test('otomatik oyuncu 60 m düşmeden gider', async page => {
  await startPlay(page, 7);
  // sahnedeki geometri sayısı sabit kalmalı (yıkılan nesne sahnede kalmaz); GPU sayısı paylaşımlı model önbelleği
  // (esnaf/engel türleri ilk göründükçe) kadar artabilir, ama sınırlı kalmalı
  const say = async () => { await G(page, 'g.draw(1/60)'); return [(await G(page, 'g.r3().dbgGeos().length')), (await G(page, 'g.glInfo()')).geo]; };
  await yuru(page, 20); const geo20 = await say();
  for (const m of [30, 40, 50]) { await yuru(page, m); await G(page, 'g.draw(1/60)'); }
  await yuru(page, 60); const geo60 = await say();
  assert(geo60[0] - geo20[0] < 40, 'sahnede geometri birikiyor: 20 m ' + geo20[0] + ' → 60 m ' + geo60[0]);
  assert(geo60[1] - geo20[1] < 150, 'GPU geometri sızıntısı: 20 m ' + geo20[1] + ' → 60 m ' + geo60[1]);
});

await test('farklı tohumlarda da çözülebilir (5×40 m)', async page => {
  for (const seed of [1, 2, 3, 99, 12345]) {
    await startPlay(page, seed);
    await yuru(page, 40);
  }
});

await test('tehlikeye basınca düşer', async page => {
  await startPlay(page, 7);
  // ilk tehlikeye kadar güvenli yürü, sonra tam ortasına bas
  for (let i = 0; i < 50; i++) {
    const s = await G(page, 'g.state()');
    const hz = (await G(page, 'g.hazards()')).filter(h => h.x > s.front);
    const h = hz[0];
    const r = h.x + h.w / 2 - s.front;
    if (r >= 0.3 && r <= 1.2) {
      await G(page, 'g.press()');
      await G(page, 'g.tick(a[0])', (r - 0.10) / s.speed);
      await G(page, 'g.release()');
      await G(page, 'g.tick(0.3)');
      const s2 = await G(page, 'g.state()');
      assert(s2.mode === 'fall' || s2.mode === 'over', 'düşmedi: ' + s2.mode);
      assert(s2.reason === h.type, 'sebep ' + h.type + ' olmalı: ' + s2.reason);
      return;
    }
    await safeStep(page);
  }
  throw new Error('test edilecek tehlike bulunamadı');
});

await test('yeni engeller (ıslak zemin, top, güvercin) düşürür; ileri mesafede çıkarlar', async page => {
  for (const type of ['islak', 'top', 'guvercin']) {
    await startPlay(page, 7);
    await G(page, 'g.jump(160)');
    const s = await G(page, 'g.state()');
    await G(page, 'g.setHazards([{ x: a[0], w: 0.5, type: a[1] }])', s.front + 0.55, type);
    const r = 0.8 - 0.1;
    await G(page, 'g.press()');
    await G(page, 'g.tick(a[0])', (r - 0.10) / s.speed);
    await G(page, 'g.release()');
    for (let k = 0; k < 30; k++) { await G(page, 'g.tick(1/60)'); await G(page, 'g.draw(1/60)'); }
    const s2 = await G(page, 'g.state()');
    assert(s2.mode === 'fall' || s2.mode === 'over', type + ': düşmedi ' + s2.mode);
    assert(s2.reason === type, 'sebep ' + type + ' olmalı: ' + s2.reason);
  }
  // 60 m sonrası üretilen engeller arasında yeni türler de var
  await startPlay(page, 3);
  await G(page, 'g.jump(80)');
  const types = new Set((await G(page, 'g.hazards()')).map(h => h.type));
  for (let k = 0; k < 6; k++) { await G(page, 'g.jump(a[0])', 90 + k * 25); for (const h of await G(page, 'g.hazards()')) types.add(h.type); }
  for (const t of ['islak', 'top', 'guvercin']) assert(types.has(t), t + ' hiç çıkmadı: ' + [...types]);
});

await test('reklam izle, devam et: düştüğü yerden sürer, oyun başına bir kez', async page => {
  await startPlay(page, 7);
  for (let i = 0; i < 40 && (await G(page, 'g.state()')).dist < 8; i++) await safeStep(page);
  const d0 = (await G(page, 'g.state()')).dist;
  const simit0 = (await G(page, 'g.kayit()')).simit;
  await G(page, 'g.press()'); await G(page, 'g.tick(3)');
  for (let k = 0; k < 4; k++) { await G(page, 'g.tick(1)'); await G(page, 'g.draw(1/60)'); }
  let dv = await G(page, 'g.devam()');
  assert(dv.mode === 'over' && dv.var && dv.kutu, 'devam düğmesi yok: ' + JSON.stringify(dv));
  const simit1 = (await G(page, 'g.kayit()')).simit;
  await page.touchscreen.tap(dv.kutu.x + dv.kutu.w / 2, dv.kutu.y + dv.kutu.h / 2);
  assert((await G(page, 'g.devam()')).reklam, 'reklam açılmadı');
  for (let k = 0; k < 30; k++) await G(page, 'g.tick(0.1)');
  const s = await G(page, 'g.state()');
  assert(s.mode === 'play', 'devam etmedi: ' + s.mode);
  assert(Math.abs(s.dist - d0) < 1.5, 'yer değişti: ' + d0 + ' → ' + s.dist);
  await G(page, 'g.press()'); await G(page, 'g.tick(3)');
  for (let k = 0; k < 4; k++) { await G(page, 'g.tick(1)'); await G(page, 'g.draw(1/60)'); }
  dv = await G(page, 'g.devam()');
  assert(dv.mode === 'over' && !dv.var && !dv.kutu, 'ikinci kez devam olmamalı');
  const simit2 = (await G(page, 'g.kayit()')).simit;
  assert(simit2 === simit1 && simit1 >= simit0, 'simit iki kez eklendi: ' + [simit0, simit1, simit2]);
});

await test('çok uzun tutunca split', async page => {
  await startPlay(page, 7);
  await G(page, 'g.press()');
  await G(page, 'g.tick(3)');
  const s = await G(page, 'g.state()');
  assert(s.mode === 'fall' || s.mode === 'over', 'düşmedi: ' + s.mode);
  assert(s.reason === 'split', 'sebep split olmalı: ' + s.reason);
});

await test('düşünce over moduna geçer, en iyi skor kalıcı', async page => {
  await startPlay(page, 7);
  for (let i = 0; i < 12; i++) await safeStep(page);
  const d = (await G(page, 'g.state()')).dist;
  assert(d > 3, 'ilerlemedi');
  await G(page, 'g.press()');
  await G(page, 'g.tick(3)');
  await G(page, 'g.tick(3)');
  let s = await G(page, 'g.state()');
  assert(s.mode === 'over', 'over olmalı: ' + s.mode);
  assert(s.best >= d, 'best güncellenmeli');
  await page.reload();
  await page.waitForFunction(() => !!window.__game, null, { timeout: 5000 });
  s = await G(page, 'g.state()');
  assert(s.best >= d, 'best yeniden yüklemede korunmalı: ' + s.best);
});

await test('pointercancel bırakma sayılır', async page => {
  await startPlay(page, 7);
  await page.evaluate(() => {
    const c = document.querySelector('canvas');
    c.dispatchEvent(new PointerEvent('pointerdown', { pointerId: 1, bubbles: true, isPrimary: true }));
  });
  assert((await G(page, 'g.state()')).holding, 'basınca holding olmalı');
  await G(page, 'g.tick(0.2)');
  await page.evaluate(() => {
    window.dispatchEvent(new PointerEvent('pointercancel', { pointerId: 1, bubbles: true }));
  });
  await G(page, 'g.tick(0.3)');
  assert(!(await G(page, 'g.state()')).holding, 'cancel sonrası holding false olmalı');
});

await test('ikinci parmak yok sayılır', async page => {
  await startPlay(page, 7);
  await page.evaluate(() => {
    const c = document.querySelector('canvas');
    c.dispatchEvent(new PointerEvent('pointerdown', { pointerId: 1, bubbles: true, isPrimary: true }));
    c.dispatchEvent(new PointerEvent('pointerdown', { pointerId: 2, bubbles: true, isPrimary: false }));
    window.dispatchEvent(new PointerEvent('pointerup', { pointerId: 2, bubbles: true }));
  });
  assert((await G(page, 'g.state()')).holding, 'ikinci parmağın kalkması bırakma sayılmamalı');
});

await test('arka plana atılınca duraklar ve parmak kalkmış sayılır', async page => {
  await startPlay(page, 7);
  await G(page, 'g.press()');
  await G(page, 'g.tick(0.2)');
  await page.evaluate(() => {
    Object.defineProperty(document, 'hidden', { value: true, configurable: true });
    document.dispatchEvent(new Event('visibilitychange'));
  });
  const s = await G(page, 'g.state()');
  assert(!s.holding, 'holding false olmalı');
  assert(s.paused, 'duraklamalı');
  assert(s.mode === 'play', 'düşmemeli: ' + s.mode);
});

await test('dükkânlar sokak boyunca çıkar ve esnaf selam verir', async page => {
  await startPlay(page, 7);
  const shops = await G(page, 'g.shops()');
  assert(shops.length >= 2, 'en az 2 dükkân olmalı: ' + shops.length);
  const types = new Set(shops.map(s => s.type));
  assert([...types].every(t => ['bakkal', 'manav', 'kahve', 'simit', 'berber'].includes(t)), 'bilinmeyen tür');
  const first = shops[0];
  for (let i = 0; i < 80; i++) {
    const s = await G(page, 'g.state()');
    if (s.front > first.x + first.w + 1) break;
    await safeStep(page);
  }
  const after = (await G(page, 'g.shops()')).find(x => x.x === first.x);
  assert(after.greeted, 'esnaf önünden geçerken selam vermeli');
});

await test('esnaf selam verince amca sevinir ve cevap verir', async page => {
  await startPlay(page, 7);
  const first = (await G(page, 'g.shops()'))[0];
  let joy = 0, said = null;
  for (let i = 0; i < 80 && !said; i++) {
    const s = await G(page, 'g.state()');
    if (s.mode !== 'play' || s.front > first.x + first.w + 3) break;
    await safeStep(page);
    for (let k = 0; k < 8 && !said; k++) { await G(page, 'g.tick(0.1)'); const t = await G(page, 'g.state()'); joy = Math.max(joy, t.joy); said = said || t.joySay; }
  }
  assert(joy > 0.5, 'selamdan sonra sevinç olmalı: ' + joy);
  assert(typeof said === 'string' && said.length > 2, 'amca cevap vermeli: ' + said);
  await G(page, 'g.tick(3)');
  const t = await G(page, 'g.state()');
  if (t.mode === 'play') assert(t.joy === 0 && !t.joySay, 'sevinç birkaç saniyede biter');
});

await test('simit: üstüne basınca toplanır, bitişte cüzdana eklenir', async page => {
  await startPlay(page, 77);
  const r = await G(page, `(() => {
    const hazAt = x => g.hazards().find(h => Math.min(x + 0.12, h.x + h.w) - Math.max(x - 0.12, h.x) > 0.04);
    for (let i = 0; i < 40 && g.state().mode === 'play' && g.runSimit() < 2; i++) { const s = g.state();
      const c = g.coins().find(c => !c.got && c.x > s.front + 0.3 && c.x < s.front + 1.0 && !hazAt(c.x));
      let d = c ? c.x - s.front : 0.8; if (!c) while (d > 0.25 && (hazAt(s.front + d) || hazAt(s.front + d + 0.06) || hazAt(s.front + d - 0.06))) d -= 0.02;
      g.press(); let n = 0; while (g.state().holding && g.state().reach < d && n++ < 400) g.tick(1/120); g.release(); g.tick(0.5); }
    return { run: g.runSimit(), coins: g.coins().length, mode: g.state().mode };
  })()`);
  assert(r.coins > 0, 'yolda simit olmalı');
  assert(r.run >= 1, 'simit toplanmalı: ' + JSON.stringify(r));
  const once = (await G(page, 'g.kayit()')).simit;
  await G(page, 'g.press()'); await G(page, 'g.tick(2.5)'); await G(page, 'g.tick(3)');
  const st = await G(page, 'g.state()'); assert(st.mode === 'over', 'düşmeli: ' + st.mode);
  const sonra = (await G(page, 'g.kayit()')).simit;
  assert(sonra >= once + r.run, 'cüzdana eklenmeli: ' + once + ' → ' + sonra);
  const kalici = await page.evaluate(() => JSON.parse(localStorage.getItem('terlikliAmca.kayit')).simit);
  assert(kalici === sonra, 'kayıt kalıcı olmalı');
});

await test('teyze: 8 m sonra gelir, beklersen yakalar, tempolu yürüyen kaçar', async page => {
  await startPlay(page, 7);
  await G(page, 'g.tick(20)');
  let s = await G(page, 'g.state()'); assert(s.mode === 'play' && !(await G(page, 'g.teyze()')), 'ilk 8 m baskı yok');
  await yuru(page, 30);
  const t = await G(page, 'g.teyze()'); assert(t && t.ara > 3, 'tempolu yürüyünce teyze uzakta kalmalı: ' + JSON.stringify(t));
  await G(page, 'g.tick(1)'); const t2 = await G(page, 'g.teyze()'); assert(t2.ara < t.ara - 0.2, 'bekleyince yaklaşmalı');
  await G(page, 'g.tick(14)'); s = await G(page, 'g.state()');
  assert(s.reason === 'teyze' && s.mode !== 'play', 'bekleyeni yakalamalı: ' + s.mode + ' ' + s.reason);
  await G(page, 'g.draw(1/60)'); assert((await G(page, 'g.gl()')).ok, 'çizim hatası');
});

await test('tam isabet: ortaya basınca kombo ve simit, ıskalayınca kombo sıfırlanır', async page => {
  await startPlay(page, 7);
  const r = await G(page, `(() => {
    g.setHazards([]); const out = [];
    const adim = (kay) => { const s = g.state(), d = 0.6; g.hedefEkle(s.front + d + kay); g.press(); while (g.state().reach < d) g.tick(1/120); g.release(); g.tick(0.5); out.push([g.kombo(), g.runSimit()]); };
    adim(0); adim(0.03); adim(0); adim(-0.2); return out; })()`);
  assert(JSON.stringify(r) === '[[1,1],[2,3],[3,6],[0,6]]', 'kombo/simit: ' + JSON.stringify(r));
});

await test('çabuk zorlaşır: 50 m\'de belirgin, 100 m\'de büyük ölçüde zor', async page => {
  await startPlay(page, 7);
  const r = await G(page, `(() => { const o = []; for (const x of [0, 50, 100, 200]) { let n = 0, L = 0; for (let k = 0; k < 12; k++) { g.reset(100 + k); if (x) g.jump(x); const h = g.hazards(); n += h.length; L += 20; } o.push([+g.state().speed.toFixed(2), +(n / L).toFixed(2)]); } return o; })()`);
  assert(r[1][0] > r[0][0] * 1.3 && r[2][0] > r[0][0] * 1.4, 'hız: ' + JSON.stringify(r));
  assert(r[1][1] > r[0][1] * 1.2 && r[2][1] > r[0][1] * 1.35, 'engel sıklığı: ' + JSON.stringify(r));
});

await test('düşüş: yana savrulur, dokununca atlanır, 1 saniyede yeniden oynanır', async page => {
  await startPlay(page, 7);
  await G(page, 'g.press()'); await G(page, 'g.tick(1.55)'); await G(page, 'g.tick(0.7)'); await G(page, 'g.draw(1/60)');
  const rg = await G(page, 'g.rag()'); assert(Math.abs(rg.yaw) > 0.1, 'yana dönmeli: ' + JSON.stringify(rg));
  await page.touchscreen.tap(195, 420); assert((await G(page, 'g.state()')).mode === 'over', 'dokununca bitiş ekranı');
  await G(page, 'g.tick(0.35)'); await G(page, 'g.draw(1/60)');
  await page.touchscreen.tap(195, 420); assert((await G(page, 'g.state()')).mode === 'play', 'hemen yeniden başlamalı');
  await G(page, 'g.draw(1/60)'); assert((await G(page, 'g.gl()')).ok, 'çizim hatası');
});

await test('ileri zorlukta da çözülebilir: 100 m\'den 160 m\'ye', async page => {
  for (const seed of [4, 8, 15, 16, 23, 42]) {
    await startPlay(page, seed); await G(page, 'g.jump(100)');
    await yuru(page, 160);
  }
});

await test('mesafe ödülleri: 10/50/100/500/1000 m simit verir, ilk kez iki katı', async page => {
  await startPlay(page, 5);
  const r = await G(page, `(() => {
    const out = {};
    g.jump(9.8); g.odulKontrol(); out.ilk = g.runSimit(); out.rozet = g.rozet();
    g.odulKontrol(); out.tekrar = g.runSimit();
    g.jump(49.8); g.odulKontrol(); out.elli = g.runSimit();
    g.jump(499.8); g.odulKontrol(); out.besyuz = g.runSimit();
    g.jump(999.8); g.odulKontrol(); out.bin = g.runSimit(); out.rozet2 = g.rozet();
    g.reset(5); g.jump(9.8); g.odulKontrol(); out.ikinci = g.runSimit();
    return out;
  })()`);
  assert(r.ilk === 4 && r.rozet.join() === '10', '10 m ilk kez +4: ' + JSON.stringify(r));
  assert(r.tekrar === 4, 'aynı oyunda tekrar verilmez');
  assert(r.elli === 14 && r.besyuz === 114 && r.bin === 414, 'ödüller: ' + JSON.stringify(r));
  assert(r.rozet2.join() === '10,50,500,1000', 'rozetler: ' + r.rozet2);
  assert(r.ikinci === 2, 'sonraki oyunda normal ödül: ' + r.ikinci);
  const k = await page.evaluate(() => JSON.parse(localStorage.getItem('terlikliAmca.kayit')).rozet);
  assert(k.length === 4, 'rozetler kalıcı');
});

await test('kostüm: simit yetmezse alınamaz, yeterse alınır ve giyilir', async page => {
  await page.waitForFunction(() => window.__game.kit(), null, { timeout: 30000 });
  await G(page, 'g.manual(true, true)');
  await G(page, 'g.setSimit(20)');
  const W = 390, H = 844;
  assert(await G(page, 'g.tap(a[0], a[1])', 100, H - 190), 'KOSTÜM düğmesi');
  assert(await G(page, 'g.ekran()') === 'kostum', 'kostüm ekranı açılmalı');
  // fes 150 simit: yetmez
  const fesY = await G(page, `(() => { g.tap(70, 356); for (let y = 392; y < 760; y += 4) { g.tap(300, y); if (g.kayit().giy.kasket === 'fes') return y; } return -1; })()`);
  assert(fesY < 0 && (await G(page, 'g.kayit()')).giy.kasket !== 'fes', 'simit yetmeden fes giyilmemeli');
  await G(page, 'g.setSimit(500)');
  const k = await G(page, `(() => { g.tap(70, 356); for (let y = 392; y < 760; y += 4) { g.tap(300, y); if (g.kayit().giy.kasket === 'fes') return g.kayit(); } return g.kayit(); })()`);
  assert(k.giy.kasket === 'fes' && k.sahip.kasket.includes('fes'), 'fes alınıp giyilmeli: ' + JSON.stringify(k.giy));
  assert(k.simit <= 500 - 150, 'fiyat düşülmeli: ' + k.simit);
  await G(page, 'g.draw(1/60)');
});

await test('günlük görevler: 3 görev, ilerler, bitince ödül verir', async page => {
  await page.waitForFunction(() => window.__game.kit(), null, { timeout: 30000 });
  const k = await G(page, 'g.kayit()');
  assert(k.gorev && k.gorev.list.length === 3, '3 görev olmalı');
  assert(new Set(k.gorev.list.map(x => x.t)).size === 3, 'görevler farklı türde olmalı');
  // oyun görevi: başlatınca ilerler
  await page.touchscreen.tap(195, 420);
  const k2 = await G(page, 'g.kayit()');
  const o = k2.gorev.list.find(x => x.t === 'oyun');
  if (o) assert(o.ilerleme >= 1, 'oyna görevi ilerlemeli');
  // adım görevi her inişte ilerler
  await G(page, 'g.manual(true)'); await G(page, 'g.reset(5)');
  const once = await G(page, 'g.kayit()');
  for (let i = 0; i < 3; i++) await safeStep(page);
  const sonra = await G(page, 'g.kayit()');
  const a1 = once.gorev.list.find(x => x.t === 'adim'), a2 = sonra.gorev.list.find(x => x.t === 'adim');
  if (a1) assert(a2.ilerleme > a1.ilerleme || a2.bitti, 'adım görevi ilerlemeli');
});

await test('dükkân önünde düşünce esnaf tepki verir ve bitiş ekranında anılır', async page => {
  await startPlay(page, 7);
  const first = (await G(page, 'g.shops()'))[0];
  for (let i = 0; i < 80; i++) {
    const s = await G(page, 'g.state()');
    if (s.front > first.x + first.w / 2 - 0.5) break;
    await safeStep(page);
  }
  await G(page, 'g.press()');
  await G(page, 'g.tick(3)');
  const sh = (await G(page, 'g.shops()')).find(x => x.x === first.x);
  assert(['shock', 'laugh'].includes(sh.state), 'esnaf şaşırmalı/gülmeli: ' + sh.state);
  await G(page, 'g.tick(3)');
  const s = await G(page, 'g.state()');
  assert(s.mode === 'over', 'over olmalı');
  assert(s.witness && s.witness.length > 3, 'tanık adı olmalı: ' + s.witness);
});

await test('3D modern sahne açılır ve hatasız çizer', async page => {
  await page.waitForTimeout(1500);
  let r = await G(page, 'g.gl()');
  assert(r.ok, '3D açılmadı: ' + r.error);
  await startPlay(page, 7);
  for (let i = 0; i < 6; i++) await safeStep(page);
  await G(page, 'g.manual(false)');
  await page.waitForTimeout(1500);
  r = await G(page, 'g.gl()');
  assert(r.ok, 'oyun sırasında 3D düştü: ' + r.error);
});

await test('kaldırım taşları 15 m sonra da çizilir', async page => {
  await startPlay(page, 7);
  for (let i = 0; i < 80; i++) {
    const s = await G(page, 'g.state()');
    assert(s.mode === 'play', 'düştü: ' + s.reason);
    if (s.dist >= 22) break;
    await safeStep(page);
  }
  await G(page, '(g.tick(0.5), g.draw(1/60))');
  const f = (await G(page, 'g.state()')).front;
  const pts = [];
  for (let k = -1; k <= 3; k++) pts.push(await G(page, 'g.proj(a[0], 0, 0.43)', f + k));
  const png = await page.screenshot();
  const { PNG } = await import('pngjs').catch(() => ({}));
  let tile = 0;
  if (PNG) {
    const im = PNG.sync.read(png);
    for (const [x, y] of pts) { const i = (Math.round(y) * im.width + Math.round(x)) * 4; if (im.data[i] > 150 && im.data[i] >= im.data[i + 2] - 5) tile++; }
  } else {
    // pngjs yoksa tarayıcıda oku
    tile = await page.evaluate(async ([b64, pts]) => {
      const img = new Image(); img.src = 'data:image/png;base64,' + b64; await img.decode();
      const c = document.createElement('canvas'); c.width = img.width; c.height = img.height;
      const x = c.getContext('2d'); x.drawImage(img, 0, 0);
      return pts.filter(([px, py]) => { const d = x.getImageData(Math.round(px), Math.round(py), 1, 1).data; return d[0] > 150 && d[0] >= d[2] - 5; }).length;
    }, [png.toString('base64'), pts]);
  }
  assert(tile >= 3, 'kaldırım taşı görünmüyor (' + tile + '/5 nokta açık taş renginde)');
});

await test('oyun modern 3D stille açılır, düşüşte çizer, font yüklenir', async page => {
  // eski stil seçimi kayıtlı olsa bile tek stil: modern 3D
  await page.evaluate(() => localStorage.setItem('terlikliAmca.stil', 'hamur'));
  await page.reload();
  await page.waitForFunction(() => !!window.__game, null, { timeout: 5000 });
  assert(await G(page, 'g.stil()') === 'modern', 'stil modern olmalı');
  assert(await page.evaluate(() => localStorage.getItem('terlikliAmca.stil')) === null, 'eski stil anahtarı silinmeli');
  const gl = await G(page, 'g.gl()');
  assert(gl.ok, '3D açılmadı: ' + gl.error);
  assert(!(await G(page, 'g.ink()')), 'son işlem (piksel/kontur) kapalı olmalı');
  // Fredoka yerelden yüklenir, Türkçe harfler dahil
  await page.waitForFunction(() => window.__game.fonts().ok, null, { timeout: 8000 });
  const f = await G(page, 'g.fonts()');
  assert(f.check && f.faces.length >= 2 && f.faces.every(x => x === 'loaded'), 'Fredoka yüklenmedi: ' + JSON.stringify(f));
  // menüde sol üstte artık stil düğmesi yok: dokunuş oyunu başlatır
  await page.touchscreen.tap(60, 35);
  assert((await G(page, 'g.state()')).mode === 'play', 'sol üst dokunuş oyunu başlatmalı');
  await G(page, 'g.manual(true)'); await G(page, 'g.reset(5)');
  await G(page, 'g.tick(0.2)'); await G(page, 'g.draw(1/60)');
  // amca ekranda: kalçası görünür alanda ve çevresi gökyüzü/zeminden farklı (kahverengi-gri kumaş pantolon)
  const hip = (await G(page, 'g.pose()')).hip;
  const [hx, hy] = await G(page, 'g.proj(a[0], a[1], 0)', hip.x, hip.y);
  assert(hx > 20 && hx < 370 && hy > 60 && hy < 780, 'amca ekran dışında: ' + hx + ',' + hy);
  const png = await page.screenshot();
  const navy = await page.evaluate(async ([b64, hx, hy]) => {
    const img = new Image(); img.src = 'data:image/png;base64,' + b64; await img.decode();
    const c = document.createElement('canvas'); c.width = img.width; c.height = img.height;
    const x = c.getContext('2d'); x.drawImage(img, 0, 0);
    const d = x.getImageData(Math.max(0, Math.round(hx - 70)), Math.max(0, Math.round(hy - 40)), 140, 200).data;
    let n = 0; for (let i = 0; i < d.length; i += 4) if (d[i] > 40 && d[i] < 125 && d[i] >= d[i + 1] && d[i + 1] >= d[i + 2] && d[i] - d[i + 2] >= 10 && d[i] - d[i + 2] <= 50) n++;
    return n;
  }, [png.toString('base64'), hx, hy]);
  assert(navy > 300, 'amcanın pantolonu görünmüyor (' + navy + ' pantolon pikseli)');
  // split → düşüş: efekt yazısı + bağırma balonu çizilir
  await G(page, 'g.press()'); await G(page, 'g.tick(1.6)');
  await G(page, 'g.draw(1/60)');
  assert((await G(page, 'g.state()')).mode === 'fall', 'düşmeliydi');
  const sfx = await G(page, 'g.sfx()');
  assert(sfx && sfx.text === 'CIRRT!', 'efekt yazısı olmalı: ' + JSON.stringify(sfx));
  assert((await G(page, 'g.gl()')).ok, 'düşüşte çizim hatası');
  // düşük kalite: çizim sürer
  await G(page, 'g.setLow()'); await G(page, 'g.tick(2)'); await G(page, 'g.draw(1/60)');
  assert((await G(page, 'g.state()')).mode === 'over', 'over olmalı');
  assert((await G(page, 'g.gl()')).ok, 'düşük kalitede çizim hatası');
  // oyun sonu paneli: dokunup bırakınca yeni oyun
  await G(page, 'g.tick(1)'); await G(page, 'g.draw(1/60)');
  await page.touchscreen.tap(195, 420);
  assert((await G(page, 'g.state()')).mode === 'play', 'oyun sonunda dokununca yeni oyun başlamalı');
});

await test('denge: büyük adımdan hemen sonra acele adım düşürür, beklersen toparlar', async page => {
  // acele: büyük adım, inişin hemen ardından yeni adım
  const bigStep = async () => {
    await startPlay(page, 11);
    await G(page, 'g.press()');
    for (let n = 0; n < 400 && (await G(page, 'g.state()')).reach < 1.3; n++) await G(page, 'g.tick(1/60)');
    await G(page, 'g.release()');
  };
  await bigStep();
  await G(page, 'g.tick(0.12)');
  let s = await G(page, 'g.state()');
  assert(s.mode === 'play' && Math.abs(s.bal.a) + Math.abs(s.bal.v) > 0.05, 'büyük adım dengeyi sarsmalı: ' + JSON.stringify(s.bal));
  // sallanırken kollar havaya kalkar (eller omuzdan yukarıda)
  let up = false;
  for (let i = 0; i < 30 && !up; i++) {
    await G(page, 'g.tick(1/60)'); await G(page, 'g.draw(1/60)');
    const p = await G(page, 'g.pose()');
    if (p.wobble > 0.15 && Math.max(p.handF.y, p.handB.y) > p.shoulder.y) up = true;
  }
  assert(up, 'büyük adımda sallanırken eller omuzdan yukarı kalkmalı');
  await G(page, 'g.press()'); await G(page, 'g.tick(0.25)'); await G(page, 'g.release()'); await G(page, 'g.tick(1.5)');
  s = await G(page, 'g.state()');
  assert(s.mode !== 'play' && s.reason === 'denge', 'acele adım dengeyi kaybettirmeli: ' + s.mode + ' ' + s.reason);
  // sabırlı: aynı büyük adım, sonra 0.6 sn bekle → düşmez
  await bigStep();
  await G(page, 'g.tick(0.6)');
  s = await G(page, 'g.state()');
  assert(s.mode === 'play' && Math.abs(s.bal.a) < 0.1, 'beklemek dengeyi toplamalı: ' + JSON.stringify(s));
});

await test('Kenney modelleri yüklenir, amca ve tehlikeler modelle çizilir', async page => {
  await page.waitForFunction(() => window.__game.kit(), null, { timeout: 20000 });
  await startPlay(page, 3);
  for (let i = 0; i < 4; i++) await safeStep(page);
  await G(page, 'g.draw(1/60)');
  const hz = await G(page, 'g.dbgHaz()');
  assert(hz && hz.length > 0, 'tehlike nesnesi yok');
  assert((await G(page, 'g.gl()')).ok, 'modellerle çizim hatası');
});

await test('erken dokunuş kaybolmaz: ayak inerken basılan adım inince başlar', async page => {
  for (const ms of [20, 50, 80, 95]) {
    await startPlay(page, 5);
    const r = await G(page, `(() => { g.setHazards([]); g.press(); g.tick(.3); g.release(); g.tick(a[0] / 1000); g.press(); g.tick(.3); return g.state(); })()`, ms);
    assert(r.holding && Math.abs(r.reach - (0.1 + r.speed * 0.3)) < 0.03, ms + ' ms: ' + r.holding + ' ' + r.reach);
  }
  await startPlay(page, 5);   // inmeden bırakılan kısa dokunuş da küçük bir adım olur
  const k = await G(page, `(() => { g.setHazards([]); g.press(); g.tick(.3); g.release(); g.tick(.02); g.press(); g.tick(.06); g.release(); const x = g.state().front; g.tick(.4); return [x, g.state().front, g.state().holding]; })()`);
  assert(k[1] - k[0] > 0.5 && !k[2], 'kısa dokunuş: ' + k);
});

await test('bacak sınırda bir an titrer, bırakınca düşmez', async page => {
  await startPlay(page, 5);
  const s = await G(page, `(() => { g.setHazards([]); g.press(); while (g.state().reach < 1.399) g.tick(1/120); g.tick(.3); const ara = g.state().mode; g.release(); g.tick(1); return [ara, g.state().mode]; })()`);
  assert(s.join() === 'play,play', 'pay yok: ' + s);
});

await test('duraklatma düğmesi, menüye dönüş ve geri tuşu', async page => {
  await startPlay(page, 5); await G(page, 'g.setSimit(10)');
  const orta = b => [b.x + b.w / 2, b.y + b.h / 2];
  await G(page, 'g.draw(1/60)'); await page.touchscreen.tap(...orta(await G(page, 'g.durBtn()')));
  let s = await G(page, 'g.state()'); assert(s.paused && !s.holding, 'duraklamalı');
  await page.touchscreen.tap(...orta(await G(page, 'g.durDevam()'))); assert(!(await G(page, 'g.state()')).paused, 'devam etmeli');
  await yuru(page, 12); const run = await G(page, 'g.runSimit()'); assert(run > 0, 'simit toplanmalı');
  await G(page, 'g.geri()'); assert((await G(page, 'g.state()')).paused, 'geri tuşu duraklatmalı');
  await page.touchscreen.tap(...orta(await G(page, 'g.durMenu()')));
  s = await G(page, 'g.state()'); assert(s.mode === 'menu' && s.best >= 12, 'menüye dönmeli, rekor kalmalı: ' + s.mode + ' ' + s.best);
  assert((await G(page, 'g.kayit()')).simit >= 10 + run, 'yarıda bırakılan oyunun simidi yanmamalı');
});

await test('öğretici ilk oyunda çıkar, 15 m sonra biter ve kaydedilir', async page => {
  await startPlay(page, 5);
  assert(/basılı tut/i.test(await G(page, 'g.ders()')), 'ilk cümle');
  await G(page, 'g.setHazards([{ x: 1.0, w: 0.4, type: "banana" }])'); await G(page, 'g.press()'); await G(page, 'g.tick(0.55)');
  assert(/kırmızı/.test(await G(page, 'g.ders()')), 'tehlikede uyarmalı: ' + await G(page, 'g.ders()'));
  await G(page, 'g.draw(1/60)'); assert((await G(page, 'g.gl()')).ok, 'çizim');
  await G(page, 'g.reset(7)'); await yuru(page, 15.2); assert(await G(page, 'g.ders()') === null, 'bitmeli');
  assert((await G(page, 'g.kayit()')).ders === true, 'kaydedilmeli');
});

await test('düşüşte amca kadrajda kalır, yazılar birbirini kapatmaz', async page => {
  await page.waitForFunction(() => window.__game.kit(), null, { timeout: 30000 });
  await G(page, 'g.manual(true, true)');
  for (const t of ['cat', 'crack', 'guvercin']) {
    const r = await G(page, `(() => {
      const F = () => { g.tick(1/30); g.draw(1/30); }; g.reset(9); g.jump(40); for (let i = 0; i < 12; i++) F();
      const x = g.state().front; g.setHazards([{ x: x + .4, w: .6, type: a[0] }]); g.press(); while (g.state().holding && g.state().reach < .7) F(); g.release();
      let ust = 1e9, cak = '', n = 0; while (g.state().mode === 'play' && n++ < 60) F();
      while (g.state().mode === 'fall' && n++ < 200) { F(); const d = g.dolu(); ust = Math.min(ust, d[0].y0);
        for (let i = 0; i < d.length; i++) for (let j = i + 1; j < d.length; j++) if (d[i].x0 < d[j].x1 - 3 && d[i].x1 > d[j].x0 + 3 && d[i].y0 < d[j].y1 - 3 && d[i].y1 > d[j].y0 + 3) cak = i + '-' + j + ' @' + n; }
      return { ust, cak, rag: g.state().mode }; })()`, t);
    assert(r.ust > 0, t + ': baş ekrandan taştı ' + r.ust.toFixed(0));
    assert(!r.cak, t + ': kutular çakıştı ' + r.cak);
  }
});

await test('müzik: duyulur, kırpılmaz', async page => {
  const r = await page.evaluate(async () => { const o = await window.__game.sound.olc(12); return [o.tepe, o.rms]; });
  assert(r[1] > 0.02 && r[0] < 0.95, 'düzey: ' + r);
});

console.log(results.join('\n'));
process.exit(failed ? 1 : 0);
