// Kullanım: node render.js spec.json  -> stdout'a PNG kareler (şeffaf arka plan)
// spec: {duration, fps, elements:[...], accent, shade}
const fs = require('fs');
const path = require('path');
const { chromium } = require('playwright');

(async () => {
  const spec = JSON.parse(fs.readFileSync(process.argv[2], 'utf8'));
  const fps = spec.fps || 30;
  const n = Math.max(1, Math.round(spec.duration * fps));
  const here = __dirname;
  const world = fs.readFileSync(path.join(here, '..', '..', 'assets', 'world.json'), 'utf8');
  const html = `<!doctype html><html><head><meta charset="utf-8">
    <link rel="stylesheet" href="file://${path.join(here, 'style.css')}"></head>
    <body><div id="stage"></div>
    <script>window.SPEC=${JSON.stringify(spec)};window.WORLD=${spec.elements.some(e => e.type === 'map') ? world : '[]'};</script>
    <script src="file://${path.join(here, 'engine.js')}"></script></body></html>`;
  const tmp = path.join(here, `.page_${process.pid}.html`);
  fs.writeFileSync(tmp, html);
  const browser = await chromium.launch({ executablePath: process.env.CHROMIUM_PATH || undefined });
  const page = await browser.newPage({ viewport: { width: 1080, height: 1920 }, deviceScaleFactor: 1 });
  page.on('pageerror', e => { process.stderr.write('Sayfa hatası: ' + e.message + '\n'); process.exit(2); });
  await page.goto('file://' + tmp);
  await page.waitForFunction('window.READY === true');
  await page.evaluate('document.fonts.ready');
  const stage = await page.$('#stage');
  for (let i = 0; i < n; i++) {
    await page.evaluate(t => window.renderAt(t), i / fps);
    const buf = await stage.screenshot({ omitBackground: true, type: 'png' });
    if (!process.stdout.write(buf)) await new Promise(r => process.stdout.once('drain', r));
  }
  await browser.close();
  fs.unlinkSync(tmp);
})().catch(e => { process.stderr.write(String(e && e.stack || e) + '\n'); process.exit(1); });
