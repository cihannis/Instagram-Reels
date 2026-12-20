// Terlikli Amca — 3D çizgi roman sahnesi (toon gölge + mürekkep kontur son işlemi).
// Oyun mantığı index.html'de; bu dosya yalnızca çizer. Dünya: x = sokak (metre), y = yukarı, z = kameraya doğru.
// Stil kuralları: docs/superpowers/specs/2026-12-20-cizgi-roman-stil-rehberi.md
(function () {
'use strict';

window.Sahne3D = function (opts) {
  const T = window.THREE;
  const { S, keeperX, SHOP_TYPES, canvas } = opts;
  // kontur sınıfları (normal hedefinin alfa kanalına yazılır): 0 ön plan, 1 ön plan yarım tonsuz (yüz, tehlike), 2 orta plan, 3 arka plan
  const FG = 0, FGF = 1, MID = 2, BG = 3;
  let curCls = BG;   // mesh() ile yeni yaratılan nesnelerin sınıfı

  // ---------- Kurulum ----------
  const renderer = new T.WebGLRenderer({ canvas, antialias: true });
  let pixelRatio = Math.min(2, window.devicePixelRatio || 1);
  renderer.setPixelRatio(pixelRatio);
  renderer.shadowMap.enabled = true;
  renderer.shadowMap.type = T.PCFShadowMap;
  renderer.outputColorSpace = T.SRGBColorSpace;
  renderer.toneMapping = T.NoToneMapping;

  const scene = new T.Scene();
  {
    const c = document.createElement('canvas'); c.width = 4; c.height = 256;
    const x = c.getContext('2d'), gr = x.createLinearGradient(0, 0, 0, 256);
    gr.addColorStop(0, '#7cc6ee'); gr.addColorStop(0.6, '#cfeefa'); gr.addColorStop(1, '#fff1cf');
    x.fillStyle = gr; x.fillRect(0, 0, 4, 256);
    const tx = new T.CanvasTexture(c); tx.colorSpace = T.SRGBColorSpace; scene.background = tx;
  }
  const camera = new T.PerspectiveCamera(46, 1, 0.1, 80);
  scene.add(new T.HemisphereLight(0xfff4e0, 0x8a6b4a, 0.95));
  const sun = new T.DirectionalLight(0xffe2b8, 2.3);
  sun.castShadow = true; sun.shadow.mapSize.set(1024, 1024);
  Object.assign(sun.shadow.camera, { left: -5, right: 6, top: 5, bottom: -3, near: 0.5, far: 30 });
  sun.shadow.bias = -0.0006; sun.shadow.radius = 1;   // keskin gölge kenarı
  scene.add(sun, sun.target);
  const rim = new T.DirectionalLight(0xbfe0ff, 0.55); rim.position.set(-4, 3, -4); scene.add(rim);

  // ---------- Toon malzeme ----------
  const seedU = { value: 0 };
  const mats = {};
  // 3 keskin ton: gölge 0.55, orta 0.78, aydınlık 1.0
  const toonGrad = (() => {
    const t = new T.DataTexture(new Uint8Array([140, 140, 140, 255, 199, 199, 199, 255, 255, 255, 255, 255]), 3, 1, T.RGBAFormat);
    t.minFilter = t.magFilter = T.NearestFilter; t.needsUpdate = true; return t;
  })();
  const toon = (color, extra) => new T.MeshToonMaterial(Object.assign({ color, gradientMap: toonGrad }, extra));
  function clay(color) {   // paylaşılan toon malzeme (adı eski; renk başına bir tane)
    return mats[color] || (mats[color] = toon(color));
  }
  const ownClay = color => toon(color);
  const geoCache = {};
  const shared = new WeakSet();   // önbellekteki/ortak geometriler: nesne yıkılınca silinmez
  const G = (key, make) => geoCache[key] || (geoCache[key] = share(make()));
  function share(geo) { shared.add(geo); return geo; }
  function rbox(w, h, d, r, seg = 4) {
    return G(`b${w}|${h}|${d}|${r}|${seg}`, () => {
      const g = new T.BoxGeometry(w, h, d, seg, seg, seg), p = g.attributes.position, v = new T.Vector3(), c = new T.Vector3();
      const hw = w / 2 - r, hh = h / 2 - r, hd = d / 2 - r;
      for (let i = 0; i < p.count; i++) {
        v.fromBufferAttribute(p, i);
        c.set(Math.max(-hw, Math.min(hw, v.x)), Math.max(-hh, Math.min(hh, v.y)), Math.max(-hd, Math.min(hd, v.z)));
        v.sub(c).normalize().multiplyScalar(r).add(c); p.setXYZ(i, v.x, v.y, v.z);
      }
      g.computeVertexNormals(); return g;
    });
  }
  const sph = (r, sx = 1, sy = 1, sz = 1) => G(`s${r}|${sx}|${sy}|${sz}`, () => { const g = new T.SphereGeometry(r, 24, 16); g.scale(sx, sy, sz); return g; });
  const cap = (r, l) => G(`c${r}|${l}`, () => new T.CapsuleGeometry(r, l, 6, 14));
  // her nesne normal geçişinde kendi kontur sınıfını yazar (paylaşılan malzemenin tek uniform'u)
  const clsU = { value: 0 };
  let normMatRef = null, normPass = false;
  function clsHook() { if (normPass) { clsU.value = this.userData.cls; normMatRef.uniformsNeedUpdate = true; } }
  function tag(m, cls = curCls) { m.userData.cls = cls; m.onBeforeRender = clsHook; return m; }
  function mesh(geo, mat, parent, x = 0, y = 0, z = 0, shadow = true) {
    const m = new T.Mesh(geo, typeof mat === 'string' ? clay(mat) : mat);
    m.position.set(x, y, z); m.castShadow = shadow; m.receiveShadow = true;
    tag(m); parent.add(m); return m;
  }
  function textTex(text, bg, fg, w = 512, h = 128) {
    const c = document.createElement('canvas'); c.width = w; c.height = h; const x = c.getContext('2d');
    x.fillStyle = bg; x.fillRect(0, 0, w, h); x.fillStyle = fg;
    let fs = h * 0.62; x.font = `900 ${fs}px system-ui,sans-serif`;
    while (x.measureText(text).width > w * 0.9) { fs *= 0.92; x.font = `900 ${fs}px system-ui,sans-serif`; }
    x.textAlign = 'center'; x.textBaseline = 'middle'; x.fillText(text, w / 2, h / 2 + 4);
    const t = new T.CanvasTexture(c); t.colorSpace = T.SRGBColorSpace; return t;
  }
  function hash(i, s = 0) {
    let a = (i * 7919 + s * 104729 + 13) | 0;
    a = a + 0x6D2B79F5 | 0; let t = Math.imul(a ^ a >>> 15, 1 | a); t = t + Math.imul(t ^ t >>> 7, 61 | t) ^ t;
    return ((t ^ t >>> 14) >>> 0) / 4294967296;
  }
  function disposeGroup(g) { scene.remove(g); g.traverse(o => { if (o.geometry && !shared.has(o.geometry)) o.geometry.dispose(); if (o.material && o.userData.ownTex) { if (o.material.map) o.material.map.dispose(); o.material.dispose(); } }); }

  // ---------- Kaldırım, bordür, yol ----------
  const TILE_N = 36, TILE_ROWS = [0.43, 0, -0.43];
  curCls = MID;
  const tiles = tag(new T.InstancedMesh(rbox(0.48, 0.12, 0.4, 0.035, 3), clay('#ffffff'), TILE_N * 3));
  tiles.receiveShadow = true; scene.add(tiles);
  tiles.frustumCulled = false;   // örnekler kamerayla kayıyor; ilk sınır küresi eskir ve taşlar kaybolur
  const TILE_COLS = ['#dcd3c2', '#d2c8b5', '#e4dccd', '#d6ccb9'].map(c => new T.Color(c));
  let tileBase = null;
  const mtx = new T.Matrix4();
  function updateTiles(camX) {
    const base = Math.floor((camX - 5) / 0.5);
    if (base === tileBase) return; tileBase = base;
    let n = 0;
    for (let i = 0; i < TILE_N; i++) for (let r = 0; r < 3; r++) {
      mtx.makeTranslation((base + i) * 0.5 + (r % 2) * 0.25, -0.06, TILE_ROWS[r]);
      tiles.setMatrixAt(n, mtx);
      tiles.setColorAt(n, TILE_COLS[Math.floor(hash(base + i, r) * 4)]); n++;
    }
    tiles.instanceMatrix.needsUpdate = true; tiles.instanceColor.needsUpdate = true;
  }
  const strip = new T.Group(); scene.add(strip);
  mesh(rbox(30, 0.3, 0.3, 0.08, 3), '#b3b3b3', strip, 0, -0.15, 0.78);
  mesh(new T.BoxGeometry(30, 0.1, 7), '#4d525a', strip, 0, -0.32, 4.4, false);
  mesh(new T.BoxGeometry(30, 0.1, 3), '#cfc5b2', strip, 0, -0.07, -2.1, false);
  mesh(new T.BoxGeometry(30, 0.1, 1.45), '#a99d88', strip, 0, -0.1, 0.05, false);   // taş araları (derz) boşluk olmasın
  const dashes = [];
  for (let i = 0; i < 9; i++) dashes.push(mesh(rbox(1, 0.03, 0.14, 0.015, 2), '#f2f2f2', scene, 0, -0.26, 2.7, false));

  // ---------- Arka evler ----------
  const HOUSE_COLS = ['#f2b880', '#f0d78c', '#a7c4a0', '#f2a7a2', '#cbb9dc', '#e8dcc6'];
  const houseDefs = []; const houseObjs = new Map();
  function houseDef(i) {
    while (houseDefs.length <= i) {
      const k = houseDefs.length, prev = houseDefs[k - 1];
      const x = prev ? prev.x + prev.w + 0.05 : -10;
      houseDefs.push({ i: k, x, w: 2.4 + hash(k, 1) * 1.2, h: 4.4 + hash(k, 2) * 2.4, col: HOUSE_COLS[Math.floor(hash(k, 3) * HOUSE_COLS.length)],
        pitched: hash(k, 4) > 0.45, balcony: hash(k, 5) > 0.4, laundry: hash(k, 6) > 0.6 });
    }
    return houseDefs[i];
  }
  function buildHouse(d) {
    curCls = BG;
    const g = new T.Group(); g.position.set(d.x + d.w / 2, 0, -2.75); scene.add(g);
    mesh(rbox(d.w, d.h, 1.2, 0.12), d.col, g, 0, d.h / 2, 0);
    if (d.pitched) {
      const sh = new T.Shape(); sh.moveTo(-d.w / 2 - 0.15, 0); sh.lineTo(d.w / 2 + 0.15, 0); sh.lineTo(0, 0.85); sh.closePath();
      const geo = new T.ExtrudeGeometry(sh, { depth: 1.35, bevelEnabled: true, bevelSize: 0.05, bevelThickness: 0.05, bevelSegments: 2 });
      geo.translate(0, 0, -0.68);
      mesh(geo, '#b5523b', g, 0, d.h, 0);
    } else mesh(rbox(d.w + 0.2, 0.22, 1.35, 0.08), '#9c8f7a', g, 0, d.h + 0.05, 0);
    const cols = d.w > 3 ? 3 : 2;
    // zemin kat (0–2.6 m) dükkân olabilir; üst katlar 3.1 m'den başlar
    const shopAt = wx => S.shops.some(sh => d.x + d.w / 2 + wx + 0.45 > sh.x - 0.1 && d.x + d.w / 2 + wx - 0.45 < sh.x + sh.w + 0.1);
    for (let f = 0; (f ? 3.1 + (f - 1) * 1.35 : 1.0) < d.h - 0.4; f++) for (let k = 0; k < cols; k++) {
      const wx = (k - (cols - 1) / 2) * d.w / cols, wy = f ? 3.1 + (f - 1) * 1.35 : 1.0;
      if (f === 0 && shopAt(wx)) continue;   // burası dükkânın vitrini
      if (f === 0 && k === 0) {
        mesh(rbox(0.75, 1.7, 0.1, 0.05), '#6b4226', g, wx, 0.85, 0.62);
        mesh(sph(0.04), '#e8c27a', g, wx + 0.25, 0.85, 0.69);
        continue;
      }
      mesh(rbox(0.62, 0.78, 0.1, 0.05), '#fff6e5', g, wx, wy, 0.62, false);
      const lit = hash(d.i * 31 + f * 7 + k, 9) > 0.72;
      mesh(rbox(0.48, 0.62, 0.1, 0.04), lit ? '#ffe08a' : '#4f6f8f', g, wx, wy, 0.66, false);
      if (d.balcony && f > 0 && k === cols - 1) {
        mesh(rbox(1.0, 0.06, 0.4, 0.02), '#8a8a8a', g, wx, wy - 0.42, 0.8);
        for (let b = 0; b < 6; b++) mesh(cap(0.012, 0.28), '#3d3d3d', g, wx - 0.45 + b * 0.18, wy - 0.25, 0.98, false);
        mesh(rbox(1.0, 0.03, 0.03, 0.01), '#3d3d3d', g, wx, wy - 0.08, 0.98, false);
        mesh(sph(0.07), '#c0392b', g, wx - 0.3, wy - 0.3, 0.85); mesh(sph(0.06), '#27ae60', g, wx - 0.15, wy - 0.31, 0.85);
      }
    }
    if (d.laundry) {
      const y = d.h - 1.0;
      mesh(cap(0.008, d.w - 0.3), '#555', g, 0, y, 0.75, false).rotation.z = Math.PI / 2;
      const cl = ['#e63946', '#f1faee', '#457b9d', '#ffb703'];
      for (let k = 0; k < 4; k++) mesh(rbox(0.26, 0.32, 0.03, 0.01), cl[(k + d.i) % 4], g, -d.w / 2 + 0.4 + k * (d.w - 0.8) / 3, y - 0.18, 0.75);
    }
    return g;
  }
  let houseShops = null;
  function updateHouses(camX) {
    if (houseShops !== S.shops) { houseShops = S.shops; for (const [k, g] of houseObjs) { disposeGroup(g); houseObjs.delete(k); } }
    let i = 0;
    while (houseDef(i).x + houseDef(i).w < camX - 9) i++;
    const keep = new Set();
    for (; houseDef(i).x < camX + 11; i++) {
      keep.add(i);
      if (!houseObjs.has(i)) houseObjs.set(i, buildHouse(houseDef(i)));
    }
    for (const [k, g] of houseObjs) if (!keep.has(k)) { disposeGroup(g); houseObjs.delete(k); }
  }

  // ---------- Esnaf figürü ----------
  function buildKeeper(type, variant = 0) {
    const prevCls = curCls; curCls = FG;
    const rig = { root: new T.Group(), type };
    const sitting = type === 'bakkal' || type === 'kahve';
    rig.sitting = sitting;
    rig.turn = new T.Group(); rig.root.add(rig.turn);
    rig.body = new T.Group(); rig.turn.add(rig.body);
    const coat = { bakkal: '#f4f4f4', manav: '#2a9d4a', kahve: variant ? '#6d597a' : '#355070', simit: '#f4f4f4', berber: '#ffffff' }[type];
    const hip = sitting ? 0.55 : 0.85;
    const pant = '#3d405b';
    if (sitting) {
      mesh(rbox(0.42, 0.06, 0.38, 0.03), '#8b5a2b', rig.root, 0, 0.5, 0);
      for (const [a, b] of [[-0.16, -0.14], [0.16, -0.14], [-0.16, 0.14], [0.16, 0.14]]) mesh(cap(0.025, 0.45), '#6b4226', rig.root, a, 0.24, b);
      for (const z of [-0.1, 0.1]) {
        mesh(cap(0.08, 0.28), pant, rig.body, 0.18, hip, z).rotation.z = Math.PI / 2;
        mesh(cap(0.07, 0.38), pant, rig.body, 0.36, hip - 0.25, z);
        mesh(sph(0.08, 1.6, 0.6, 1), '#3b2614', rig.body, 0.42, 0.04, z);
      }
    } else {
      for (const z of [-0.1, 0.1]) { mesh(cap(0.08, 0.66), pant, rig.body, 0, 0.45, z); mesh(sph(0.08, 1.6, 0.6, 1), '#3b2614', rig.body, 0.06, 0.04, z); }
    }
    mesh(cap(0.21, 0.3), coat, rig.body, 0, hip + 0.33, 0);
    if (type === 'bakkal' || type === 'simit') mesh(rbox(0.06, 0.5, 0.34, 0.03), '#e9edf2', rig.body, 0.2, hip + 0.28, 0);
    if (type === 'manav') mesh(rbox(0.06, 0.45, 0.36, 0.03), '#1f7a3a', rig.body, 0.2, hip + 0.25, 0);
    if (type === 'berber') mesh(rbox(0.06, 0.15, 0.08, 0.02), '#1d3557', rig.body, 0.2, hip + 0.55, 0.1);
    // kafa
    rig.head = new T.Group(); rig.head.position.set(0.02, hip + 0.86, 0); rig.body.add(rig.head);
    curCls = FGF;   // yüzde yarım ton yok
    mesh(sph(0.2), '#f1c27d', rig.head);
    mesh(sph(0.08), '#e3a06a', rig.head, 0.19, -0.02, 0);
    if (type !== 'simit' && type !== 'berber') mesh(sph(0.09, 0.9, 0.36, 1.45), variant ? '#cfcfcf' : '#3b3b3b', rig.head, 0.17, -0.08, 0);
    if (type === 'simit') mesh(sph(0.21, 1, 0.55, 1), '#ffffff', rig.head, -0.01, 0.1, 0);
    else if (type === 'manav') { mesh(sph(0.21, 1, 0.5, 1), '#c0392b', rig.head, -0.01, 0.1, 0); mesh(rbox(0.18, 0.03, 0.3, 0.015), '#a5281b', rig.head, 0.2, 0.08, 0); }
    else mesh(sph(0.205, 1, 0.55, 1), type === 'berber' ? '#2b2b2b' : type === 'kahve' ? (variant ? '#d9d9d9' : '#555') : '#6b4a2b', rig.head, -0.02, 0.09, 0);
    rig.eyes = [];
    for (const z of [-0.085, 0.085]) {
      const e = new T.Group(); e.position.set(0.15, 0.04, z); rig.head.add(e);
      mesh(sph(0.06, 0.7, 1, 1), clay('#ffffff'), e, 0, 0, 0, false); mesh(sph(0.034), clay('#1d1d1d'), e, 0.035, 0, 0, false);
      rig.eyes.push(e);
      const br = mesh(cap(0.02, 0.08), '#3b2a1e', rig.head, 0.18, 0.14, z, false); br.rotation.x = Math.PI / 2;
    }
    rig.mouth = mesh(sph(0.05, 0.6, 1, 1.2), '#6b1f1f', rig.head, 0.17, -0.14, 0, false); rig.mouth.visible = false;
    rig.smile = mesh(new T.TorusGeometry(0.06, 0.016, 8, 16, Math.PI), '#6b1f1f', rig.head, 0.18, -0.12, 0, false);
    rig.smile.rotation.set(0, Math.PI / 2, Math.PI);
    curCls = FG;
    // kollar (omuz ekleminden)
    rig.arms = [];
    for (const z of [0.23, -0.23]) {
      const a = new T.Group(); a.position.set(0.02, hip + 0.56, z); rig.body.add(a);
      mesh(cap(0.065, 0.34), coat, a, 0, -0.2, 0); mesh(sph(0.065), '#f1c27d', a, 0, -0.44, 0);
      rig.arms.push(a);
    }
    if (type === 'berber') {
      rig.scis = new T.Group(); rig.scis.position.set(0, -0.5, 0); rig.arms[0].add(rig.scis);
      rig.blades = [mesh(rbox(0.2, 0.025, 0.03, 0.01), clay('#9aa5b1'), rig.scis, 0.1, 0, 0), mesh(rbox(0.2, 0.025, 0.03, 0.01), clay('#9aa5b1'), rig.scis, 0.1, 0, 0)];
    }
    if (type === 'simit') { const s = mesh(new T.TorusGeometry(0.09, 0.035, 10, 20), '#b5651d', rig.arms[0], 0, -0.52, 0); s.rotation.y = Math.PI / 2; }
    rig.hip = hip;
    curCls = prevCls;
    return rig;
  }
  function poseKeeper(rig, state, t, faceSign) {
    rig.turn.rotation.y = -Math.PI / 2 + faceSign * 0.35;   // yüz kameraya, hafif amcaya
    rig.body.position.set(0, 0, 0); rig.body.rotation.set(0, 0, 0); rig.head.rotation.set(0, 0, 0);
    const [aR, aL] = rig.arms;
    aR.rotation.set(0, 0, 0.15); aL.rotation.set(0, 0, 0.1);
    let eyeS = 1, eyeY = 1, mouth = false, mouthS = 1;
    if (state === 'greet') { aR.rotation.z = 2.6 + Math.sin(t * 14) * 0.35; eyeY = 0.7; }
    else if (state === 'warn') { aR.rotation.z = 1.5; aL.rotation.z = 1.4; mouth = true; mouthS = 0.6; }
    else if (state === 'shock') {
      rig.body.position.y = Math.max(0, Math.sin(Math.min(t, 0.5) / 0.5 * Math.PI)) * 0.3;
      aR.rotation.z = 2.9; aL.rotation.z = 2.9; eyeS = 1.6; mouth = true; mouthS = 1.3;
    } else if (state === 'laugh') {
      rig.body.position.x = Math.sin(t * 30) * 0.02; rig.head.rotation.z = 0.25 + Math.sin(t * 22) * 0.08;
      aR.rotation.z = 0.7; aL.rotation.z = 0.7; eyeY = 0.25; mouth = true; mouthS = 1.4;
    } else if (state === 'clap') {
      const c = Math.abs(Math.sin(t * 12));
      aR.rotation.set(-0.35 - 0.25 * c, 0, 1.4); aL.rotation.set(0.35 + 0.25 * c, 0, 1.4); eyeY = 0.35; mouth = true; mouthS = 0.8;
    } else {
      const br = Math.sin(t * 2) * 0.02; rig.body.position.y = br * 0.3;
      if (rig.type === 'berber') { aR.rotation.z = 1.2; rig.blades[0].rotation.y = 0.3 * Math.abs(Math.sin(t * 8)); rig.blades[1].rotation.y = -0.3 * Math.abs(Math.sin(t * 8)); }
      if (rig.type === 'simit') aR.rotation.z = 0.9;
      if (rig.type === 'kahve') aR.rotation.z = 1.25;
    }
    rig.eyes.forEach(e => e.scale.set(eyeS, eyeS * eyeY, eyeS));
    rig.mouth.visible = mouth; rig.mouth.scale.setScalar(mouthS);
    rig.smile.visible = !mouth;
  }

  // ---------- Dükkânlar ----------
  const shopObjs = new Map();
  const GOODS = ['#e63946', '#f4a261', '#2a9d8f', '#e9c46a', '#457b9d', '#8ac926'];
  function tea(parent, x, y, z) {
    mesh(new T.CylinderGeometry(0.035, 0.028, 0.1, 12), clay('#c1440e'), parent, x, y + 0.05, z);
    mesh(new T.CylinderGeometry(0.06, 0.06, 0.012, 14), '#dddddd', parent, x, y, z);
  }
  // dükkân, binanın zemin katı: duvarı bina cephesiyle aynı hizada (bina önü z = -2.15)
  const SHOP_Z = -2.38;
  function buildShop(sh) {
    const D = SHOP_TYPES[sh.type], w = sh.w;
    curCls = MID;
    const o = { grp: new T.Group(), keepers: [] };
    const g = o.grp; g.position.set(sh.x + w / 2, 0, SHOP_Z); scene.add(g);
    mesh(rbox(w, 2.6, 0.5, 0.1), D.wall, g, 0, 1.3, 0);
    mesh(rbox(w * 0.84, 0.48, 0.16, 0.06), '#1f2a44', g, 0, 2.3, 0.3);
    const signMat = new T.MeshBasicMaterial({ map: textTex(D.sign, '#1f2a44', '#ffd166') });
    const sign = tag(new T.Mesh(new T.PlaneGeometry(w * 0.78, 0.4), signMat)); sign.position.set(0, 2.3, 0.39); sign.userData.ownTex = true; g.add(sign);
    // tente yok (esnafın yüzünü kapatıyordu); tabelanın altında ince renkli şerit
    mesh(rbox(w * 0.96, 0.1, 0.12, 0.04), D.awn[0], g, 0, 1.98, 0.3);
    // vitrin
    const vx = -w * 0.2, vw = w * 0.5;
    mesh(rbox(vw, 1.15, 0.08, 0.04), clay('#bfe3f2'), g, vx, 0.95, 0.27);
    if (sh.type === 'bakkal') {
      for (let r = 0; r < 3; r++) {
        mesh(rbox(vw - 0.1, 0.04, 0.12, 0.02), '#9c6b3c', g, vx, 0.5 + r * 0.36, 0.33);
        for (let k = 0; k < 5; k++) mesh(rbox(0.13, 0.2, 0.1, 0.03), GOODS[(k + r * 2) % 6], g, vx - vw / 2 + 0.15 + k * (vw - 0.3) / 4, 0.63 + r * 0.36, 0.36);
      }
    } else if (sh.type === 'manav') {
      for (let k = 0; k < 10; k++) mesh(sph(0.08), GOODS[[0, 5, 1][k % 3]], g, vx - vw / 2 + 0.15 + (k % 5) * (vw - 0.3) / 4, k < 5 ? 1.15 : 0.7, 0.36);
    } else if (sh.type === 'kahve') {
      for (let k = 0; k < 4; k++) tea(g, vx - vw / 2 + 0.15 + k * (vw - 0.3) / 3, 0.85, 0.36);
    } else if (sh.type === 'simit') {
      for (let k = 0; k < 6; k++) { const t = mesh(new T.TorusGeometry(0.1, 0.035, 10, 20), '#b5651d', g, vx - vw / 2 + 0.2 + (k % 3) * (vw - 0.4) / 2, k < 3 ? 1.2 : 0.8, 0.36); }
    } else {
      mesh(rbox(vw * 0.6, 0.5, 0.12, 0.05), '#7a4a2a', g, vx, 0.7, 0.36);
      mesh(sph(0.22, 1, 1.2, 0.2), clay('#e8f2fb'), g, vx, 1.2, 0.33);
    }
    // kapı
    mesh(rbox(0.7, 1.8, 0.1, 0.05), '#6b4226', g, w * 0.3, 0.9, 0.27);
    mesh(rbox(0.45, 0.6, 0.1, 0.04), clay('#bfe3f2'), g, w * 0.3, 1.35, 0.3);
    mesh(sph(0.04), '#e8c27a', g, w * 0.3 + 0.25, 0.9, 0.34);
    if (sh.type === 'berber') {
      const c = document.createElement('canvas'); c.width = 64; c.height = 128; const x = c.getContext('2d');
      x.fillStyle = '#fff'; x.fillRect(0, 0, 64, 128); x.fillStyle = '#d62828';
      for (let k = -2; k < 6; k++) { x.beginPath(); x.moveTo(0, k * 32); x.lineTo(64, k * 32 - 24); x.lineTo(64, k * 32 - 10); x.lineTo(0, k * 32 + 14); x.fill(); }
      const tx = new T.CanvasTexture(c); tx.wrapS = tx.wrapT = T.RepeatWrapping; tx.colorSpace = T.SRGBColorSpace;
      const pole = tag(new T.Mesh(new T.CylinderGeometry(0.07, 0.07, 0.7, 16), toon('#ffffff', { map: tx })));
      pole.position.set(w * 0.08, 1.3, 0.35); pole.userData.ownTex = true; g.add(pole); o.pole = tx;
      mesh(sph(0.08), '#d62828', g, w * 0.08, 1.7, 0.35);
    }
    // dükkân önü
    const kx = keeperX(sh) - (sh.x + w / 2);
    if (sh.type === 'manav') {
      for (let k = 0; k < 2; k++) {
        const cx = -w * 0.3 + k * 0.48;
        mesh(rbox(0.42, 0.25, 0.34, 0.03), '#c69c6d', g, cx, 0.13, 0.55);
        for (let j = 0; j < 6; j++) mesh(sph(0.065), k ? '#f39c12' : '#e63946', g, cx - 0.13 + (j % 3) * 0.13, 0.3, 0.48 + Math.floor(j / 3) * 0.13);
      }
    }
    if (sh.type === 'simit') {
      mesh(rbox(0.6, 0.12, 0.4, 0.03), '#c9a36b', g, -w * 0.25, 0.8, 0.55);
      for (const [a, b] of [[-0.25, -0.15], [0.25, -0.15], [-0.25, 0.15], [0.25, 0.15]]) mesh(cap(0.02, 0.7), '#8b5a2b', g, -w * 0.25 + a, 0.4, 0.55 + b);
      for (let k = 0; k < 5; k++) { const t = mesh(new T.TorusGeometry(0.08, 0.03, 8, 16), '#b5651d', g, -w * 0.25 - 0.2 + k * 0.1, 0.9, 0.55); t.rotation.x = Math.PI / 2; }
    }
    if (sh.type === 'kahve') {
      const tx = -w * 0.08;
      mesh(new T.CylinderGeometry(0.3, 0.3, 0.05, 20), '#8b5a2b', g, tx, 0.72, 0.55);
      mesh(cap(0.03, 0.62), '#6b4226', g, tx, 0.36, 0.55);
      mesh(rbox(0.34, 0.05, 0.24, 0.02), '#d4a373', g, tx, 0.77, 0.55);
      tea(g, tx - 0.2, 0.75, 0.62); tea(g, tx + 0.2, 0.75, 0.48);
      const k2 = buildKeeper('kahve', 1); k2.root.position.set(tx - 0.55, 0, 0.55); g.add(k2.root); o.keepers.push({ rig: k2, fixed: 0.9 });
    }
    const k1 = buildKeeper(sh.type); k1.root.position.set(kx, 0, 0.55); g.add(k1.root); o.keepers.push({ rig: k1 });
    return o;
  }
  function updateShops(camX, time, amcaX) {
    const keep = new Set();
    for (const sh of S.shops) {
      if (sh.x > camX + 11 || sh.x + sh.w < camX - 9) continue;
      keep.add(sh);
      let o = shopObjs.get(sh);
      if (!o) { o = buildShop(sh); shopObjs.set(sh, o); }
      if (o.pole) o.pole.offset.y = (time * 0.5) % 1;
      const face = amcaX < keeperX(sh) ? -1 : 1;
      for (const k of o.keepers) poseKeeper(k.rig, sh.state, sh.react + (k.fixed ? 0.15 : 0), k.fixed ? 0.9 : face);
    }
    for (const [sh, o] of shopObjs) if (!keep.has(sh)) { disposeGroup(o.grp); shopObjs.delete(sh); }
  }

  // ---------- Tehlikeler ----------
  const hazObjs = new Map();
  const warnMat = new T.MeshBasicMaterial({ color: 0xe63946, transparent: true, opacity: 0.6, depthWrite: false });
  function warnFrame(g, w) {
    const f = new T.Group(); g.add(f);
    const add = (x0, z0, x1, z1) => {
      const len = Math.hypot(x1 - x0, z1 - z0), n = Math.max(2, Math.round(len / 0.14));
      for (let k = 0; k < n; k += 1) {
        const t = (k + 0.25) / n, m = new T.Mesh(rbox(0.07, 0.015, 0.035, 0.007, 1), warnMat);
        m.position.set(x0 + (x1 - x0) * t, 0.012, z0 + (z1 - z0) * t); m.rotation.y = -Math.atan2(z1 - z0, x1 - x0); f.add(m);
      }
    };
    const a = -0.04, b = w + 0.04, z0 = -0.64, z1 = 0.64;
    add(a, z0, b, z0); add(b, z0, b, z1); add(b, z1, a, z1); add(a, z1, a, z0);
    return f;
  }
  // temas gölgesi: düşük kontrastlı tehlikeyi kaldırımdan ayırır (saydam: kontur almaz)
  const contactMat = new T.MeshBasicMaterial({ color: 0x000000, transparent: true, opacity: 0.3, depthWrite: false });
  const contactGeo = share(new T.CircleGeometry(0.5, 28).rotateX(-Math.PI / 2));
  function contact(g, x, w, d) { const m = new T.Mesh(contactGeo, contactMat); m.scale.set(w, 1, d); m.position.set(x, 0.004, 0.05); m.renderOrder = -1; g.add(m); return m; }
  const puddleMat = toon('#2a6fc0'), rippleMat = [0, 1].map(() => new T.MeshBasicMaterial({ color: 0xffffff, transparent: true, opacity: 0.6, depthWrite: false }));
  function buildHazard(h) {
    curCls = FGF;
    const g = new T.Group(); g.position.set(h.x, 0, 0); scene.add(g);
    const o = { grp: g };
    const r = (() => { let s = h.seed || 1; return () => { s = (s * 16807) % 2147483647; return s / 2147483647; }; })();
    o.warn = warnFrame(g, h.w);
    if (h.type === 'crack') {
      mesh(new T.BoxGeometry(h.w, 0.02, 1.28), clay('#120e0c'), g, h.w / 2, 0.006, 0, false);
      const n = Math.max(2, Math.round(h.w / 0.12)), pw = h.w / n;
      for (let i = 0; i < n; i++) for (let j = 0; j < 3; j++) {
        const m = mesh(rbox(pw * 0.86, 0.06, 0.36, 0.02, 2), ['#8c806b', '#9a8c74', '#85796a'][(i + j) % 3], g, pw * (i + 0.5), 0.012, -0.43 + j * 0.43, false);
        m.rotation.set((r() - 0.5) * 0.25, (r() - 0.5) * 0.4, (r() - 0.5) * 0.25);
      }
    } else if (h.type === 'banana') {
      contact(g, h.w / 2, h.w * 1.1, 0.42);
      o.peel = new T.Group(); o.peel.position.set(h.w / 2, 0.05, 0.05); g.add(o.peel);
      for (const a of [-1.0, 0.1, 1.1]) {
        const p = new T.Group(); p.rotation.y = a; o.peel.add(p);
        const m = mesh(cap(0.045, 0.16), '#ffd21f', p, 0.13, 0.0, 0); m.rotation.z = Math.PI / 2 - 0.25;
        mesh(sph(0.02), '#4a3418', p, 0.24, 0.03, 0);
      }
      mesh(sph(0.07, 1, 0.8, 1), '#fff3b0', o.peel);
      mesh(cap(0.025, 0.07), '#4a3418', o.peel, -0.05, 0.05, 0).rotation.z = 0.8;
    } else if (h.type === 'puddle') {
      // opak su: normal geçişinde de çizilir, kontur alır (yalnız halkalar saydam). Kenarı dalgalı leke: top gibi görünmesin
      const p1 = r() * 6, p2 = r() * 6;
      const blob = (sx, sz, th) => {
        const sh = new T.Shape();
        for (let i = 0; i <= 40; i++) {
          const a = i / 40 * Math.PI * 2, k = 0.5 * (0.82 + 0.11 * Math.sin(3 * a + p1) + 0.07 * Math.sin(5 * a + p2));   // tehlike sınırını aşmaz
          const x = Math.cos(a) * k * sx, y = Math.sin(a) * k * sz; i ? sh.lineTo(x, y) : sh.moveTo(x, y);
        }
        const ge = new T.ExtrudeGeometry(sh, { depth: th, bevelEnabled: false, curveSegments: 1 });
        ge.rotateX(Math.PI / 2); return ge;
      };
      const pm = mesh(blob(h.w, 1.15, 0.02), puddleMat, g, h.w / 2, 0.022, 0, false); pm.userData.ownGeo = true;
      const rm = mesh(blob(h.w * 1.04, 1.2, 0.016), clay('#1d4f80'), g, h.w / 2, 0.014, 0, false); rm.userData.ownGeo = true;
      o.ripples = [];
      for (let k = 0; k < 2; k++) {
        const rg = new T.Mesh(G('ripple', () => new T.TorusGeometry(0.1, 0.012, 6, 24)), rippleMat[k]);
        rg.rotation.x = Math.PI / 2; rg.position.set(h.w * (0.35 + k * 0.3), 0.026, (k - 0.5) * 0.3); g.add(rg); o.ripples.push(rg);
      }
    } else if (h.type === 'cat') {
      o.shadow = contact(g, h.w / 2, h.w * 1.1, 0.62);
      const c = new T.Group(); c.position.set(h.w / 2, 0, 0.05); g.add(c); o.cat = c;
      mesh(sph(0.28, 1.25, 0.55, 0.9), '#f08a24', c, 0, 0.16, 0);
      for (let k = -1; k <= 1; k++) mesh(cap(0.03, 0.2), '#b85c12', c, k * 0.13, 0.3, 0).rotation.x = Math.PI / 2;
      const hd = new T.Group(); hd.position.set(0.3, 0.2, 0.12); c.add(hd); o.catHead = hd;
      mesh(sph(0.15), '#f08a24', hd);
      for (const z of [-0.08, 0.08]) { const e = mesh(G('ear', () => new T.ConeGeometry(0.06, 0.13, 12)), '#f08a24', hd, -0.01, 0.14, z); e.rotation.x = z > 0 ? 0.3 : -0.3; }
      o.sleepEyes = [mesh(sph(0.03, 1, 0.25, 1), '#3b2a1a', hd, 0.12, 0.03, -0.05, false), mesh(sph(0.03, 1, 0.25, 1), '#3b2a1a', hd, 0.12, 0.03, 0.05, false)];
      o.wakeEyes = [];
      for (const z of [-0.055, 0.055]) { const e = new T.Group(); e.position.set(0.12, 0.04, z); hd.add(e); mesh(sph(0.045), clay('#ffffff'), e, 0, 0, 0, false); mesh(sph(0.022), clay('#111'), e, 0.035, 0, 0, false); e.visible = false; o.wakeEyes.push(e); }
      mesh(sph(0.025), '#e46a8a', hd, 0.15, -0.03, 0, false);
      const tail = mesh(new T.TorusGeometry(0.22, 0.045, 10, 24, Math.PI * 1.1), '#f08a24', c, -0.15, 0.06, 0.12); tail.rotation.x = Math.PI / 2; tail.rotation.z = 2.2;
    }
    return o;
  }
  function updateHazards(camX, time, frontX, playing) {
    const keep = new Set();
    warnMat.opacity = 0.35 + 0.3 * Math.sin(time * 6);
    for (const h of S.hazards) {
      if (h.x > camX + 11 || h.x + h.w < camX - 9) continue;
      keep.add(h);
      let o = hazObjs.get(h);
      if (!o) { o = buildHazard(h); hazObjs.set(h, o); }
      const d = h.x - frontX;
      o.warn.visible = playing && d > -0.2 && d < 2.4;
      if (o.peel && h.hit) {
        const t = h.hitT;
        o.peel.position.set(h.w / 2 + t * 2.2, Math.max(0.05, 0.05 + 2.2 * t - 4.9 * t * t), 0.05);
        o.peel.rotation.set(t * 9, t * 5, t * 14);
      }
      if (o.ripples) o.ripples.forEach((rg, k) => { const p = (time * 0.7 + k * 0.5) % 1; rg.scale.setScalar(0.5 + p * 2.5); rg.material.opacity = 0.7 * (1 - p); });
      if (o.cat) {
        if (h.hit) {
          const t = h.hitT;
          o.cat.position.set(h.w / 2 + t * 3.5, Math.max(0, 3 * t - 4.9 * t * t), 0.05);
          o.cat.rotation.z = Math.min(0.6, t * 2);
          o.shadow.visible = false;
          o.sleepEyes.forEach(e => e.visible = false); o.wakeEyes.forEach(e => e.visible = true);
        } else {
          o.cat.scale.y = 1 + Math.sin(time * 2) * 0.03;
        }
      }
    }
    for (const [h, o] of hazObjs) if (!keep.has(h)) { disposeGroup(o.grp); hazObjs.delete(h); }
  }

  // ---------- Amca ----------
  curCls = FG;
  const A = { root: new T.Group() }; scene.add(A.root);
  const SKIN = '#f1c27d', SHIRT = '#9cc3e6', VEST = '#6e4526', PANT = '#34445f', PANT_D = '#29364c';
  const faceMat = ownClay(SKIN);
  const bone = (r, len, color) => { const m = mesh(cap(r, len), color, A.root); m.userData.len = len + 2 * r; return m; };
  A.uaF = bone(0.07, 0.17, SHIRT); A.faF = bone(0.058, 0.17, SKIN);
  A.uaB = bone(0.07, 0.17, '#7fa6c9'); A.faB = bone(0.058, 0.17, '#d9a865');
  A.handF = mesh(sph(0.065), SKIN, A.root); A.handB = mesh(sph(0.065), '#d9a865', A.root);
  function slipper(dark) {
    const g = new T.Group(); A.root.add(g);
    mesh(sph(0.075, 1.6, 0.6, 0.9), dark ? '#d9a865' : SKIN, g, 0.06, 0.0, 0);
    mesh(rbox(0.32, 0.04, 0.16, 0.018), '#5c3a1c', g, 0.06, -0.06, 0);
    mesh(rbox(0.16, 0.06, 0.17, 0.03), dark ? '#7f5226' : '#9b6530', g, 0.1, -0.005, 0);
    return g;
  }
  // bacaklar fiziksel olarak sabit: 0 = uzak (koyu), 1 = yakın; rol (basan/salınan) her adımda değişir
  A.legs = [
    { th: bone(0.09, 0.3, PANT_D), sh: bone(0.08, 0.32, PANT_D), ft: slipper(true), z: -0.11 },
    { th: bone(0.09, 0.3, PANT), sh: bone(0.08, 0.32, PANT), ft: slipper(false), z: 0.11 }
  ];
  // gövde
  A.torso = new T.Group(); A.root.add(A.torso);
  mesh(cap(0.2, 0.3), VEST, A.torso, -0.02, 0.3, 0);
  mesh(sph(0.21, 1, 1.05, 0.95), SHIRT, A.torso, 0.06, 0.22, 0);
  mesh(sph(0.11, 1.3, 0.35, 1.3), '#e8f2fb', A.torso, 0.06, 0.58, 0);
  mesh(new T.TorusGeometry(0.205, 0.03, 8, 32), '#2b1c10', A.torso, 0.02, 0.05, 0).rotation.x = Math.PI / 2;
  mesh(rbox(0.05, 0.06, 0.08, 0.015), '#e8c27a', A.torso, 0.24, 0.05, 0);
  for (let k = 0; k < 3; k++) mesh(sph(0.018), '#f4f4f4', A.torso, 0.26 - k * 0.02, 0.38 - k * 0.11, 0, false);
  mesh(new T.TorusGeometry(0.06, 0.008, 6, 16, Math.PI), clay('#e8c27a'), A.torso, 0.12, 0.2, 0.17, false).rotation.z = Math.PI;  // saat zinciri
  mesh(cap(0.07, 0.08), '#e8b277', A.torso, 0.02, 0.64, 0);
  // kafa
  curCls = FGF;   // kafa: yarım ton yok
  A.head = new T.Group(); A.root.add(A.head);
  A.face = new T.Group(); A.head.add(A.face);
  const F = A.face;
  mesh(sph(0.23, 1, 1.02, 0.95), faceMat, F);
  mesh(sph(0.11, 1.1, 1, 1), '#e3a06a', F, 0.24, -0.02, 0);
  mesh(sph(0.06, 0.8, 1.2, 0.6), '#eab27a', F, -0.03, 0, 0.22); mesh(sph(0.06, 0.8, 1.2, 0.6), '#eab27a', F, -0.03, 0, -0.22);
  mesh(sph(0.12, 1, 1.3, 1.6), '#d9d9d9', F, -0.12, -0.02, 0);
  A.cheeks = [mesh(sph(0.05, 1, 0.8, 0.5), clay('#ec8a7a'), F, 0.13, -0.08, 0.16, false), mesh(sph(0.05, 1, 0.8, 0.5), clay('#ec8a7a'), F, 0.13, -0.08, -0.16, false)];
  A.mus = new T.Group(); A.mus.position.set(0.19, -0.1, 0); F.add(A.mus);
  mesh(sph(0.1, 0.8, 0.45, 1.25), '#4a4a4a', A.mus, 0, 0, -0.08).rotation.x = 0.35;
  mesh(sph(0.1, 0.8, 0.45, 1.25), '#4a4a4a', A.mus, 0, 0, 0.08).rotation.x = -0.35;
  A.mouthO = mesh(sph(0.055, 0.6, 1, 1), '#6b1f1f', F, 0.18, -0.2, 0, false);
  A.smile = mesh(new T.TorusGeometry(0.06, 0.018, 8, 16, Math.PI), '#6b1f1f', F, 0.19, -0.19, 0, false); A.smile.rotation.set(0, Math.PI / 2, Math.PI);
  A.teeth = mesh(rbox(0.04, 0.05, 0.15, 0.015), '#ffffff', F, 0.2, -0.19, 0, false);
  A.tongue = mesh(sph(0.04, 0.8, 0.5, 1), '#e46a8a', F, 0.21, -0.22, 0.05, false);
  A.eyes = []; A.brows = []; A.xEyes = [];
  for (const z of [-0.09, 0.09]) {
    const e = new T.Group(); e.position.set(0.18, 0.06, z); F.add(e);
    mesh(sph(0.07, 0.8, 1, 1), clay('#ffffff'), e, 0, 0, 0, false);
    e.userData.pu = mesh(sph(0.04), clay('#1d140d'), e, 0.05, 0, 0, false);
    A.eyes.push(e);
    const b = mesh(cap(0.028, 0.1), '#7a7a7a', F, 0.2, 0.16, z); b.rotation.x = Math.PI / 2; A.brows.push(b);
    const x = new T.Group(); x.position.set(0.21, 0.06, z); F.add(x);
    mesh(cap(0.014, 0.09), '#26221f', x).rotation.x = 0.8; mesh(cap(0.014, 0.09), '#26221f', x).rotation.x = -0.8;
    A.xEyes.push(x);
  }
  A.vein = mesh(new T.TorusGeometry(0.03, 0.009, 6, 12), '#c0392b', F, 0.12, 0.2, 0.12, false);
  const capG = new T.Group(); capG.position.set(-0.01, 0.13, 0); F.add(capG);
  mesh(sph(0.25, 1.05, 0.5, 1), '#5a5a5a', capG, 0, 0.02, 0);
  mesh(rbox(0.22, 0.03, 0.34, 0.015), '#444444', capG, 0.24, -0.02, 0).rotation.z = -0.15;
  mesh(sph(0.03), '#444444', capG, 0, 0.14, 0);
  // ter damlaları ve yıldızlar
  A.sweat = [0, 1, 2].map(() => mesh(sph(0.025, 0.8, 1.3, 0.8), '#8fd3ff', A.head, 0, 0, 0, false));
  const starShape = new T.Shape();
  for (let i = 0; i < 10; i++) { const a = i * Math.PI / 5, rr = i % 2 ? 0.035 : 0.08; const x = Math.sin(a) * rr, y = Math.cos(a) * rr; i ? starShape.lineTo(x, y) : starShape.moveTo(x, y); }
  const starGeo = share(new T.ExtrudeGeometry(starShape, { depth: 0.025, bevelEnabled: true, bevelSize: 0.01, bevelThickness: 0.01, bevelSegments: 1 }));
  A.stars = [0, 1, 2].map(() => mesh(starGeo, clay('#ffd93b'), scene, 0, 0, 0, false));
  curCls = FG;
  // file poşet + tespih
  A.bag = new T.Group(); scene.add(A.bag);
  for (const [x, y, z] of [[-0.05, 0, 0.03], [0.05, 0.01, -0.02], [0, 0.08, 0], [0, -0.07, 0.02]]) mesh(sph(0.06), '#f39c12', A.bag, x, y, z);
  mesh(cap(0.03, 0.35), '#5fae4d', A.bag, 0.06, 0.18, 0).rotation.z = -0.4;
  mesh(cap(0.032, 0.08), '#f3f0e0', A.bag, 0.0, 0.03, 0).rotation.z = -0.4;
  A.bag.add(tag(new T.Mesh(new T.SphereGeometry(0.13, 10, 8), toon('#d62828', { wireframe: true }))));
  A.bagCord = mesh(cap(0.008, 0.2), '#d62828', scene, 0, 0, 0, false);
  A.tespih = mesh(new T.TorusGeometry(0.08, 0.016, 6, 18), '#8e2b2b', scene);
  A.tassel = mesh(sph(0.025), '#c99b3b', scene, 0, 0, 0, false);

  const tmpV = new T.Vector3();
  function setBone(m, a, b, z) {
    const dx = b.x - a.x, dy = b.y - a.y, d = Math.hypot(dx, dy) || 1e-4;
    m.position.set((a.x + b.x) / 2, (a.y + b.y) / 2, z);
    m.rotation.set(0, 0, Math.atan2(dy, dx) - Math.PI / 2);
    m.scale.set(1, d / m.userData.len + 0.15, 1);
  }
  function applyFace(ex, time, strain) {
    const blink = ex === 'calm' && (time % 3.7) < 0.12;
    const squint = ex === 'relief';
    A.eyes.forEach(e => {
      e.visible = ex !== 'dizzy';
      const sy = blink ? 0.08 : ex === 'strain' ? 0.12 : squint ? 0.3 : ex === 'shock' ? 1.4 : 1;
      const s = ex === 'shock' ? 1.3 : 1;
      e.scale.set(s, sy * s, s);
      e.userData.pu.position.set(0.05, ex === 'worried' ? -0.035 : 0, 0);
    });
    A.xEyes.forEach(x => x.visible = ex === 'dizzy');
    A.brows.forEach((b, i) => {
      const s = i ? 1 : -1;
      b.position.y = ex === 'shock' ? 0.23 : (ex === 'focus' || ex === 'strain') ? 0.13 : ex === 'worried' ? 0.18 : 0.16;
      b.rotation.set(Math.PI / 2 + (ex === 'focus' ? -0.45 : ex === 'strain' ? 0.5 : ex === 'worried' ? 0.45 : 0) * s, 0, 0);
    });
    A.mouthO.visible = ex === 'shock';
    A.smile.visible = ex === 'relief';
    A.teeth.visible = ex === 'strain';
    A.tongue.visible = ex === 'focus' || ex === 'dizzy';
    A.vein.visible = ex === 'strain';
    A.mus.position.y = -0.1 + (ex === 'strain' ? Math.sin(time * 40) * 0.008 : 0);
    const red = ex === 'strain' ? 0.45 + 0.1 * Math.sin(time * 20) : ex === 'dizzy' ? 0.2 : 0;
    faceMat.color.set(SKIN).lerp(new T.Color('#e8735a'), red);
  }
  function updateAmca(p, ex, time) {
    A.legs.forEach((L, i) => {
      const f = i === S.frontIdx;
      const knee = f ? p.kneeF : p.kneeB, ank = f ? p.ankF : p.ankB;
      setBone(L.th, p.hip, knee, L.z); setBone(L.sh, knee, ank, L.z);
      L.ft.position.set(ank.x, ank.y, L.z); L.ft.rotation.z = f ? p.footAngF : p.footAngB;
    });
    setBone(A.uaB, p.shoulder, p.elbowB, -0.31); setBone(A.faB, p.elbowB, p.handB, -0.31);
    setBone(A.uaF, p.shoulder, p.elbowF, 0.31); setBone(A.faF, p.elbowF, p.handF, 0.31);
    A.handF.position.set(p.handF.x, p.handF.y, 0.31); A.handB.position.set(p.handB.x, p.handB.y, -0.31);
    const ta = Math.atan2(p.neck.x - p.hip.x, p.neck.y - p.hip.y);
    A.torso.position.set(p.hip.x, p.hip.y, 0); A.torso.rotation.z = -ta;
    const ha = Math.atan2(p.head.x - p.neck.x, p.head.y - p.neck.y);
    A.head.position.set(p.head.x, p.head.y, 0); A.head.rotation.set(0, 0, -ha);
    A.face.rotation.y = p.falling ? -0.2 : -0.55;   // yüz biraz kameraya dönük
    applyFace(ex, time, p.strain);
    // ter
    A.sweat.forEach((s, k) => {
      s.visible = ex === 'strain';
      const t = (time * 1.6 + k * 0.33) % 1;
      s.position.set(-0.18 - k * 0.04, 0.12 - t * 0.35, 0.15 + k * 0.06);
    });
    A.stars.forEach((s, k) => {
      s.visible = ex === 'dizzy';
      const a = time * 4 + k * 2.1;
      s.position.set(p.head.x + Math.cos(a) * 0.32, p.head.y + 0.32, Math.sin(a) * 0.32);
      s.rotation.set(0, a, 0);
    });
    // poşet (sarkaç noktası S.bag)
    const b = S.bag || { x: p.handF.x, y: p.handF.y - 0.24 };
    A.bag.position.set(b.x, b.y - 0.04, 0.42);   // bacağın (z 0.11) önünde dursun
    A.bag.rotation.z = Math.max(-1, Math.min(1, Math.atan2(b.x - p.handF.x, p.handF.y - b.y) * 0.8));   // pırasa yere batmasın
    setBone(A.bagCord, p.handF, { x: b.x, y: b.y + 0.08 }, 0.37);
    A.tespih.position.set(p.handB.x + Math.sin(time * 3) * 0.02, p.handB.y - 0.1, -0.33);
    A.tespih.rotation.set(0, 0, Math.sin(time * 3) * 0.3);
    A.tassel.position.set(p.handB.x + Math.sin(time * 3) * 0.04, p.handB.y - 0.21, -0.33);
  }

  // ---------- Parçacıklar (sıçrama, toz) ----------
  const pPool = [];
  for (let i = 0; i < 40; i++) { const m = mesh(sph(1), toon('#ffffff', { transparent: true }), scene, 0, -5, 0, false); m.visible = false; pPool.push(m); }
  function updateParticles() {
    let k = 0;
    for (const p of S.particles) {
      if (p.screen || k >= pPool.length) continue;
      if (p.z === undefined) p.z = (Math.random() - 0.5) * 0.8;
      const m = pPool[k++];
      m.visible = true; m.position.set(p.x, p.y, p.z); m.scale.setScalar(p.r);
      m.material.color.set(p.dust ? '#d8cbb4' : p.color.startsWith('rgba') ? '#d8cbb4' : p.color);
      m.material.opacity = Math.min(1, p.life * 2) * (p.dust ? 0.7 : 1);
    }
    for (; k < pPool.length; k++) pPool[k].visible = false;
  }

  // ---------- Kamera, kalite ----------
  let W = 1, H = 1;
  function resize(w, h) { W = w; H = h; renderer.setSize(w, h, false); camera.aspect = w / h; camera.updateProjectionMatrix(); if (ink) ink.resize(); }
  let frames = 0, slowSum = 0, low = false;
  function autoQuality(dt) {
    if (low || frames > 240) return;
    frames++;
    if (frames > 60) { slowSum += dt; if (frames === 240 && slowSum / 180 > 0.028) setLow(); }
  }
  // düşük kalite: gölge haritası, MSAA ve yüksek piksel oranı düşer; kontur ve toon gölge KALIR
  function setLow() {
    low = true; renderer.shadowMap.enabled = false; sun.castShadow = false;
    renderer.setPixelRatio(1);
    if (ink) ink.lowQuality();
    resize(W, H);
    scene.traverse(o => { if (o.material) o.material.needsUpdate = true; });
  }

  // ---------- Mürekkep son işlemi: sınıflı kontur + gölgede yarım ton + kağıt ----------
  // Renk geçişi (MSAA) + normal/derinlik/sınıf geçişi, sonra tam ekran dörtgende birleştirme.
  let ink = null;
  const caps = renderer.capabilities, ext = renderer.extensions;
  const canDepth = caps.isWebGL2 || ext.has('WEBGL_depth_texture');
  const rtType = (caps.isWebGL2 || ext.has('EXT_color_buffer_half_float')) ? T.HalfFloatType : T.UnsignedByteType;
  if (canDepth) {
    const mk = depth => {
      const rt = new T.WebGLRenderTarget(4, 4, { type: rtType });
      if (depth) { rt.depthTexture = new T.DepthTexture(4, 4); rt.depthTexture.type = T.UnsignedIntType; }
      return rt;
    };
    const rtC = mk(false), rtN = mk(true);
    if (caps.isWebGL2) rtC.samples = 4;
    // normal (görüş uzayı) + alfa = kontur sınıfı / 3
    const normMat = normMatRef = new T.ShaderMaterial({
      uniforms: { uCls: clsU },
      vertexShader: `varying vec3 vN;
        void main(){
          #include <beginnormal_vertex>
          #include <defaultnormal_vertex>
          vN = normalize(transformedNormal);
          #include <begin_vertex>
          #include <project_vertex>
        }`,
      fragmentShader: `uniform float uCls; varying vec3 vN;
        void main(){ vec3 n = normalize(vN); if (!gl_FrontFacing) n = -n; gl_FragColor = vec4(n * 0.5 + 0.5, uCls / 3.0); }`
    });
    const quadMat = new T.ShaderMaterial({
      uniforms: { tC: { value: rtC.texture }, tN: { value: rtN.texture }, tD: { value: rtN.depthTexture },
                  res: { value: new T.Vector2(4, 4) }, px: { value: 1 }, seed: seedU, near: { value: camera.near }, far: { value: camera.far } },
      vertexShader: 'varying vec2 vUv; void main(){ vUv = uv; gl_Position = vec4(position.xy, 0.0, 1.0); }',
      fragmentShader: `
        uniform sampler2D tC, tN, tD; uniform vec2 res; uniform float px, seed, near, far; varying vec2 vUv;
        float ld(vec2 uv){ float z = texture2D(tD, uv).x; return near * far / (far - z * (far - near)); }
        float h21(vec2 p){ return fract(sin(dot(p, vec2(12.9898, 78.233))) * 43758.5453); }
        float clsOf(float a){ return floor(a * 3.0 + 0.5); }
        // sınıf başına kontur yarıçapı (CSS px): ön 1.5 (=3 px çizgi), orta 1.0 (=2 px), arka 0.75 (=1.5 px)
        float radOf(float c){ return c < 1.5 ? 1.5 : (c < 2.5 ? 1.0 : 0.75); }
        void main(){
          vec2 uv = vUv;
          float cls0 = clsOf(texture2D(tN, uv).a);
          // el çizimi titreşimi: hafif, saniyede 8 kez; arka planda yok
          vec2 j = cls0 < 2.5 ? (vec2(h21(floor(uv * 60.0) + seed), h21(floor(uv * 60.0) - seed)) - 0.5) * px * 0.35 / res : vec2(0.0);
          vec2 q = uv + j;
          vec4 nc = texture2D(tN, q);
          float d = ld(q), cls = clsOf(nc.a);
          vec3 n = nc.xyz * 2.0 - 1.0;
          float eS = 0.0, eW = 0.0;
          vec2 dirs[4]; dirs[0] = vec2(1.0, 0.0); dirs[1] = vec2(-1.0, 0.0); dirs[2] = vec2(0.0, 1.0); dirs[3] = vec2(0.0, -1.0);
          for (int ri = 0; ri < 3; ri++) {
            float r = ri == 0 ? 0.75 : (ri == 1 ? 1.0 : 1.5);
            for (int i = 0; i < 4; i++) {
              vec2 sq = q + dirs[i] * px * r / res;
              vec4 sn = texture2D(tN, sq);
              float sd = ld(sq), sc = clsOf(sn.a);
              float rel = abs(sd - d) / min(sd, d);
              float ec = sd < d ? sc : cls;            // çizgi öndeki nesneye ait
              if (r > radOf(ec) + 0.01) continue;
              // dış hat: derinlik farkı (ön planda belirgin; orta/arka planda cephe kabartmaları için daha hassas) + sınıf sınırı
              float e = ec < 1.5 ? smoothstep(0.02, 0.05, rel) : smoothstep(0.004, 0.009, rel);
              if (sc != cls) e = 1.0;                  // tehlike/kaldırım, esnaf/duvar
              // iç çizgiler (normal kırığı) her sınıfta ince: yalnız en iç halka (yüz ayrıntıları leke olmasın)
              if (ri == 0 && rel < 0.05) { float dn = dot(n, sn.xyz * 2.0 - 1.0); e = max(e, ec < 2.5 ? smoothstep(0.75, 0.45, dn) : smoothstep(0.6, 0.3, dn)); }
              if (ec < 2.5) eS = max(eS, e); else eW = max(eW, e);
            }
          }
          vec3 c = pow(max(texture2D(tC, uv).rgb, 0.0), vec3(1.0 / 2.2));
          float lum = dot(c, vec3(0.299, 0.587, 0.114));
          c = clamp(mix(vec3(lum), c, 1.10), 0.0, 1.0);
          // yarım ton: yalnız gölgede (lum < 0.35), yüz/tehlike (sınıf 1) hariç; ızgara 6 CSS px
          if (lum < 0.35 && abs(cls0 - 1.0) > 0.5) {
            vec2 g = mat2(0.7071, -0.7071, 0.7071, 0.7071) * (gl_FragCoord.xy / (6.0 * px));
            float dist = length(fract(g) - 0.5);
            float dotR = (0.35 - lum) / 0.35 * 0.30;
            float ht = (1.0 - smoothstep(dotR * 0.8, dotR + 0.03, dist)) * smoothstep(0.0, 0.04, dotR);
            c = mix(c, c * 0.5, ht * 0.35);
          }
          // kağıt dokusu (statik, ±%1.5)
          c *= 0.985 + 0.015 * h21(floor(gl_FragCoord.xy / max(1.0, px)));
          c = mix(c, mix(c, vec3(0.227, 0.2, 0.251), 0.7), eW * (1.0 - eS));
          c = mix(c, vec3(0.078, 0.063, 0.078), eS);
          gl_FragColor = vec4(c, 1.0);
        }`,
      depthTest: false, depthWrite: false
    });
    const qScene = new T.Scene(), qCam = new T.OrthographicCamera(-1, 1, 1, -1, 0, 1);
    qScene.add(new T.Mesh(new T.PlaneGeometry(2, 2), quadMat));
    const hidden = [], bufSize = new T.Vector2(), clearN = new T.Color(0.5, 0.5, 1.0);
    ink = {
      resize() {
        renderer.getDrawingBufferSize(bufSize);
        rtC.setSize(bufSize.x, bufSize.y); rtN.setSize(bufSize.x, bufSize.y);
        quadMat.uniforms.res.value.copy(bufSize);
        quadMat.uniforms.px.value = Math.max(1, bufSize.y / 844);   // 1 CSS px (390x844 tasarım) kaç tampon pikseli
      },
      lowQuality() { if (rtC.samples) { rtC.samples = 0; rtC.dispose(); } },
      render() {
        renderer.setRenderTarget(rtC); renderer.render(scene, camera);
        // normal + derinlik + sınıf geçişi (saydam nesneler çizgi almaz)
        hidden.length = 0;
        scene.traverseVisible(o => { if (o.material && o.material.transparent) hidden.push(o); });
        for (const o of hidden) o.visible = false;
        const bg = scene.background; scene.background = null;
        renderer.setClearColor(clearN, 1);
        scene.overrideMaterial = normMat; renderer.shadowMap.autoUpdate = false; normPass = true;
        renderer.setRenderTarget(rtN); renderer.render(scene, camera);
        scene.overrideMaterial = null; renderer.shadowMap.autoUpdate = true; normPass = false; scene.background = bg;
        for (const o of hidden) o.visible = true;
        renderer.setRenderTarget(null); renderer.render(qScene, qCam);
      }
    };
  }

  let lastSeed = -1;
  function render(v) {
    const { pose, ex, time, camX, shake, dt } = v;
    autoQuality(dt);
    const sd = Math.floor(time * 8) % 7;
    if (sd !== lastSeed) { seedU.value = sd; lastSeed = sd; }
    updateTiles(camX); updateHouses(camX);
    strip.position.x = camX;
    dashes.forEach((d, i) => { d.position.x = Math.floor(camX / 2) * 2 - 6 + i * 2; });
    const amcaX = pose.hip.x;
    updateShops(camX, time, amcaX);
    updateHazards(camX, time, v.front, S.mode === 'play');
    updateAmca(pose, ex, time);
    updateParticles();
    const sx = shake ? (Math.random() - 0.5) * shake * 0.08 : 0, sy = shake ? (Math.random() - 0.5) * shake * 0.08 : 0;
    camera.position.set(camX + 1.3 + sx, 3.3 + sy, 7.9);
    camera.lookAt(camX + 1.05, 2.05, 0);
    sun.position.set(camX + 3, 7, 5); sun.target.position.set(camX + 1, 0, 0);
    if (ink) ink.render(); else renderer.render(scene, camera);
  }
  const pv = new T.Vector3();
  function project(x, y, z = 0) {
    pv.set(x, y, z).project(camera);
    return [(pv.x + 1) / 2 * W, (1 - pv.y) / 2 * H];
  }
  const legs = () => A.legs.map(L => L.ft).map(m => ({ x: m.position.x, y: m.position.y, z: m.position.z }));
  return { info: () => ({ geo: renderer.info.memory.geometries, tex: renderer.info.memory.textures, calls: renderer.info.render.calls, tris: renderer.info.render.triangles, objs: (() => { let n = 0; scene.traverse(() => n++); return n; })() }), render, project, resize, isLow: () => low, setLow, inkOn: () => !!ink, legs, keeperZ: SHOP_Z + 0.55, tilesVisible: () => tiles.visible && !tiles.frustumCulled };
};
})();
