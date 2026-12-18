// Kullanım: node render.js spec.json  -> stdout'a PNG kareler (şeffaf arka plan)
// spec: {duration, fps, elements:[...], accent, shade, scale}
// Hız: (1) CDP ile hızlı PNG kodlama, (2) sahnede hiçbir şey değişmiyorsa önceki kare yeniden kullanılır.
const fs = require('fs');
const path = require('path');
const { chromium } = require('playwright');

(async () => {
  const spec = JSON.parse(fs.readFileSync(process.argv[2], 'utf8'));
  const fps = spec.fps || 30;
  const n = Math.max(1, Math.round(spec.duration * fps));
  const scale = spec.scale || 1;
  const here = __dirname;
  const world = fs.readFileSync(path.join(here, '..', '..', 'assets', 'world.json'), 'utf8');
  const html = `<!doctype html><html lang="tr"><head><meta charset="utf-8">
    <link rel="stylesheet" href="file://${path.join(here, 'style.css')}"></head>
    <body><div id="stage"></div>
    <script>window.SPEC=${JSON.stringify(spec)};window.WORLD=${spec.elements.some(e => e.type === 'map') ? world : '[]'};</script>
    <script src="file://${path.join(here, 'engine.js')}"></script></body></html>`;
  const tmp = path.join(here, `.page_${process.pid}.html`);
  fs.writeFileSync(tmp, html);
  const browser = await chromium.launch({ executablePath: process.env.CHROMIUM_PATH || undefined });
  // scale>1: süper örnekleme — kareler büyük çizilir, ffmpeg'de lanczos ile küçültülür
  const page = await browser.newPage({ viewport: { width: 1080, height: 1920 }, deviceScaleFactor: scale });
  page.on('pageerror', e => { process.stderr.write('Sayfa hatası: ' + e.message + '\n'); process.exit(2); });
  await page.goto('file://' + tmp);
  await page.waitForFunction('window.READY === true');
  await page.evaluate('document.fonts.ready');
  const cdp = await page.context().newCDPSession(page);
  await cdp.send('Emulation.setDefaultBackgroundColorOverride', { color: { r: 0, g: 0, b: 0, a: 0 } });
  let prevSig = null, prevBuf = null, reused = 0;
  for (let i = 0; i < n; i++) {
    // renderAt durumun imzasını döndürür: tüm stil değerleri aynıysa kare de aynıdır
    const sig = await page.evaluate(t => { window.renderAt(t); return document.getElementById('stage').innerHTML; }, i / fps);
    let buf;
    if (sig === prevSig && prevBuf) { buf = prevBuf; reused++; }
    else {
      const r = await cdp.send('Page.captureScreenshot', {
        format: 'png', optimizeForSpeed: true, captureBeyondViewport: false,
        clip: { x: 0, y: 0, width: 1080, height: 1920, scale: 1 } });
      buf = Buffer.from(r.data, 'base64');
      prevSig = sig; prevBuf = buf;
    }
    if (!process.stdout.write(buf)) await new Promise(r => process.stdout.once('drain', r));
  }
  process.stderr.write(`  grafik: ${n} kare, ${reused} tekrar kullanıldı\n`);
  await browser.close();
  fs.unlinkSync(tmp);
})().catch(e => { process.stderr.write(String(e && e.stack || e) + '\n'); process.exit(1); });
