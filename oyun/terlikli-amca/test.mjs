// Terlikli Amca otomatik testleri: node oyun/terlikli-amca/test.mjs
import { createRequire } from 'module';
import path from 'path';
import { fileURLToPath } from 'url';
const require = createRequire(import.meta.url);
const { chromium } = require('playwright');

const here = path.dirname(fileURLToPath(import.meta.url));
const url = 'file://' + path.join(here, 'index.html');
const FOOT = 0.12;

let failed = 0;
const results = [];
async function test(name, fn) {
  if (process.env.ONLY && !name.includes(process.env.ONLY)) return;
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
  let geo20 = null;
  for (let i = 0; i < 200; i++) {
    const s = await G(page, 'g.state()');
    assert(s.mode === 'play', 'düştü: ' + s.reason + ' @' + s.dist);
    // sokak kurulup yıkılırken geometri sayısı büyümemeli (bellek sızıntısı)
    if (geo20 === null && s.dist >= 20) { await G(page, 'g.draw(1/60)'); geo20 = (await G(page, 'g.glInfo()')).geo; }
    if (s.dist >= 60) {
      await G(page, 'g.draw(1/60)');
      const geo60 = (await G(page, 'g.glInfo()')).geo;
      assert(geo60 - geo20 < 30, 'geometri sızıntısı: 20 m ' + geo20 + ' → 60 m ' + geo60);
      return;
    }
    await safeStep(page);
  }
  throw new Error('60 m\'ye ulaşamadı');
});

await test('farklı tohumlarda da çözülebilir (5×40 m)', async page => {
  for (const seed of [1, 2, 3, 99, 12345]) {
    await startPlay(page, seed);
    for (let i = 0; i < 150; i++) {
      const s = await G(page, 'g.state()');
      assert(s.mode === 'play', 'seed ' + seed + ' düştü: ' + s.reason);
      if (s.dist >= 40) break;
      await safeStep(page);
    }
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
  await G(page, 'g.press()'); await G(page, 'g.tick(1.2)');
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

console.log(results.join('\n'));
process.exit(failed ? 1 : 0);
