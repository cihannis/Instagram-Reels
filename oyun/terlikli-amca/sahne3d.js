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
  const renderer = new T.WebGLRenderer({ canvas, antialias: true, powerPreference: 'high-performance' });
  let pixelRatio = Math.min(2, window.devicePixelRatio || 1);
  renderer.setPixelRatio(pixelRatio);
  renderer.shadowMap.enabled = true;
  renderer.shadowMap.type = T.PCFSoftShadowMap;   // yumuşak gölge
  renderer.outputColorSpace = T.SRGBColorSpace;
  renderer.toneMapping = T.ACESFilmicToneMapping;
  renderer.toneMappingExposure = 1.05;

  const scene = new T.Scene();
  const skyCv = document.createElement('canvas'); skyCv.width = 4; skyCv.height = 256;
  const skyTx = new T.CanvasTexture(skyCv); skyTx.colorSpace = T.SRGBColorSpace; scene.background = skyTx;
  function paintSky(a, b, c) {
    const x = skyCv.getContext('2d'), gr = x.createLinearGradient(0, 0, 0, 256);
    gr.addColorStop(0, a); gr.addColorStop(0.6, b); gr.addColorStop(1, c);
    x.fillStyle = gr; x.fillRect(0, 0, 4, 256); skyTx.needsUpdate = true;
  }
  paintSky('#7cc6ee', '#cfeefa', '#fff1cf');
  // ---------- Mahalleler (her MAH_L metrede: 0 çarşı, 1 sahil, 2 pazar) ve gün saati (sabah → gece) ----------
  const MAH_L = 40;
  const mahalle = x => Math.floor(Math.max(0, x) / MAH_L) % 3;
  // [mesafe, gök üst, orta, alt, yarımküre gök, yer, şiddet, güneş rengi, şiddet]
  const GUN = [
    [0, '#7cc6ee', '#cfeefa', '#fff1cf', '#dcefff', '#9a7b5a', 1.1, '#fff0d8', 2.6],
    [60, '#56aef0', '#bde4fa', '#f2f8ff', '#e8f5ff', '#9a7b5a', 1.15, '#ffffff', 2.8],
    [115, '#5a76b8', '#f2a46e', '#ffd18a', '#ffd9b4', '#8a5a4a', 0.95, '#ffb06a', 2.3],
    [150, '#121a3a', '#2b3566', '#5b4a7a', '#7d8cd0', '#3a3046', 0.75, '#a9bcff', 1.1],
    [205, '#121a3a', '#2b3566', '#5b4a7a', '#7d8cd0', '#3a3046', 0.75, '#a9bcff', 1.1],
    [240, '#7cc6ee', '#cfeefa', '#fff1cf', '#dcefff', '#9a7b5a', 1.1, '#fff0d8', 2.6]   // yeni gün
  ], GUN_L = 240;
  const gunRenk = GUN.map(k => [1, 2, 3, 4, 5, 7].map(i => new T.Color(k[i])));
  const geceAt = x => { x = Math.max(0, x) % GUN_L; return Math.min(1, Math.max(0, Math.min((x - 118) / 30, (235 - x) / 28))); };
  // önden 3/4 perspektif kamera: amca kameraya doğru yürür, yüzü görünür; önündeki yol ekranın altında
  const CAM = { fov: 36, ahead: 6.4, side: 1.35, up: 3.1, lookAhead: 0.75, lookUp: 0.72, lookZ: -0.22 };
  const camera = new T.PerspectiveCamera(CAM.fov, 1, 0.1, 90);
  const hemi = new T.HemisphereLight(0xdcefff, 0x9a7b5a, 1.1); scene.add(hemi);
  const sun = new T.DirectionalLight(0xfff0d8, 2.6);
  sun.castShadow = true; sun.shadow.mapSize.set(2048, 2048);
  Object.assign(sun.shadow.camera, { left: -6, right: 8, top: 7, bottom: -5, near: 0.5, far: 34 });
  sun.shadow.bias = -0.0004; sun.shadow.normalBias = 0.02; sun.shadow.radius = 3;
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
  // modern PBR malzeme: hafif mat yüzey, yumuşak ışık geçişi
  const toon = (color, extra) => new T.MeshStandardMaterial(Object.assign({ color, roughness: 0.72, metalness: 0.0 }, extra));
  function clay(color) {   // paylaşılan toon malzeme (adı eski; renk başına bir tane)
    return mats[color] || (mats[color] = toon(color));
  }
  // gökyüzü renginde küçük çevre haritası: yalnız parlak yüzeylerde (su, top, altın taş) yansıma
  const cevre = (() => {
    try {
      const sc = new T.Scene(), ge = new T.SphereGeometry(5, 24, 16), c = [], p = ge.attributes.position, a = new T.Color('#3f7fc4'), b = new T.Color('#eaf6ff'), y = new T.Color('#8d7a62'), k = new T.Color();
      for (let i = 0; i < p.count; i++) { const t = p.getY(i) / 5; k.copy(b).lerp(t > 0 ? a : y, Math.min(1, Math.abs(t) * 1.3)); c.push(k.r, k.g, k.b); }
      ge.setAttribute('color', new T.Float32BufferAttribute(c, 3));
      sc.add(new T.Mesh(ge, new T.MeshBasicMaterial({ vertexColors: true, side: T.BackSide })));
      const isik = new T.Mesh(new T.SphereGeometry(0.7, 12, 8), new T.MeshBasicMaterial({ color: new T.Color(6, 5.5, 4.5) })); isik.position.set(2.5, 3.4, 1.5); sc.add(isik);
      const pm = new T.PMREMGenerator(renderer), tx = pm.fromScene(sc, 0.03).texture; pm.dispose(); return tx;
    } catch (e) { return null; }
  })();
  const ownClay = color => toon(color);
  const vcMat = toon('#ffffff', { vertexColors: true });
  const vcMatSky = new T.MeshBasicMaterial({ vertexColors: true });   // uzak katman: düz renk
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
  const POSET_H = 0.30, POSET_TOP = -0.10;   // poşet boyu; ağzı tutma noktasının bu kadar altında
  let posetBaski = null;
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
  const TILE_SETS = [['#dcd3c2', '#d2c8b5', '#e4dccd', '#d6ccb9'], ['#eceae4', '#dfe3e6', '#f4f2ec', '#d5dde2'], ['#cfa98d', '#c39c80', '#d9b69c', '#b98f75']]
    .map(a => a.map(c => new T.Color(c)));
  let tileBase = null;
  const mtx = new T.Matrix4();
  function updateTiles(camX) {
    const base = Math.floor((camX - 5) / 0.5);
    if (base === tileBase) return; tileBase = base;
    let n = 0;
    for (let i = 0; i < TILE_N; i++) for (let r = 0; r < 3; r++) {
      mtx.makeTranslation((base + i) * 0.5 + (r % 2) * 0.25, -0.06, TILE_ROWS[r]);
      tiles.setMatrixAt(n, mtx);
      tiles.setColorAt(n, TILE_SETS[mahalle((base + i) * 0.5)][Math.floor(hash(base + i, r) * 4)]); n++;
    }
    tiles.instanceMatrix.needsUpdate = true; tiles.instanceColor.needsUpdate = true;
  }
  const strip = new T.Group(); scene.add(strip);
  mesh(rbox(30, 0.3, 0.3, 0.08, 3), '#b3b3b3', strip, 0, -0.15, 0.78);
  mesh(new T.BoxGeometry(30, 0.1, 7), '#4d525a', strip, 0, -0.32, 4.4, false);
  mesh(new T.BoxGeometry(30, 0.1, 3), '#cfc5b2', strip, 0, -0.07, -2.1, false);
  mesh(new T.BoxGeometry(30, 0.1, 1.45), '#a99d88', strip, 0, -0.1, 0.05, false);   // taş araları (derz) boşluk olmasın
  {   // duvar dibinde yumuşak kararma: binalar yere otursun
    const c = document.createElement('canvas'); c.width = 4; c.height = 64; const q = c.getContext('2d'), gr = q.createLinearGradient(0, 0, 0, 64);
    gr.addColorStop(0, 'rgba(30,20,20,0.5)'); gr.addColorStop(0.4, 'rgba(30,20,20,0.16)'); gr.addColorStop(1, 'rgba(30,20,20,0)'); q.fillStyle = gr; q.fillRect(0, 0, 4, 64);
    const m = new T.Mesh(new T.PlaneGeometry(30, 0.8).rotateX(-Math.PI / 2), new T.MeshBasicMaterial({ map: new T.CanvasTexture(c), transparent: true, depthWrite: false }));
    m.position.set(0, -0.012, -1.75); strip.add(m);
  }
  const dashes = [];
  for (let i = 0; i < 9; i++) dashes.push(mesh(rbox(1, 0.03, 0.14, 0.015, 2), '#f2f2f2', scene, 0, -0.26, 2.7, false));

  // ---------- Uzak siluet (kubbe, minare, çatılar) ve bulutlar: yavaş kayan katmanlar ----------
  const SKY_L = 16;
  function skylineSeg(seed) {
    const M = Merger(); let x = -SKY_L / 2;
    while (x < SKY_L / 2) {
      const w = 1.2 + hash(seed * 13 + x * 7 | 0, 1) * 1.8, h = 1.6 + hash(seed * 17 + x * 5 | 0, 2) * 2.4, r = hash(seed * 7 + x * 3 | 0, 3);
      M.add(new T.BoxGeometry(w, h, 0.4), r > 0.5 ? '#9fb7cf' : '#adc3d8', x + w / 2, h / 2, 0);
      if (r > 0.8) {                                    // kubbe + minare
        M.add(new T.SphereGeometry(w * 0.42, 18, 10, 0, Math.PI * 2, 0, Math.PI / 2), '#9fb7cf', x + w / 2, h, 0);
        M.add(new T.CylinderGeometry(0.1, 0.12, h + 2.4, 10), '#adc3d8', x + w + 0.25, (h + 2.4) / 2, 0);
        M.add(new T.ConeGeometry(0.14, 0.5, 10), '#9fb7cf', x + w + 0.25, h + 2.65, 0);
      } else if (r < 0.35) M.add(new T.ConeGeometry(w * 0.55, 0.6, 4, 1), '#94accb', x + w / 2, h + 0.3, 0, 0, Math.PI / 4, 0);
      x += w + 0.1;
    }
    return M.build();
  }
  const skyline = new T.Group(); scene.add(skyline);
  curCls = BG;
  const skySegs = [0, 1, 2].map(k => { const m = mesh(share(skylineSeg(k + 1)), vcMatSky, skyline, 0, 0, -13, false); m.receiveShadow = false; return m; });
  const sea = new T.Group(); scene.add(sea);
  {
    const M = Merger();
    M.add(new T.BoxGeometry(60, 2.2, 0.2), '#3f8fc6', 0, 1.1, 0);
    M.add(new T.BoxGeometry(60, 0.08, 0.22), '#bfe4f5', 0, 2.2, 0);
    for (let k = 0; k < 2; k++) {                                   // vapurlar
      const x = -6 + k * 13;
      M.add(new T.BoxGeometry(2.6, 0.45, 0.3), '#ffffff', x, 2.45, 0.05);
      M.add(new T.BoxGeometry(1.6, 0.35, 0.3), '#f3f3f3', x - 0.2, 2.85, 0.05);
      M.add(new T.BoxGeometry(2.6, 0.12, 0.32), '#2b3f63', x, 2.24, 0.06);
      M.add(new T.CylinderGeometry(0.13, 0.15, 0.5, 10), '#d94f3d', x + 0.3, 3.2, 0.05);
      for (let w = 0; w < 5; w++) M.add(new T.BoxGeometry(0.16, 0.12, 0.1), '#2b3f63', x - 0.9 + w * 0.32, 2.85, 0.2);
    }
    for (let k = 0; k < 6; k++) M.add(new T.ConeGeometry(0.5, 0.25, 4), '#e8eef2', -24 + k * 9, 2.1, 0.12);   // martı yok: köpük tepecikleri
    curCls = BG; const m = mesh(M.build(), vcMatSky, sea, 0, 0, -11.5, false); m.receiveShadow = false;
  }
  let sahilK = 0;
  const clouds = new T.Group(); scene.add(clouds);
  const cloudSegs = [0, 1, 2].map(k => {
    const M = Merger();
    for (let c = 0; c < 3; c++) {
      const cx = -SKY_L / 2 + (c + 0.3 + hash(k * 5 + c, 4) * 0.4) * SKY_L / 3, cy = 8.5 + hash(k * 5 + c, 5) * 2;
      for (const [a, b, r] of [[0, 0, 0.7], [-0.7, -0.2, 0.5], [0.75, -0.15, 0.55], [0.3, 0.35, 0.5]]) M.add(sph(r, 1.3, 0.8, 0.6), '#ffffff', cx + a, cy + b, 0);
    }
    const m = mesh(share(M.build()), vcMatSky, clouds, 0, 0, -18, false); m.receiveShadow = false; return m;
  });
  function updateSky(camX, time) {
    sahilK += ((mahalle(camX - 2) === 1 ? 1 : 0) - sahilK) * Math.min(1, frameDt * 1.5);
    sea.position.set(camX, -2.6 * (1 - sahilK), 0); sea.visible = sahilK > 0.01;
    skyline.position.y = -4.5 * sahilK;
    const place = (segs, k) => { const lx = camX * k, off = ((lx % SKY_L) + SKY_L) % SKY_L; segs.forEach((m, i) => { m.position.x = camX - off + (i - 1) * SKY_L; }); };
    place(skySegs, 0.55); place(cloudSegs, 0.8 - 0.02 * 0);
    clouds.position.x = -(time * 0.15) % SKY_L;
  }

  // ---------- Arka evler (her ev tek parça: tepe rengi + birleştirilmiş geometri) ----------
  // Birleştirici: parçaları dünya matrisiyle pişirip tek BufferGeometry yapar (telefonda az çizim çağrısı)
  function Merger() {
    const parts = [], m4 = new T.Matrix4(), q = new T.Quaternion(), e = new T.Euler(), sc = new T.Vector3(1, 1, 1), pv = new T.Vector3();
    return {
      add(geo, color, x, y, z, rx = 0, ry = 0, rz = 0, sx = 1, sy = 1, sz = 1) {
        q.setFromEuler(e.set(rx, ry, rz)); m4.compose(pv.set(x, y, z), q, sc.set(sx, sy, sz));
        const g = (geo.index ? geo.toNonIndexed() : geo.clone()).applyMatrix4(m4);
        const c = new T.Color(color).convertSRGBToLinear(), n = g.attributes.position.count, col = new Float32Array(n * 3);
        for (let i = 0; i < n; i++) { col[i * 3] = c.r; col[i * 3 + 1] = c.g; col[i * 3 + 2] = c.b; }
        parts.push({ p: g.attributes.position.array, n: g.attributes.normal.array, c: col }); g.dispose();
      },
      build() {
        let len = 0; for (const pt of parts) len += pt.p.length;
        const P = new Float32Array(len), N = new Float32Array(len), C = new Float32Array(len);
        let o = 0; for (const pt of parts) { P.set(pt.p, o); N.set(pt.n, o); C.set(pt.c, o); o += pt.p.length; }
        const g = new T.BufferGeometry();
        g.setAttribute('position', new T.BufferAttribute(P, 3)); g.setAttribute('normal', new T.BufferAttribute(N, 3)); g.setAttribute('color', new T.BufferAttribute(C, 3));
        g.computeBoundingSphere(); return g;
      }
    };
  }
  const shade = (hex, k) => '#' + new T.Color(hex).multiplyScalar(k).getHexString();
  const HOUSE_COLS = ['#f2b880', '#f0d78c', '#a7c4a0', '#f2a7a2', '#cbb9dc', '#e8dcc6', '#9fc5d8'];
  const SHUTTER_COLS = ['#3f7d5a', '#2f5d8a', '#8a4b2a', '#5b6f3a'];
  const MAH_HOUSE = [HOUSE_COLS, ['#f6f3ec', '#e6eff5', '#f4ecdc', '#dce9f2', '#ffffff'], ['#eab56f', '#d98e5f', '#f1c98a', '#c97b5a', '#e7a96a', '#f2d28c']];
  const MAH_SHUT = [SHUTTER_COLS, ['#2f6fb0', '#1f5f8a', '#3a8fbf'], ['#6b4226', '#3f7d5a', '#8a4b2a']];
  const litMat = new T.MeshBasicMaterial({ vertexColors: true });
  const houseDefs = []; const houseObjs = new Map();
  function houseDef(i) {
    while (houseDefs.length <= i) {
      const k = houseDefs.length, prev = houseDefs[k - 1];
      const x = prev ? prev.x + prev.w + 0.05 : -10;
      const up = hash(k, 2) > 0.7 ? 2 : 1;   // üst kat sayısı (zemin kat dükkân/kapı)
      const m = mahalle(x + 1.5), HC = MAH_HOUSE[m], SC = MAH_SHUT[m];
      houseDefs.push({ i: k, x, m, w: 2.4 + hash(k, 1) * 1.2, up, h: 2.95 + up * 1.4, col: HC[Math.floor(hash(k, 3) * HC.length)],
        pitched: hash(k, 4) > 0.4, balcony: hash(k, 5) > 0.45, laundry: hash(k, 6) > 0.65, shutters: hash(k, 7) > 0.35,
        shutCol: SC[Math.floor(hash(k, 8) * SC.length)], prop: hash(k, 10), gece: geceAt(x) });
    }
    return houseDefs[i];
  }
  function buildHouse(d) {
    curCls = BG;
    const g = new T.Group(); g.position.set(d.x + d.w / 2, 0, -2.75); scene.add(g);
    const M = Merger(), L = Merger(), F = 0.6;   // F: cephe önü (yerel z); L: ışıklı camlar (gece parlar)
    const cream = '#fbf1dc', dark = shade(d.col, 0.78);
    M.add(rbox(d.w, d.h, 1.2, 0.08), d.col, 0, d.h / 2, 0);
    M.add(rbox(d.w + 0.02, 0.4, 1.24, 0.04), dark, 0, 0.2, 0);                       // kaide
    M.add(rbox(d.w + 0.12, 0.14, 1.34, 0.04), cream, 0, 2.8, 0);                     // zemin kat silmesi
    M.add(rbox(d.w + 0.18, 0.2, 1.4, 0.05), cream, 0, d.h - 0.02, 0);                // saçak silmesi
    // köşe taşları
    for (const sx of [-1, 1]) for (let y = 0.6; y < d.h - 0.3; y += 0.5) M.add(rbox(0.14, 0.2, 1.212, 0.02), shade(d.col, 0.93), sx * (d.w / 2 - 0.07), y, 0);
    const cols = d.w > 3 ? 3 : 2;
    const shopAt = wx => S.shops.some(sh => d.x + d.w / 2 + wx + 0.45 > sh.x - 0.1 && d.x + d.w / 2 + wx - 0.45 < sh.x + sh.w + 0.1);
    for (let f = 0; f <= d.up; f++) for (let k = 0; k < cols; k++) {
      const wx = (k - (cols - 1) / 2) * d.w / cols, wy = f ? 2.95 + (f - 1) * 1.4 + 0.72 : 1.0;
      const r = hash(d.i * 31 + f * 7 + k, 9);
      if (f === 0) {
        if (shopAt(wx)) continue;   // burası dükkânın vitrini
        if (k === 0) {              // kapı: kasa, kanat, basamak, tokmak
          M.add(rbox(0.9, 1.95, 0.08, 0.03), cream, wx, 1.0, F);
          M.add(rbox(0.74, 1.8, 0.08, 0.03), '#6b4226', wx, 0.92, F + 0.03);
          M.add(rbox(0.6, 0.5, 0.05, 0.02), '#5a361e', wx, 1.3, F + 0.07); M.add(rbox(0.6, 0.6, 0.05, 0.02), '#5a361e', wx, 0.55, F + 0.07);
          M.add(sph(0.04), '#e8c27a', wx + 0.25, 0.9, F + 0.1);
          M.add(rbox(1.0, 0.1, 0.3, 0.02), '#b9ad98', wx, 0.05, F + 0.12);
          continue;
        }
      }
      const lit = r > 0.72 - 0.42 * d.gece;
      M.add(rbox(0.7, 0.88, 0.08, 0.03), cream, wx, wy, F);                                   // pencere kasası
      (lit ? L : M).add(rbox(0.54, 0.72, 0.06, 0.02), lit ? '#ffe08a' : '#4f6f8f', wx, wy, F + 0.03);    // cam
      M.add(rbox(0.04, 0.72, 0.04, 0.01), cream, wx, wy, F + 0.06);                          // kayıt
      M.add(rbox(0.54, 0.04, 0.04, 0.01), cream, wx, wy + 0.08, F + 0.06);
      if (!lit) M.add(rbox(0.1, 0.36, 0.02, 0.01), '#8fb3cf', wx - 0.14, wy + 0.08, F + 0.06, 0, 0, -0.5);   // cam parıltısı
      M.add(rbox(0.82, 0.07, 0.2, 0.02), cream, wx, wy - 0.47, F + 0.06);                    // denizlik
      if (d.shutters && f > 0) for (const sx of [-1, 1]) {                                    // panjur
        M.add(rbox(0.28, 0.86, 0.05, 0.02), d.shutCol, wx + sx * 0.5, wy, F + 0.02);
        for (let l = 0; l < 4; l++) M.add(rbox(0.22, 0.03, 0.03, 0.01), shade(d.shutCol, 0.75), wx + sx * 0.5, wy - 0.3 + l * 0.2, F + 0.05);
      }
      if (f > 0 && r < 0.3) {                                                                 // saksı + çiçek
        M.add(rbox(0.6, 0.14, 0.16, 0.03), '#b5523b', wx, wy - 0.37, F + 0.12);
        for (let c = 0; c < 4; c++) M.add(sph(0.06), ['#e63946', '#ff8fab', '#ffd166', '#e63946'][c], wx - 0.21 + c * 0.14, wy - 0.27, F + 0.13);
        for (let c = 0; c < 3; c++) M.add(sph(0.05), '#4f9a4a', wx - 0.14 + c * 0.14, wy - 0.3, F + 0.16);
      }
      if (d.balcony && f > 0 && k === cols - 1) {
        M.add(rbox(1.1, 0.07, 0.45, 0.02), '#9a9a9a', wx, wy - 0.5, F + 0.2);
        for (let b = 0; b < 7; b++) M.add(cap(0.012, 0.3), '#3d3d3d', wx - 0.5 + b * 0.166, wy - 0.3, F + 0.4);
        M.add(rbox(1.1, 0.03, 0.03, 0.01), '#3d3d3d', wx, wy - 0.12, F + 0.4);
        M.add(sph(0.07), '#c0392b', wx - 0.3, wy - 0.38, F + 0.25); M.add(sph(0.06), '#27ae60', wx - 0.15, wy - 0.39, F + 0.25);
      }
      if (f > 0 && k === 0 && hash(d.i, 11) > 0.6) {                                          // klima
        M.add(rbox(0.42, 0.3, 0.22, 0.03), '#eeeeee', wx + 0.48, wy - 0.25, F + 0.1);
        M.add(new T.CylinderGeometry(0.09, 0.09, 0.02, 14), '#9a9a9a', wx + 0.48, wy - 0.25, F + 0.22, Math.PI / 2);
      }
    }
    if (d.laundry) {
      const y = d.h - 0.9;
      M.add(cap(0.008, d.w - 0.3), '#555', 0, y, F + 0.15, 0, 0, Math.PI / 2);
      const cl = ['#e63946', '#f1faee', '#457b9d', '#ffb703'];
      for (let k = 0; k < 4; k++) M.add(rbox(0.26, 0.32, 0.03, 0.01), cl[(k + d.i) % 4], -d.w / 2 + 0.4 + k * (d.w - 0.8) / 3, y - 0.18, F + 0.15);
    }
    if (d.m === 2) {                                                                        // pazar: renkli bayrak dizisi
      const n = Math.round(d.w / 0.28), bc = ['#e63946', '#ffd166', '#2a9d8f', '#457b9d', '#f4a261'];
      M.add(cap(0.008, d.w - 0.1), '#555', 0, 2.62, F + 0.22, 0, 0, Math.PI / 2);
      for (let k = 0; k < n; k++) M.add(G('bayrak', () => new T.ConeGeometry(0.08, 0.17, 3)), bc[(k + d.i) % 5], -d.w / 2 + 0.14 + k * (d.w - 0.28) / Math.max(1, n - 1), 2.52, F + 0.22, Math.PI, 0, 0);
    }
    if (d.m === 1 && !d.laundry) {                                                          // sahil: can simidi
      M.add(G('cansimidi', () => new T.TorusGeometry(0.17, 0.055, 10, 24)), '#e63946', d.w * 0.32, 1.55, F + 0.06);
      for (let k = 0; k < 4; k++) M.add(rbox(0.07, 0.12, 0.13, 0.02), '#ffffff', d.w * 0.32 + Math.cos(k * Math.PI / 2 + 0.78) * 0.17, 1.55 + Math.sin(k * Math.PI / 2 + 0.78) * 0.17, F + 0.06, 0, 0, k * Math.PI / 2 + 0.78);
    }
    const body = mesh(M.build(), vcMat, g, 0, 0, 0);
    { const lg = L.build(); if (lg.attributes.position.count) mesh(lg, litMat, g, 0, 0, 0, false); else lg.dispose(); }
    if (d.pitched) {
      const sh = new T.Shape(); sh.moveTo(-d.w / 2 - 0.2, 0); sh.lineTo(d.w / 2 + 0.2, 0); sh.lineTo(0, 0.8); sh.closePath();
      const geo = new T.ExtrudeGeometry(sh, { depth: 1.4, bevelEnabled: false });
      geo.translate(0, 0, -0.7);
      mesh(geo, '#b5523b', g, 0, d.h + 0.08, 0);
      const ch = mesh(rbox(0.26, 0.5, 0.26, 0.03), '#a0443a', g, d.w * 0.25, d.h + 0.55, -0.1);   // baca
    } else {
      mesh(rbox(d.w + 0.24, 0.24, 1.44, 0.06), '#9c8f7a', g, 0, d.h + 0.12, 0);
      if (d.prop > 0.5) { const dish = mesh(new T.SphereGeometry(0.22, 14, 8, 0, Math.PI * 2, 0, 1.1), '#e8e8e8', g, d.w * 0.25, d.h + 0.45, 0); dish.rotation.x = 1.0; }
    }
    // kaldırım ile bina arası: fener direği ya da saksıda ağaç (dükkân önü değilse)
    const px = d.w * 0.1;
    if (!shopAt(px)) {
      const P2 = Merger(), z = 0.95;   // bina duvarının dibi
      if (d.m === 2 && d.prop >= 0.45) {                                                    // pazar: meyve kasaları
        const fr = ['#e63946', '#f4a261', '#8cc152', '#ffd166'];
        for (let c = 0; c < 2; c++) {
          const cx = px - 0.25 + c * 0.5;
          P2.add(rbox(0.44, 0.26, 0.34, 0.02), '#b98a52', cx, 0.13, z);
          for (let a = 0; a < 3; a++) for (let b = 0; b < 2; b++) P2.add(sph(0.065), fr[(c * 2 + d.i) % 4], cx - 0.13 + a * 0.13, 0.3, z - 0.07 + b * 0.14);
        }
      } else if (d.prop < 0.45) {
        P2.add(new T.CylinderGeometry(0.05, 0.07, 2.4, 10), '#2f3b45', px, 1.2, z);
        P2.add(cap(0.025, 0.4), '#2f3b45', px + 0.2, 2.42, z, 0, 0, Math.PI / 2);
        P2.add(rbox(0.22, 0.28, 0.22, 0.04), '#2f3b45', px + 0.42, 2.28, z);
        P2.add(sph(0.08), '#ffe08a', px + 0.42, 2.2, z);
        P2.add(new T.CylinderGeometry(0.12, 0.14, 0.12, 12), '#2f3b45', px, 0.06, z);
      } else if (d.prop < 0.8) {   // duvar dibinde alçak saksı (amcanın arkasını kalabalıklaştırmasın)
        P2.add(new T.CylinderGeometry(0.2, 0.16, 0.3, 14), '#b5523b', px, 0.15, z);
        for (const [a, b, c, r] of [[0, 0.42, 0, 0.17], [-0.12, 0.36, 0.04, 0.12], [0.13, 0.37, -0.03, 0.12]]) P2.add(sph(r), '#5a9e4b', px + a, b, z + c);
        P2.add(sph(0.05), '#e63946', px + 0.05, 0.55, z + 0.1);
      }
      if (d.m === 2 && d.prop >= 0.45) { curCls = MID; mesh(P2.build(), vcMat, g, 0, 0, 0); curCls = BG; }
      else if (KIT.ready) {
        let e = null;
        if (d.prop < 0.45) { e = kitProp('sokak-direk', 2.7, g, px, 0, z + 0.05); fenerIsik(e); }
        else if (d.prop < 0.6) e = kitProp('pottedPlant', 0.95, g, px, 0, z);
        else if (d.prop < 0.7) e = kitProp('sokak-bank', 0.88, g, px, 0, z + 0.05);
        else if (d.prop < 0.8) e = kitProp('sokak-cop', 0.78, g, px, 0, z);
        if (e) { g.userData.esya = { o: e, x: g.position.x + px, t: 9 }; const ks = d.prop >= 0.6 && d.prop < 0.7 ? 1.1 : 0.55; golge(g, px, z, ks, 0.5); }
      } else if (d.prop < 0.8) { curCls = MID; mesh(P2.build(), vcMat, g, 0, 0, 0); curCls = BG; }
    }
    return g;
  }
  // fenerin camı: bütün direkler aynı malzemeyi paylaşır, akşam olunca yanar
  let fenerM = null;
  function fenerIsik(e) { if (e) e.traverse(m => { if (m.isMesh && m.material.name === 'cam') { if (!fenerM) { fenerM = m.material; fenerM.emissive = new T.Color('#ffcf6a'); } fenerM.emissiveIntensity = 0.15 + 1.5 * geceAt(S.camX || 0); } }); }
  // yumuşak temas gölgesi (kenarı eriyen doku)
  let golgeM = null; const golgeG = share(new T.PlaneGeometry(1, 1).rotateX(-Math.PI / 2));
  function golge(p, x, z, w, d) {
    if (!golgeM) {
      const c = document.createElement('canvas'); c.width = c.height = 64; const q = c.getContext('2d'), gr = q.createRadialGradient(32, 32, 4, 32, 32, 32);
      gr.addColorStop(0, 'rgba(0,0,0,0.55)'); gr.addColorStop(0.55, 'rgba(0,0,0,0.3)'); gr.addColorStop(1, 'rgba(0,0,0,0)'); q.fillStyle = gr; q.fillRect(0, 0, 64, 64);
      golgeM = new T.MeshBasicMaterial({ map: new T.CanvasTexture(c), transparent: true, depthWrite: false });
    }
    const m = new T.Mesh(golgeG, golgeM); m.position.set(x, 0.006, z); m.scale.set(w, 1, d); m.renderOrder = -1; p.add(m); return m;
  }
  // savrulan amca sokak eşyasına çarptı mı? çarptıysa eşya sallanır
  function esyaCarp(x, z) {
    if (z > -0.7) return null;
    for (const g of houseObjs.values()) { const e = g.userData.esya; if (e && Math.abs(e.x - x) < 0.55) { e.t = 0; return true; } }
    return null;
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
    for (const g of houseObjs.values()) { const e = g.userData.esya; if (e && e.t < 2) { e.t += frameDt; e.o.rotation.z = Math.sin(e.t * 24) * 0.2 * Math.exp(-3.5 * e.t); } }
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
    mesh(rbox(vw + 0.16, 1.35, 0.1, 0.04), '#fbf1dc', g, vx, 0.95, 0.25);        // vitrin kasası
    mesh(rbox(vw, 1.15, 0.08, 0.03), '#34414f', g, vx, 0.95, 0.28);              // koyu iç mekân: mallar öne çıksın
    mesh(rbox(vw, 0.05, 0.05, 0.01), '#fbf1dc', g, vx, 0.93, 0.34);              // vitrin kaydı
    mesh(rbox(0.12, 0.42, 0.02, 0.01), '#6b8299', g, vx - vw / 2 + 0.16, 1.28, 0.33, false).rotation.z = -0.5;   // cam parıltısı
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
    mesh(rbox(0.45, 0.6, 0.1, 0.04), '#34414f', g, w * 0.3, 1.35, 0.3);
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
    if (KIT.ready) {   // dükkân önü: Kenney tezgâhları
      if (sh.type === 'manav') kitProp('display-fruit', 1.0, g, -w * 0.22, 0, 0.62);
      if (sh.type === 'simit') kitProp('display-bread', 1.05, g, -w * 0.25, 0, 0.62);
      if (sh.type === 'bakkal') kitProp('display-cans', 1.1, g, -w * 0.3, 0, 0.6);
      if (sh.type === 'berber') kitProp('pottedPlant', 0.9, g, -w * 0.38, 0, 0.6);
    }
    if (sh.type === 'manav' && !KIT.ready) {
      for (let k = 0; k < 2; k++) {
        const cx = -w * 0.3 + k * 0.48;
        mesh(rbox(0.42, 0.25, 0.34, 0.03), '#c69c6d', g, cx, 0.13, 0.55);
        for (let j = 0; j < 6; j++) mesh(sph(0.065), k ? '#f39c12' : '#e63946', g, cx - 0.13 + (j % 3) * 0.13, 0.3, 0.48 + Math.floor(j / 3) * 0.13);
      }
    }
    if (sh.type === 'simit' && !KIT.ready) {
      mesh(rbox(0.6, 0.12, 0.4, 0.03), '#c9a36b', g, -w * 0.25, 0.8, 0.55);
      for (const [a, b] of [[-0.25, -0.15], [0.25, -0.15], [-0.25, 0.15], [0.25, 0.15]]) mesh(cap(0.02, 0.7), '#8b5a2b', g, -w * 0.25 + a, 0.4, 0.55 + b);
      for (let k = 0; k < 5; k++) { const t = mesh(new T.TorusGeometry(0.08, 0.03, 8, 16), '#b5651d', g, -w * 0.25 - 0.2 + k * 0.1, 0.9, 0.55); t.rotation.x = Math.PI / 2; }
    }
    if (sh.type === 'kahve') {
      const tx = -w * 0.08;
      if (KIT.ready) {
        kitProp('tableRound', 0.72, g, tx, 0, 0.55);
        kitProp('cup-tea', 0.1, g, tx - 0.15, 0.72, 0.6); kitProp('cup-tea', 0.1, g, tx + 0.15, 0.72, 0.5);
      } else {
        mesh(new T.CylinderGeometry(0.3, 0.3, 0.05, 20), '#8b5a2b', g, tx, 0.72, 0.55);
        mesh(cap(0.03, 0.62), '#6b4226', g, tx, 0.36, 0.55);
        mesh(rbox(0.34, 0.05, 0.24, 0.02), '#d4a373', g, tx, 0.77, 0.55);
        tea(g, tx - 0.2, 0.75, 0.62); tea(g, tx + 0.2, 0.75, 0.48);
      }
      const k2 = KIT.ready ? buildKKeeper('kahve', 1) : buildKeeper('kahve', 1); k2.root.position.set(tx - 0.55, 0, 0.55); g.add(k2.root); o.keepers.push({ rig: k2, fixed: 0.9 });
    }
    const k1 = KIT.ready ? buildKKeeper(sh.type) : buildKeeper(sh.type); k1.root.position.set(kx, 0, 0.55); g.add(k1.root); o.keepers.push({ rig: k1 });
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
      for (const k of o.keepers) (k.rig.kit ? poseKKeeper : poseKeeper)(k.rig, sh.state, sh.react + (k.fixed ? 0.15 : 0), k.fixed ? 0.9 : face);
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
  const puddleMat = toon('#466f84', { roughness: 0.04, metalness: 0.35, envMap: cevre, envMapIntensity: 1.5 }), islakTasMat = new T.MeshBasicMaterial({ color: 0x2f3b42, transparent: true, opacity: 0.42, depthWrite: false }), rippleMat = [0, 1].map(() => new T.MeshBasicMaterial({ color: 0xffffff, transparent: true, opacity: 0.6, depthWrite: false }));
  const suIsikMat = new T.MeshBasicMaterial({ color: 0xe8f7ff, transparent: true, opacity: 0.55, depthWrite: false });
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
    } else if (h.type === 'banana' && KIT.ready) {
      contact(g, h.w / 2, h.w * 1.1, 0.42);
      o.peel = new T.Group(); o.peel.position.set(h.w / 2, 0.0, 0.05); g.add(o.peel);
      kitProp('banana', h.w * 0.3, o.peel, 0, 0, 0, Math.PI / 2 + ((h.seed || 0) % 2 ? 0.3 : -0.3));   // boyu tehlike genişliği kadar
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
      const rm = mesh(blob(h.w * 1.22, 1.32, 0.004), islakTasMat, g, h.w / 2, 0.008, 0, false); rm.userData.ownGeo = true; rm.receiveShadow = false;   // çevresi ıslak koyu taş
      for (let k = 0; k < 2; k++) {   // gök parıltısı: yamuk açık şerit
        const pr = mesh(G('suIsilti', () => new T.CircleGeometry(0.5, 20).rotateX(-Math.PI / 2)), suIsikMat, g, h.w * (0.4 + k * 0.18), 0.0245, -0.16 + k * 0.26, false); pr.scale.set(h.w * (0.16 - k * 0.07), 1, 0.3 - k * 0.14); pr.rotation.y = 0.35; pr.receiveShadow = false;
      }
      o.ripples = [];
      for (let k = 0; k < 2; k++) {
        const rg = new T.Mesh(G('ripple', () => new T.TorusGeometry(0.1, 0.012, 6, 24)), rippleMat[k]);
        rg.rotation.x = Math.PI / 2; rg.position.set(h.w * (0.35 + k * 0.3), 0.026, (k - 0.5) * 0.3); g.add(rg); o.ripples.push(rg);
      }
    } else if (h.type === 'cat' && KIT.ready) {
      o.shadow = contact(g, h.w / 2, h.w * 1.1, 0.62);
      const c = new T.Group(); c.position.set(h.w / 2, 0, 0.05); g.add(c); o.cat = c;
      const cm = kitClone('engel-kedi'); c.add(cm); cm.rotation.y = -0.35 + r() * 0.5; const q = n => cm.getObjectByName(n);
      o.sleepEyes = [q('goz-kapali')]; o.wakeEyes = [q('goz-acik')]; o.wakeEyes[0].visible = false;
      o.kediB = { kafa: q('kafa'), kuyruk: q('kuyruk'), ky: q('kafa').position.y };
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
    } else if (h.type === 'islak') {
      // parlak ıslak zemin + sarı "DİKKAT ISLAK ZEMİN" tabelası (arka kenarda, yolu kapatmaz)
      mesh(G('islakZemin', () => {   // köşeleri yuvarlak, hafif dalgalı su örtüsü (kenarlar tehlike sınırında)
        const sh = new T.Shape();
        for (let i = 0; i <= 64; i++) { const a = i / 64 * Math.PI * 2, c = Math.cos(a), q = Math.sin(a), e = 0.28, k = 1 - 0.03 * (1 + Math.sin(5 * a + 1));
          const x = Math.sign(c) * Math.pow(Math.abs(c), e) * 0.5 * k, y = Math.sign(q) * Math.pow(Math.abs(q), e) * 0.62 * k; i ? sh.lineTo(x, y) : sh.moveTo(x, y); }
        return new T.ExtrudeGeometry(sh, { depth: 0.012, bevelEnabled: false }).rotateX(-Math.PI / 2);
      }), islakMat, g, h.w / 2, 0.003, 0, false).scale.x = h.w;
      if (KIT.g['engel-kova']) { contact(g, h.w / 2 + 0.3, 0.36, 0.36).position.z = -0.72; kitProp('engel-kova', 0.95, g, h.w / 2 + 0.3, 0, -0.72, 0.5); }
      for (let k = 0; k < 3; k++) { const m = mesh(G('islakIz', () => new T.CircleGeometry(0.09, 16).rotateX(-Math.PI / 2)), islakIzMat, g, h.w * (0.25 + k * 0.25), 0.017, -0.3 + k * 0.28, false); m.scale.set(1.6, 1, 0.8); }
      const sg = new T.Group(); sg.position.set(h.w / 2, 0, -0.5); g.add(sg); o.sign = sg;
      for (const sd of [-1, 1]) {
        const pn = new T.Group(); pn.rotation.z = sd * 0.2; sg.add(pn);
        mesh(rbox(0.3, 0.5, 0.024, 0.01), tabelaMat(), pn, sd * 0.06, 0.25, 0).rotation.y = Math.PI / 2;
      }
      mesh(G('tabelaTepe', () => new T.BoxGeometry(0.06, 0.04, 0.05)), '#e0b400', sg, 0, 0.5, 0);
    } else if (h.type === 'top') {
      o.shadow = contact(g, h.w / 2, 0.34, 0.3);
      const b = new T.Group(); b.position.set(h.w / 2, 0.13, 0.05); g.add(b); o.ball = b;
      if (KIT.g['engel-top']) {
        const bt = kitClone('engel-top'); bt.rotation.set(0.5, 0.4, 0.3); b.add(bt);
        bt.traverse(m => { if (m.isMesh && !m.material.envMap) { m.material.envMap = cevre; m.material.envMapIntensity = 0.5; m.material.needsUpdate = true; } });
      } else {
      mesh(G('top', () => new T.SphereGeometry(0.13, 24, 16)), '#f4f4f4', b);
      for (const [rx, ry] of [[0, 0], [Math.PI / 2, 0], [0, Math.PI / 2]]) { const bd = mesh(G('topBant', () => new T.TorusGeometry(0.131, 0.018, 8, 32)), '#e63946', b, 0, 0, 0, false); bd.rotation.set(rx, ry, 0); }
      }
    } else if (h.type === 'guvercin') {
      o.birds = [];
      const n = 3;
      for (let k = 0; k < n; k++) {
        const bx = h.w * (0.2 + 0.6 * k / (n - 1)) + (r() - 0.5) * 0.08, bz = (r() - 0.5) * 0.7;
        const bg = new T.Group(); bg.position.set(bx, 0, bz); bg.rotation.y = r() * Math.PI * 2; bg.scale.setScalar(1.3); g.add(bg);
        if (KIT.g['engel-guvercin']) {
          const m = kitClone('engel-guvercin'); bg.add(m); contact(bg, 0, 0.24, 0.13).position.z = 0;
          const q = n => m.getObjectByName(n), hd = q('kafa');
          o.birds.push({ g: bg, bd: q('govde'), hd, hy: hd.position.y, hx: hd.position.x, wings: [[q('kanat-l'), -1], [q('kanat-r'), 1]], blend: true, ph: r() * 6, vx: (r() - 0.5) * 2, vz: (r() - 0.3) * 1.5 });
          continue;
        }
        const bd = new T.Group(); bg.add(bd);
        mesh(sph(0.075, 1.5, 0.95, 1), '#8d95a8', bd, 0, 0.1, 0);
        mesh(sph(0.04, 1.4, 0.6, 1), '#5f6678', bd, -0.13, 0.11, 0).rotation.z = 0.3;       // kuyruk
        const hd = new T.Group(); hd.position.set(0.09, 0.17, 0); bd.add(hd);
        mesh(sph(0.045), '#7d8597', hd);
        mesh(sph(0.04, 1, 0.8, 1.1), '#5d8f7a', hd, -0.02, -0.04, 0, false);                  // yeşil-mor boyun
        mesh(G('gaga', () => new T.ConeGeometry(0.012, 0.04, 8)), '#3a3a3a', hd, 0.05, -0.005, 0, false).rotation.z = -Math.PI / 2;
        for (const z of [-0.025, 0.025]) mesh(sph(0.009), '#e8571e', hd, 0.03, 0.012, z, false);
        const wings = [];
        for (const sd of [-1, 1]) {
          const wg = new T.Group(); wg.position.set(0, 0.13, sd * 0.05); bd.add(wg);
          mesh(G('kanat', () => new T.BoxGeometry(0.12, 0.012, 0.11)), '#7b8396', wg, -0.01, 0, sd * 0.05, false);
          wings.push([wg, sd]);
        }
        for (const z of [-0.025, 0.025]) mesh(cap(0.006, 0.05), '#d0604a', bd, 0.01, 0.03, z, false);
        o.birds.push({ g: bg, bd, hd, wings, ph: r() * 6, vx: (r() - 0.5) * 2, vz: (r() - 0.3) * 1.5 });
      }
    }
    return o;
  }
  let tabelaM = null;
  function tabelaMat() {
    if (tabelaM) return tabelaM;
    const c = document.createElement('canvas'); c.width = 128; c.height = 200; const x = c.getContext('2d');
    x.fillStyle = '#ffd21f'; x.fillRect(0, 0, 128, 200);
    x.fillStyle = '#111'; x.beginPath(); x.moveTo(64, 18); x.lineTo(112, 100); x.lineTo(16, 100); x.closePath(); x.fill();
    x.fillStyle = '#ffd21f'; x.beginPath(); x.moveTo(64, 34); x.lineTo(100, 93); x.lineTo(28, 93); x.closePath(); x.fill();
    x.fillStyle = '#111'; x.font = '900 46px system-ui,sans-serif'; x.textAlign = 'center'; x.fillText('!', 64, 88);
    x.font = '900 26px system-ui,sans-serif'; x.fillText('ISLAK', 64, 140); x.fillText('ZEMİN', 64, 172);
    const t = new T.CanvasTexture(c); t.colorSpace = T.SRGBColorSpace;
    return (tabelaM = toon('#ffffff', { map: t }));
  }
  const islakMat = toon('#8fb6cb', { roughness: 0.05, metalness: 0.15, envMap: cevre, envMapIntensity: 1.1 });
  const islakIzMat = new T.MeshBasicMaterial({ color: 0xffffff, transparent: true, opacity: 0.45, depthWrite: false });
  // ---------- Simitler (toplanabilir) ----------
  const coinObjs = new Map();
  const simitMat = toon('#c98a3e', { roughness: 0.55, emissive: new T.Color('#3a2000'), emissiveIntensity: 0.35 });
  const susamMat = toon('#fff1cc', { roughness: 0.6 });
  function buildCoin() {
    const g = new T.Group(); curCls = FGF;
    const ring = mesh(G('simit', () => new T.TorusGeometry(0.085, 0.034, 12, 28)), simitMat, g);
    for (let i = 0; i < 10; i++) { const a = i / 10 * Math.PI * 2 + 0.2; const sd = mesh(G('susam', () => new T.SphereGeometry(0.008, 6, 4)), susamMat, ring, Math.cos(a) * 0.085, Math.sin(a) * 0.085, 0.03, false); sd.scale.set(1, 0.6, 0.6); sd.rotation.z = a; }
    mesh(G('simitGolge', () => new T.CircleGeometry(0.09, 16)), new T.MeshBasicMaterial({ color: 0x000000, transparent: true, opacity: 0.18, depthWrite: false }), g, 0, -0.17, 0, false).rotation.x = -Math.PI / 2;
    g.userData.ring = ring;
    scene.add(g); return g;
  }
  function updateCoins(camX, time) {
    const keep = new Set();
    for (const c of S.coins || []) {
      if (c.x > camX + 11 || c.x < camX - 9) continue;
      if (c.got && c.t > 0.5) continue;
      keep.add(c);
      let o = coinObjs.get(c); if (!o) { o = buildCoin(); coinObjs.set(c, o); }
      if (c.got) { const t = c.t; o.position.set(c.x, 0.2 + t * 1.6, 0); o.scale.setScalar(Math.max(0.01, 1 + t * 0.6 - t * t * 4)); o.userData.ring.rotation.y = time * 14; }
      else { o.position.set(c.x, 0.2 + Math.sin(time * 3 + c.x) * 0.03, 0); o.scale.setScalar(1); o.userData.ring.rotation.y = time * 2.2 + c.x; }
    }
    for (const [c, o] of coinObjs) if (!keep.has(c)) { scene.remove(o); coinObjs.delete(c); }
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
      if (o.ball) {
        if (h.hit) { const t = h.hitT; o.ball.position.set(h.w / 2 + t * 4, 0.13 + Math.abs(Math.sin(t * 6)) * 0.7 * Math.max(0, 1 - t), 0.05 - t * 0.8); o.ball.rotation.z = -t * 20; o.shadow.visible = false; }
        else { o.ball.position.x = h.w / 2 + Math.sin(time * 1.3 + h.x) * 0.02; o.ball.rotation.z = -Math.sin(time * 1.3 + h.x) * 0.15; }
      }
      if (o.birds) for (const b of o.birds) {
        if (h.hit) {
          const t = h.hitT;
          b.g.position.y = t * t * 2.2 + t * 1.4; b.g.position.x += b.vx * frameDt; b.g.position.z += b.vz * frameDt;
          b.bd.rotation.z = 0.5; for (const [wg, sd] of b.wings) wg.rotation.x = sd * (0.3 + Math.sin(time * 40 + b.ph) * 0.9);
        } else {
          const pk = Math.max(0, Math.sin(time * 5 + b.ph));                       // gagalama
          if (b.blend) { b.hd.position.y = b.hy - pk * 0.045; b.hd.position.x = b.hx + pk * 0.02; b.hd.rotation.z = -pk * 0.9; b.bd.rotation.z = -pk * 0.3; for (const [wg, sd] of b.wings) wg.rotation.x = sd * 1.2; continue; }   // kanatlar gövdeye yatık
          b.hd.position.y = 0.17 - pk * 0.07; b.hd.position.x = 0.09 + pk * 0.03; b.bd.rotation.z = -pk * 0.35;
        }
      }
      if (o.cat) {
        if (h.hit) {
          const t = h.hitT;
          o.cat.position.set(h.w / 2 + t * 3.5, Math.max(0, 3 * t - 4.9 * t * t), 0.05);
          o.cat.rotation.z = Math.min(0.6, t * 2); if (o.kediB) { o.kediB.kafa.rotation.z = 0.35; o.kediB.kuyruk.rotation.z = -Math.min(1.1, t * 6); }
          o.shadow.visible = false;
          o.sleepEyes.forEach(e => e.visible = false); o.wakeEyes.forEach(e => e.visible = true);
        } else {
          o.cat.scale.y = 1 + Math.sin(time * 2) * 0.03;
          if (o.kediB) {   // uykusunda kuyruğunu oynatır; amca yaklaşınca tek kulağı kalkar gibi başını kıpırdatır
            const yakin = playing && d > 0 && d < 0.9 ? 1 : 0;
            o.kediB.kafa.rotation.z = Math.sin(time * 2 - 0.6) * 0.03 + yakin * 0.08 * Math.max(0, Math.sin(time * 5)); o.kediB.kuyruk.rotation.y = Math.sin(time * 1.1) * 0.06;
          }
        }
      }
    }
    for (const [h, o] of hazObjs) if (!keep.has(h)) { disposeGroup(o.grp); hazObjs.delete(h); }
  }

  // ---------- Amca ----------
  curCls = FG;
  const A = { root: new T.Group(), piv: new T.Group(), ic: new T.Group() }; scene.add(A.piv); A.piv.add(A.ic); A.ic.add(A.root);   // piv: düşerken gövdenin yana dönüşü
  const SKIN = '#f1c27d', SHIRT = '#9cc3e6', VEST = '#6e4526', PANT = '#34445f', PANT_D = '#29364c';
  const faceMat = ownClay(SKIN);
  const bone = (r, len, color) => { const m = mesh(cap(r, len), color, A.root); m.userData.len = len + 2 * r; return m; };
  A.uaF = bone(0.085, 0.15, SHIRT); A.faF = bone(0.072, 0.15, SKIN);
  A.uaB = bone(0.085, 0.15, '#7fa6c9'); A.faB = bone(0.072, 0.15, '#d9a865');
  A.handF = mesh(sph(0.085, 1, 1.1, 0.9), SKIN, A.root); A.handB = mesh(sph(0.085, 1, 1.1, 0.9), '#d9a865', A.root);
  function slipper(dark) {
    const g = new T.Group(); A.root.add(g);
    mesh(sph(0.075, 1.6, 0.6, 0.9), dark ? '#d9a865' : SKIN, g, 0.06, 0.0, 0);
    mesh(rbox(0.32, 0.04, 0.16, 0.018), '#5c3a1c', g, 0.06, -0.06, 0);
    mesh(rbox(0.16, 0.06, 0.17, 0.03), dark ? '#7f5226' : '#9b6530', g, 0.1, -0.005, 0);
    return g;
  }
  // bacaklar fiziksel olarak sabit: 0 = uzak (koyu), 1 = yakın; rol (basan/salınan) her adımda değişir
  A.legs = [
    { th: bone(0.105, 0.28, PANT_D), sh: bone(0.095, 0.3, PANT_D), ft: slipper(true), z: -0.11 },
    { th: bone(0.105, 0.28, PANT), sh: bone(0.095, 0.3, PANT), ft: slipper(false), z: 0.11 }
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
  A.head = new T.Group(); A.root.add(A.head); A.head.scale.setScalar(1.2);   // çizgi film oranı: büyük kafa
  A.face = new T.Group(); A.head.add(A.face);
  const F = A.face;
  mesh(sph(0.23, 1, 1.02, 0.95), faceMat, F);
  mesh(sph(0.095, 1.1, 1, 1), '#e3a06a', F, 0.24, -0.03, 0);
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
    const e = new T.Group(); e.position.set(0.17, 0.07, z * 1.15); F.add(e);
    mesh(sph(0.07, 0.8, 1, 1), clay('#ffffff'), e, 0, 0, 0, false);
    e.userData.pu = mesh(sph(0.04), clay('#1d140d'), e, 0.05, 0, 0, false);
    A.eyes.push(e);
    const b = mesh(cap(0.028, 0.1), '#7a7a7a', F, 0.2, 0.16, z); b.rotation.x = Math.PI / 2; A.brows.push(b);
    const x = new T.Group(); x.position.set(0.21, 0.06, z); F.add(x);
    mesh(cap(0.014, 0.09), '#26221f', x).rotation.x = 0.8; mesh(cap(0.014, 0.09), '#26221f', x).rotation.x = -0.8;
    A.xEyes.push(x);
  }
  A.vein = mesh(new T.TorusGeometry(0.03, 0.009, 6, 12), '#c0392b', F, 0.12, 0.2, 0.12, false);
  const capG = new T.Group(); capG.position.set(-0.02, 0.17, 0); F.add(capG);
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
  // iki elde poşet: önde beyaz market poşeti (pırasa, ekmek), arkada siyah pazar poşeti (domates, biber)
  A.bag = posetYap('beyaz'); scene.add(A.bag);
  A.bag2 = posetYap('siyah'); scene.add(A.bag2);
  A.b2 = { a: 0, v: 0, hx: null, t: null };

  // poşet gövdesi: kutu ızgarası şişkin torbaya bükülür, üstü büzülür, yüzeyi kırışık; köken = tutma noktası
  function posetGeo(seed) {
    return G('poset' + seed, () => {
      const g = new T.BoxGeometry(1, 1, 1, 10, 12, 6), p = g.attributes.position, v = new T.Vector3();
      for (let i = 0; i < p.count; i++) {
        v.fromBufferAttribute(p, i);
        const t = v.y + 0.5, ust = v.y > 0.499;
        let px = v.x * 2, pz = v.z * 2;
        const m = Math.max(Math.abs(px), Math.abs(pz)), l = Math.hypot(px, pz) || 1;
        px = px * 0.45 + px / l * m * 0.55; pz = pz * 0.45 + pz / l * m * 0.55;   // köşeleri yuvarla
        const W = 0.27 * (1 + 0.1 * Math.sin(Math.PI * Math.min(1, t * 1.25))) * (t > 0.78 ? 1 - (t - 0.78) * 1.3 : 1);
        const D = 0.05 + 0.12 * Math.pow(Math.sin(Math.PI * Math.min(1, t * 0.95 + 0.08)), 0.7);
        let y = t * POSET_H;
        if (ust) y -= 0.05 * (1 - Math.min(1, Math.hypot(px, pz)));   // ağız içe çöker, içindekiler görünür
        const kir = 0.006 * Math.sin(37 * v.x + 11 * v.y + seed) * Math.sin(23 * v.y + 13 * v.z + seed * 2)
                  + 0.005 * Math.sin(48 * v.x + seed) * t;               // dikey plastik kırışıkları
        p.setXYZ(i, px * W / 2 * (1 + kir * 4), POSET_TOP - POSET_H + y + kir * 0.6, pz * D / 2 + Math.sign(pz) * kir);
      }
      g.computeVertexNormals(); return g;
    });
  }
  function posetSap(z) {
    return G('posetSap' + z, () => new T.TubeGeometry(new T.CatmullRomCurve3([
      new T.Vector3(-0.085, POSET_TOP - 0.012, z), new T.Vector3(-0.05, -0.045, z * 0.7), new T.Vector3(-0.012, 0.004, z * 0.2),
      new T.Vector3(0.012, 0.004, -z * 0.2), new T.Vector3(0.05, -0.045, z * 0.7), new T.Vector3(0.085, POSET_TOP - 0.012, z)]), 20, 0.011, 6, false));
  }
  function posetYap(tur) {
    const grp = new T.Group(), beyaz = tur === 'beyaz';
    const duz = clay(beyaz ? '#f2f0e8' : '#2a2a2e');
    let yuz = duz;
    if (beyaz) {
      if (!posetBaski) {
        const c = document.createElement('canvas'); c.width = 256; c.height = 256; const x = c.getContext('2d');
        x.fillStyle = '#f2f0e8'; x.fillRect(0, 0, 256, 256);
        x.fillStyle = '#2f6fd0'; x.fillRect(0, 150, 256, 16); x.fillRect(0, 176, 256, 6);
        x.fillStyle = '#d0352f'; x.font = '900 34px system-ui,sans-serif'; x.textAlign = 'center'; x.fillText('TEŞEKKÜRLER', 128, 128);
        const tx = new T.CanvasTexture(c); tx.colorSpace = T.SRGBColorSpace;
        posetBaski = toon('#ffffff', { map: tx, roughness: 0.45 });
      }
      yuz = posetBaski;
    }
    // malzeme sırası: +x, -x, +y, -y, +z (ön), -z (arka)
    const govde = new T.Mesh(posetGeo(beyaz ? 1 : 2), [duz, duz, duz, duz, yuz, yuz]);
    govde.castShadow = true; govde.receiveShadow = true; tag(govde); grp.add(govde);
    for (const z of [0.028, -0.028]) mesh(posetSap(z), duz, grp, 0, 0, 0, false);
    const agiz = POSET_TOP - 0.03, dis = grp.children.length;
    if (beyaz) {
      // pırasa: beyaz sap + yeşil yapraklar, poşetten eğik çıkar
      const pr = new T.Group(); pr.position.set(0.06, agiz - 0.08, 0.01); pr.rotation.z = -0.32; grp.add(pr);
      mesh(cap(0.026, 0.16), '#eef0dc', pr, 0, 0.02, 0);
      mesh(cap(0.024, 0.06), '#b8d68a', pr, 0, 0.14, 0);
      for (const [rz, l] of [[0.25, 0.2], [-0.2, 0.24], [0.05, 0.27]]) { const y = mesh(cap(0.017, l), '#4f9a3c', pr, 0, 0, 0); y.position.set(Math.sin(-rz) * l * 0.5, 0.17 + l * 0.48, 0); y.rotation.z = rz; y.scale.set(1.3, 1, 0.55); }
      // somun ekmek: ucu dışarıda, üstünde çizikler
      const ek = new T.Group(); ek.position.set(-0.05, agiz + 0.02, -0.01); ek.rotation.z = 0.35; grp.add(ek);
      mesh(sph(0.058, 0.9, 1.5, 0.9), '#c47f2e', ek, 0, 0, 0);
      for (const y of [-0.03, 0.01, 0.05]) { const c = mesh(cap(0.008, 0.05), '#f2d29a', ek, 0, y, 0.04, false); c.rotation.z = 1.2; }
    } else {
      for (const [x, z, r] of [[-0.05, 0.01, 0.045], [0.02, -0.02, 0.048], [0.06, 0.025, 0.04]]) {
        mesh(sph(r, 1, 0.85, 1), '#d93a2b', grp, x, agiz + 0.01, z);
        mesh(cap(0.006, 0.012), '#3f7a2c', grp, x, agiz + 0.01 + r * 0.85, z);
      }
      const bb = mesh(cap(0.024, 0.12), '#5aa83a', grp, -0.01, agiz + 0.03, 0.03); bb.rotation.z = 0.9;
      mesh(cap(0.006, 0.02), '#3f7a2c', grp, -0.065, agiz + 0.065, 0.03).rotation.z = 0.9;
    }
    grp.userData.ic = grp.children.slice(dis);
    return grp;
  }
  // arka poşet: kendi sarkacı, elin yatay ivmesiyle sallanır
  function posetSalla(hx, time) {
    const s = A.b2, dt = s.t === null ? 0 : Math.min(0.05, Math.max(0, time - s.t));
    s.t = time;
    if (dt > 0) {
      const vx = s.hx === null ? 0 : (hx - s.hx) / dt;
      s.v += (-40 * s.a - 3.2 * s.v) * dt - (vx - (s.vx || 0)) * 2.2;
      s.vx = vx; s.a = Math.max(-1, Math.min(1, s.a + s.v * dt));
    }
    s.hx = hx;
    return s.a;
  }

  const tmpV = new T.Vector3();
  function setBone(m, a, b, z) {
    const dx = b.x - a.x, dy = b.y - a.y, d = Math.hypot(dx, dy) || 1e-4;
    m.position.set((a.x + b.x) / 2, (a.y + b.y) / 2, z);
    m.rotation.set(0, 0, Math.atan2(dy, dx) - Math.PI / 2);
    m.scale.set(1, d / m.userData.len + 0.15, 1);
  }
  function applyFace(ex, time, strain) {
    const blink = ex === 'calm' && (time % 3.7) < 0.12;
    const squint = ex === 'relief' || ex === 'joy';
    A.eyes.forEach(e => {
      e.visible = ex !== 'dizzy';
      const sy = blink ? 0.08 : ex === 'strain' ? 0.12 : squint ? 0.3 : ex === 'shock' ? 1.4 : 1;
      const s = ex === 'shock' ? 1.3 : 1;
      e.scale.set(1.25 * s, 1.25 * sy * s, 1.25 * s);
      e.userData.pu.position.set(0.05, ex === 'worried' ? -0.035 : 0, 0);
    });
    A.xEyes.forEach(x => x.visible = ex === 'dizzy');
    A.brows.forEach((b, i) => {
      const s = i ? 1 : -1;
      b.position.y = ex === 'shock' ? 0.23 : (ex === 'focus' || ex === 'strain') ? 0.13 : ex === 'worried' ? 0.18 : 0.16;
      b.rotation.set(Math.PI / 2 + (ex === 'focus' ? -0.45 : ex === 'strain' ? 0.5 : ex === 'worried' ? 0.45 : 0) * s, 0, 0);
    });
    A.mouthO.visible = ex === 'shock';
    A.smile.visible = ex === 'relief' || ex === 'joy';
    A.teeth.visible = ex === 'strain';
    A.tongue.visible = ex === 'focus' || ex === 'dizzy';
    A.vein.visible = ex === 'strain';
    A.mus.position.y = -0.1 + (ex === 'strain' ? Math.sin(time * 40) * 0.008 : 0);
    const red = ex === 'strain' ? 0.45 + 0.1 * Math.sin(time * 20) : ex === 'dizzy' ? 0.2 : 0;
    faceMat.color.set(SKIN).lerp(new T.Color('#e8735a'), red);
  }
  // ---------- Düşüş dağınıklığı: terlik fırlar, poşetler elden kaçar, sebze meyve saçılır ----------
  A.uc = []; A.dusRag = null; A.golge = null;
  function sacilanlar() {
    if (A.sacilan) return A.sacilan;
    const L = [], ekle = (f, r) => { const g = new T.Group(); f(g); g.visible = false; scene.add(g); L.push([g, r]); };
    for (let k = 0; k < 4; k++) ekle(g => { mesh(sph(0.046, 1, 0.88, 1), '#d93a2b', g); mesh(cap(0.006, 0.012), '#3f7a2c', g, 0, 0.042, 0); }, 0.042);
    ekle(g => { mesh(cap(0.024, 0.12), '#5aa83a', g).rotation.z = 1.4; }, 0.026);
    ekle(g => { mesh(sph(0.058, 1.6, 0.85, 0.9), '#c47f2e', g); for (const x of [-0.04, 0, 0.04]) mesh(cap(0.007, 0.05), '#f2d29a', g, x, 0.044, 0, false).rotation.x = 1.2; }, 0.05);
    ekle(g => { mesh(cap(0.024, 0.18), '#eef0dc', g).rotation.z = 1.57; for (const a of [-0.2, 0, 0.2]) { const m = mesh(cap(0.016, 0.2), '#4f9a3c', g, 0.2, 0, a * 0.3); m.rotation.set(a, 0, 1.57); } }, 0.028);
    A.corap = mesh(sph(0.068, 1.55, 0.6, 0.85), '#f4efe2', A.root, 0, 0, 0); A.corap.visible = false;
    return (A.sacilan = L);
  }
  function savur(p, time) {
    const dus = (S.mode === 'fall' || S.mode === 'over') && S.rag;
    if (!dus) {
      if (!A.dusRag) return;
      A.dusRag = null; A.uc = []; A.corap.visible = false;
      A.legs.forEach(L => L.ft.visible = true);
      if (A.ucTerlik) { scene.remove(A.ucTerlik); A.ucTerlik = null; }
      for (const [g] of sacilanlar()) g.visible = false;
      for (const b of [A.bag, A.bag2]) { b.rotation.set(0, 0, 0); b.userData.ic.forEach(m => m.visible = true); }
      return;
    }
    if (A.dusRag !== S.rag) {   // ilk kare: fırlat
      A.dusRag = S.rag; A.dusT = time; A.uc = [];
      const list = sacilanlar(), rs = (a, b) => a + Math.random() * (b - a), it = Math.sign(S.rag.vz) || 1;
      const at = (o, x, y, z, vx, vy, vz, r, son) => { o.visible = true; o.position.set(x, y, z); A.uc.push({ o, vx, vy, vz, wx: rs(-9, 9), wz: rs(-12, 12), r, son, yer: false }); };
      const L = A.legs[S.frontIdx], f = L.ft.position;
      if (A.ucTerlik) scene.remove(A.ucTerlik);
      A.ucTerlik = L.ft.clone(); A.ucTerlik.visible = true; scene.add(A.ucTerlik); L.ft.visible = false; A.corapL = L;
      at(A.ucTerlik, f.x, f.y + 0.05, f.z, rs(0.6, 1.8), rs(3.8, 4.8), it * rs(0.2, 0.7), 0.07, 0);
      for (const [b, sd] of [[A.bag, 1], [A.bag2, -1]]) { b.userData.ic.forEach(m => m.visible = false); at(b, b.position.x, b.position.y, b.position.z, rs(0.2, 1.3), rs(1.6, 2.6), sd * rs(0.2, 0.5), 0.12, sd * 1.45); }
      list.forEach(([g, r], i) => { const b = i < 5 ? A.bag2 : A.bag; at(g, b.position.x, b.position.y - 0.05, b.position.z, rs(-0.5, 2.2), rs(1.8, 3.6), rs(-0.9, 0.7), r, null); });
    }
    const dt = Math.min(0.05, Math.max(0, time - A.dusT)); A.dusT = time;
    A.corap.visible = true; const cl = A.corapL.ft; A.corap.position.set(cl.position.x + 0.04, cl.position.y - 0.01, cl.position.z); A.corap.rotation.z = cl.rotation.z;
    for (const u of A.uc) {
      u.vy -= 9.8 * dt; const q = u.o.position;
      q.x += u.vx * dt; q.y += u.vy * dt; q.z += u.vz * dt;
      if (q.z < -1.5) { q.z = -1.5; u.vz = Math.abs(u.vz) * 0.5; } if (q.z > 0.75) { q.z = 0.75; u.vz = -Math.abs(u.vz) * 0.4; }
      if (q.y < u.r) { q.y = u.r; u.yer = true; u.vy = Math.abs(u.vy) > 0.6 ? Math.abs(u.vy) * (u.son === null ? 0.45 : 0.2) : 0; const k = u.son === null ? 0.75 : 0.4; u.vx *= k; u.vz *= k; u.wx *= k; u.wz *= k; }
      if (u.yer && u.son !== null) { const k = Math.min(1, dt * 12); u.o.rotation.z += (u.son - u.o.rotation.z) * k; u.o.rotation.x += (0 - u.o.rotation.x) * k; }
      else if (u.son === null || u.son === 0) { u.o.rotation.x += u.wx * dt; u.o.rotation.z += u.wz * dt; }
      else u.o.rotation.z += (u.son - u.o.rotation.z) * Math.min(1, dt * 5);
    }
  }
  // ayak altı temas gölgeleri: ayak kalktıkça açılıp solar
  function ayakGolge(p) {
    if (!A.golge) A.golge = [0, 1].map(() => golge(scene, 0, 0, 0.42, 0.26));
    A.golge.forEach((m, i) => { const L = A.legs[i], y = Math.max(0, L.ft.position.y - 0.07); m.visible = !p.falling; m.position.x = L.ft.position.x + 0.05; m.position.z = L.z; const k = Math.max(0.01, 1 - y * 3); m.scale.set(0.42 * k, 1, 0.26 * k); });
  }
  // ---------- Altın taş (tam isabet hedefi) ----------
  const altinM = toon('#f2a200', { roughness: 0.28, metalness: 0.35, envMap: cevre, envMapIntensity: 0.9, emissive: new T.Color('#b06a00'), emissiveIntensity: 0.45 });
  const altinIc = toon('#fff6cf', { roughness: 0.3, emissive: new T.Color('#ffd23f'), emissiveIntensity: 0.55 }), altinSon = toon('#a99a7c'), altinHale = new T.MeshBasicMaterial({ color: '#ffe27a', transparent: true, opacity: 0.5, depthWrite: false });
  const hedefObjs = new Map();
  function updateHedef(camX, time) {
    const keep = new Set();
    altinIc.emissiveIntensity = 0.45 + 0.3 * Math.sin(time * 5);
    for (const h of S.hedefler || []) {
      if (h.x > camX + 11 || h.x < camX - 9) continue; keep.add(h);
      let o = hedefObjs.get(h);
      if (!o) {
        const g = new T.Group(); g.position.set(h.x, 0, 0); scene.add(g); curCls = FGF;
        o = { g, tas: mesh(rbox(0.34, 0.05, 0.62, 0.02, 3), altinM, g, 0, 0, 0, false), ic: mesh(rbox(0.17, 0.05, 0.42, 0.02, 3), altinIc, g, 0, 0.012, 0, false), hale: mesh(G('hale', () => new T.RingGeometry(0.42, 0.5, 40).rotateX(-Math.PI / 2)), altinHale, g, 0, 0.03, 0, false) };
        hedefObjs.set(h, o);
      }
      if (h.durum === 1) { const t = h.t; o.g.position.y = 0.05 * Math.max(0, Math.sin(Math.min(1, t * 4) * Math.PI)); o.hale.visible = t < 0.45; o.hale.scale.setScalar(0.6 + t * 4); }
      else if (h.durum === 2) { o.tas.material = o.ic.material = altinSon; o.hale.visible = false; }
      else o.hale.scale.setScalar(0.8 + 0.12 * Math.sin(time * 5));
    }
    for (const [h, o] of hedefObjs) if (!keep.has(h)) { scene.remove(o.g); hedefObjs.delete(h); }
  }
  // ---------- Kovalayan teyze ----------
  const TY = { r: null, z: -0.72 };
  function updateTeyze(time) {
    const z = S.teyze;
    if (!z || S.mode === 'menu') { if (TY.kok) TY.kok.visible = false; return; }
    if (!TY.kok) {
      if (!KIT.ready || !KIT.g['esnaf-teyze']) return;
      curCls = FG;
      const r = TY.r = rigEsnaf('esnaf-teyze');
      TY.kok = new T.Group(); TY.kok.rotation.y = Math.PI / 2; scene.add(TY.kok); TY.kok.scale.setScalar(0.96); TY.kok.add(r.root); r.root.position.y = r.hipY;
      TY.yuz = faceKit(r, r.mouth.z, r.eye.y, r.eye.x, { mouthY: r.eye.y - r.mouth.y + 0.012, es: 0.9, brows: r.brows, mouth: r.mouth });
      TY.yuz.sweat.forEach(m => m.visible = false);
      const t = TY.terlik = new T.Group(); r.hands['arm-right'].add(t); t.position.set(-0.05, 0.02, 0);
      mesh(rbox(0.3, 0.03, 0.12, 0.014), '#e0457b', t, -0.1, 0, 0); mesh(rbox(0.11, 0.05, 0.13, 0.022), '#ffd1e0', t, -0.17, 0.03, 0);
      TY.g = golge(TY.kok, 0, 0, 0.75, 0.75);
    }
    const r = TY.r, f = z.yuru * 6.5, son = S.mode !== 'play', yur = son && !z.vur && S.fallT > 1 ? 0 : 1;
    TY.kok.visible = true; { const ara = Math.max(0, Math.min(1, (S.feet[1 - S.frontIdx] - z.x - 0.6) / 1.4)); if (S.mode === 'play') TY.z = -0.7 - 0.7 * ara; }
    TY.kok.position.set(z.x, 0, TY.z);
    const q = (k, a) => { r.b[k].quaternion.copy(r.b[k].userData.q0); if (a) r.b[k].rotateX(a); };
    const sn = Math.sin(f) * yur;
    q('leg-left', -sn * 0.2); q('leg-right', sn * 0.2); q('knee-left', Math.max(0, sn) * 0.75); q('knee-right', Math.max(0, -sn) * 0.75);   // küçük adım: bacak eteği delmesin
    r.root.position.y = r.hipY + Math.abs(Math.cos(f)) * 0.035 * yur;
    q('torso', 0.12 * yur); r.b.torso.rotateZ(Math.sin(f) * 0.07 * yur); q('head', -0.08);
    let aR = [0.35, 2.55 + Math.sin(time * 11) * 0.25], aL = [0.9 + sn * 0.4, 0.35], ex = 'focus';
    if (z.vur) { const t = Math.min(1, z.vur / 0.14); aR = z.vur < 0.6 ? [0.3 + 1.4 * t, 2.7 - 2.2 * t] : [0.2, 2.6 + Math.sin(time * 9) * 0.2]; ex = z.vur < 0.6 ? 'focus' : 'joy'; }
    else if (son) { aL = [0.5, 0.9]; ex = 'joy'; }
    aimArm(r.b['arm-right'], -1, aR[0], aR[1]); aimArm(r.b['arm-left'], 1, aL[0], aL[1]);
    TY.yuz.mouthO.visible = !!z.soz && ex !== 'joy' && Math.sin(time * 16) > -0.2; TY.yuz.teeth.visible = false;
    faceExpr(TY.yuz, ex, time, TY.yuz.eyeY);
  }
  function updateAmca(p, ex, time) {
    A.piv.position.set(p.hip.x, p.hip.y, p.z || 0); A.piv.rotation.set(p.roll || 0, p.yaw || 0, 0, 'YXZ'); A.ic.position.set(-p.hip.x, -p.hip.y, 0);
    A.root.visible = KIT.ready || S.mode !== 'menu';   // menüde modeller gelene kadar yedek çizim görünmesin
    A.legs.forEach((L, i) => {
      const f = i === S.frontIdx;
      const knee = f ? p.kneeF : p.kneeB, ank = f ? p.ankF : p.ankB;
      setBone(L.th, p.hip, knee, L.z); setBone(L.sh, knee, ank, L.z);
      L.ft.position.set(ank.x, ank.y, L.z); L.ft.rotation.z = f ? p.footAngF : p.footAngB;
    });
    if (A.k) {
      updateKAmca(p, ex, time);
      A.stars.forEach((s, k) => {
        s.visible = ex === 'dizzy';
        const a = time * 4 + k * 2.1;
        s.position.set(p.head.x, p.head.y, 0); A.ic.localToWorld(s.position);
        s.position.x += Math.cos(a) * 0.35; s.position.y += 0.45; s.position.z += Math.sin(a) * 0.35;
        s.rotation.set(0, a, 0);
      });
      ayakGolge(p); savur(p, time);
      return;
    }
    setBone(A.uaB, p.shoulder, p.elbowB, -0.31); setBone(A.faB, p.elbowB, p.handB, -0.31);
    setBone(A.uaF, p.shoulder, p.elbowF, 0.31); setBone(A.faF, p.elbowF, p.handF, 0.31);
    A.handF.position.set(p.handF.x, p.handF.y, 0.31); A.handB.position.set(p.handB.x, p.handB.y, -0.31);
    const ta = Math.atan2(p.neck.x - p.hip.x, p.neck.y - p.hip.y);
    A.torso.position.set(p.hip.x, p.hip.y, 0); A.torso.rotation.z = -ta;
    const ha = Math.atan2(p.head.x - p.neck.x, p.head.y - p.neck.y);
    A.head.position.set(p.head.x + Math.sin(ha) * 0.05, p.head.y + Math.cos(ha) * 0.05, 0); A.head.rotation.set(0, 0, -ha);
    A.face.rotation.y = p.falling ? -0.3 : -0.8;   // yüz biraz kameraya dönük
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
    A.bag.position.set(p.handF.x, p.handF.y, 0.42);   // bacağın (z 0.11) önünde dursun
    A.bag.rotation.z = Math.max(-1, Math.min(1, Math.atan2(b.x - p.handF.x, p.handF.y - b.y) * 0.8));
    A.bag2.position.set(p.handB.x, p.handB.y, -0.33);
    A.bag2.rotation.z = posetSalla(p.handB.x, time);
  }


  // ---------- Kenney modelleri (CC0, modeller.js içinde gömülü) ----------
  // Yüklenene kadar eski çizim görünür; hazır olunca amca, esnaf, muz, kedi ve sokak eşyaları modellerle değişir.
  const KIT = { ready: false, g: {}, fit: {} };
  let frameDt = 1 / 60;
  function kitLoad() {
    const src = window.MODELLER;
    if (!T.GLTFLoader) return;
    if (!src) { setTimeout(kitLoad, 60); return; }   // modeller.js async yüklenir: menü beklemeden çizilir
    const L = new T.GLTFLoader(); if (T.MeshoptDecoder) L.setMeshoptDecoder(T.MeshoptDecoder);
    const names = Object.keys(src);
    Promise.all(names.map(n => new Promise(res => {
      try {
        const bin = Uint8Array.from(atob(src[n]), c => c.charCodeAt(0));
        L.parse(bin.buffer, '', g => {
          g.scene.traverse(m => { if (m.geometry) shared.add(m.geometry); if (m.material) m.material.userData.kit = true; });
          KIT.g[n] = g; res();
        }, e => { console.warn('model yüklenemedi', n, e); res(); });
      } catch (e) { console.warn('model', n, e); res(); }
    }))).then(() => { if (KIT.g.amca || KIT.g['character-male-b']) kitReady(); });
  }
  // kopya: iskeletli modeller kendi kemikleriyle kopyalanır
  function kitClone(n) {
    const g = KIT.g[n]; if (!g) return null;
    const o = T.SkeletonUtils.clone(g.scene);
    o.traverse(m => { if (m.isMesh) { m.castShadow = true; m.receiveShadow = true; if (m.isSkinnedMesh) m.frustumCulled = false; } });
    return o;
  }
  // eşya: tabanı y=0'da, x-z ortalı, yüksekliği h metre olacak şekilde ölçeklenir
  function kitProp(n, h, parent, x = 0, y = 0, z = 0, ry = 0) {
    const o = kitClone(n); if (!o) return null;
    let f = KIT.fit[n];
    if (!f) { const b = new T.Box3().setFromObject(o), s = b.getSize(new T.Vector3()), c = b.getCenter(new T.Vector3()); f = KIT.fit[n] = { sy: s.y, cx: c.x, cz: c.z, minY: b.min.y }; }
    const k = h / f.sy, inner = new T.Group(); inner.add(o);
    o.scale.setScalar(k); o.position.set(-f.cx * k, -f.minY * k, -f.cz * k);
    inner.position.set(x, y, z); inner.rotation.y = ry; parent.add(inner);
    return inner;
  }
  // renk değişimi: ortak palet dokusu 8×4 renk kutusu; UV'yi başka kutuya kaydır
  function recolor(o, meshName, pairs) {
    o.traverse(m => {
      if (!m.isMesh || (meshName && m.name !== meshName)) return;
      m.geometry = m.geometry.clone();
      const uv = m.geometry.attributes.uv;
      for (let i = 0; i < uv.count; i++) {
        const u = uv.getX(i), v = uv.getY(i), c = Math.floor(u * 8), r = Math.floor(v * 4);
        for (const [sc, sr, dc, dr] of pairs) if (c === sc && r === sr) { uv.setXY(i, u + (dc - sc) / 8, v + (dr - sr) / 4); break; }
      }
      uv.needsUpdate = true;
    });
  }
  function bonesOf(o) { const b = {}; o.traverse(m => { if (m.isBone) b[m.name] = m; }); return b; }
  // kol yönü: a = ileri salınım (0 aşağı, + ileri), phi = yana açılma (0 yanında, π/2 yatay, >π/2 havada)
  const KV = new T.Vector3(), KQ = new T.Quaternion(), REST_L = new T.Vector3(1, 0, 0), REST_R = new T.Vector3(-1, 0, 0);
  function aimArm(bone, side, a, phi) {
    KV.set(side * Math.sin(phi), -Math.cos(phi) * Math.cos(a), Math.cos(phi) * Math.sin(a)).normalize();
    KQ.setFromUnitVectors(side > 0 ? REST_L : REST_R, KV);
    bone.quaternion.copy(KQ).multiply(bone.userData.q0);
  }
  // dokudaki göz yerini (palet kutusu 3,3) kafa ağından ölç: yeni gözler tam oraya oturur
  function eyeSpot(o) {
    const head = o.getObjectByName('head-mesh'); if (!head) return null;
    o.updateMatrixWorld(true);
    const uv = head.geometry.attributes.uv, v = new T.Vector3();
    const pts = [];
    for (let i = 0; i < uv.count; i++) {
      if (Math.floor(uv.getX(i) * 8) !== 3 || Math.floor(uv.getY(i) * 4) !== 3) continue;
      head.getVertexPosition(i, v); pts.push(v.clone());
    }
    if (!pts.length) return null;
    // aynı kutuda bıyık altı ağız çizgisi de var: yalnız üst yarı (gözler)
    const y0 = Math.min(...pts.map(p => p.y)), y1 = Math.max(...pts.map(p => p.y)), eyes = pts.filter(p => p.y > (y0 + y1) / 2);
    const avg = f => eyes.reduce((s, p) => s + f(p), 0) / eyes.length;
    return { x: avg(p => Math.abs(p.x)), y: avg(p => p.y), z: Math.max(...eyes.map(p => p.z)), h: y1 - y0 };
  }
  function rigKenney(n, scale, colorPairs) {
    const o = kitClone(n);
    const eye = eyeSpot(o);
    if (colorPairs) for (const [mn, pairs] of colorPairs) recolor(o, mn, pairs);
    const b = bonesOf(o);
    for (const k in b) b[k].userData.q0 = b[k].quaternion.clone();
    o.scale.setScalar(scale);
    const torso = b.torso.position.clone();   // kalça (gövde kemiği) modelin neresinde
    o.position.set(-torso.x * scale, -torso.y * scale, -torso.z * scale);
    const root = new T.Group(); root.add(o);
    // el uçları (poşetler buraya asılır)
    const hands = {};
    for (const [nm, side] of [['arm-left', 1], ['arm-right', -1]]) {
      const h = new T.Object3D(); h.position.set(side * 0.13, -0.01, 0).applyQuaternion(b[nm].userData.q0.clone().invert()); b[nm].add(h); hands[nm] = h;
    }
    // kafa ölçüsü (bağlama noktası: kafa kemiği)
    const head = o.getObjectByName('head-mesh');
    let hb = null;
    if (head && head.computeBoundingBox) { o.updateMatrixWorld(true); head.computeBoundingBox(); hb = head.boundingBox.clone(); }
    if (eye) { const hp = b.torso.position.y + b.head.position.y, hz = b.torso.position.z + b.head.position.z; eye.y -= hp; eye.z -= hz; }
    return { o, root, b, hands, hb, scale, headMesh: head, eye };
  }
  // yüz eklentileri (kafa kemiğine bağlı): kaşlar, şaşkın ağız, dişler, ter
  function faceKit(rig, front, eyeY, eyeX, opt) {
    const f = new T.Group(); rig.b.head.add(f);
    const dk = '#2b2420', s = 1 / rig.scale;
    const F = { grp: f, brows: [], sweat: [] };
    for (const side of [-1, 1]) { const br = mesh(rbox(0.055, 0.012, 0.012, 0.005), dk, f, side * eyeX, eyeY + 0.035, front + 0.004, false); F.brows.push(br); }
    F.mouthO = mesh(sph(0.022, 1, 1.25, 0.4), '#3a1414', f, 0, eyeY - 0.07, front + 0.003, false);
    F.teeth = mesh(rbox(0.05, 0.016, 0.01, 0.004), '#ffffff', f, 0, eyeY - 0.06, front + 0.006, false);
    for (let k = 0; k < 3; k++) F.sweat.push(mesh(sph(0.012, 0.8, 1.3, 0.8), '#8fd3ff', f, 0, 0, 0, false));
    if (opt && opt.brows) { F.brows.forEach(b => f.remove(b)); F.brows = opt.brows; }
    if (opt && opt.mouth) for (const m of [F.mouthO, F.teeth]) { m.position.y = opt.mouth.y; m.position.z = opt.mouth.z + 0.012; }
    if (opt) { opt.front = front; const e = rig.eye; faceDetail(F, f, e ? e.z : front, e ? e.y : eyeY, e ? e.x : eyeX, opt); F.eyeY = e ? e.y : eyeY; }
    return F;
  }
  // canlı yüz: karikatür gözler (kırpar, bakar, sevinçte ^^ olur), gür kaşlar, burun, yanak, açık gülüş
  const eyeWhite = toon('#fbfbf6', { roughness: 0.35 }), pupilM = toon('#1c1714', { roughness: 0.3 }), shineM = new T.MeshBasicMaterial({ color: '#ffffff' });
  const gulusM = toon('#4a1515', { side: T.DoubleSide }), dilM = toon('#e35d6a', { side: T.DoubleSide });
  const cheekM = new T.MeshBasicMaterial({ color: '#ff8c8c', transparent: true, opacity: 0.55, depthWrite: false });
  function faceDetail(F, f, front, eyeY, eyeX, opt) {
    const z = front + 0.004;
    F.eyes = []; F.happy = [];
    for (const side of [-1, 1]) {
      const e = new T.Group(); e.position.set(side * eyeX, eyeY, z); f.add(e);
      mesh(sph(0.038, 0.95, 1.1, 0.34), eyeWhite, e, 0, 0, 0, false);
      const pu = new T.Group(); e.add(pu);
      mesh(sph(0.019, 1, 1.1, 0.4), pupilM, pu, 0, 0, 0.01, false);
      mesh(sph(0.0065), shineM, pu, 0.007, 0.008, 0.017, false);
      e.userData.pu = pu; F.eyes.push(e);
      // sevinç gözü: ters U çizgi
      const h = mesh(G('mutluGoz', () => new T.TorusGeometry(0.026, 0.0075, 6, 14, Math.PI)), pupilM, f, side * eyeX, eyeY - 0.008, z + 0.004, false);
      h.visible = false; F.happy.push(h);
    }
    if (!opt.brows) F.brows.forEach((b, i) => { b.scale.set(1.45, 1.9, 1.3); b.material = clay(opt.brow || '#2b2420'); b.position.x = (i ? 1 : -1) * eyeX; b.position.z = z + 0.008; });
    F.es = opt.es || 1;
    if (F.es !== 1) { F.happy.forEach(h => h.scale.setScalar(F.es)); }
    if (opt.nose) F.nose = mesh(sph(0.032, 1, 0.82, 0.85), opt.nose, f, 0, eyeY - 0.045, z + 0.02, false);
    F.cheeks = [-1, 1].map(side => mesh(sph(0.026, 1.15, 0.75, 0.2), cheekM, f, side * (eyeX + 0.03), eyeY - 0.05, z + 0.002, false));
    // açık gülüş: koyu yarım ay + üst dişler + dil
    F.grin = new T.Group(); F.grin.position.set(0, eyeY - opt.mouthY, opt.front + (opt.mouthZ || 0.008)); f.add(F.grin);
    const gm = mesh(G('gulus', () => new T.CircleGeometry(0.042, 18, Math.PI, Math.PI)), gulusM, F.grin, 0, 0, 0, false); gm.scale.y = 0.8;
    mesh(G('gulusDis', () => new T.PlaneGeometry(0.06, 0.012)), clay('#ffffff'), F.grin, 0, -0.006, 0.001, false);
    mesh(G('gulusDil', () => new T.CircleGeometry(0.018, 12, Math.PI, Math.PI)), dilM, F.grin, 0, -0.022, 0.001, false);
    F.grin.visible = false;
  }
  // göz/kaş/ağız ifadesi (Kenney yüzü)
  function faceExpr(F, ex, time, eyeY, blinkSeed = 0) {
    if (!F.eyes) return;
    const blink = (ex === 'calm' || ex === 'focus' || ex === 'worried') && ((time + blinkSeed) % 3.3) < 0.11;
    const joy = ex === 'joy' || ex === 'relief';
    F.eyes.forEach((e, i) => {
      e.visible = !joy && ex !== 'dizzy';
      const sy = blink ? 0.1 : ex === 'strain' ? 0.22 : ex === 'focus' ? 0.75 : ex === 'shock' ? 1.25 : 1;
      const sc = ex === 'shock' ? 1.2 : 1;
      e.scale.set(sc * F.es, sy * sc * F.es, F.es);
      // göz bebeği: önce yola (sağa), endişede aşağı, şokta küçülür
      e.userData.pu.position.set(ex === 'worried' ? 0.004 : 0.006, ex === 'worried' ? -0.01 : ex === 'focus' ? -0.004 : 0.002, 0);
      e.userData.pu.scale.setScalar(ex === 'shock' ? 0.7 : 1);
    });
    F.happy.forEach(h => h.visible = joy);
    F.cheeks.forEach(c => { c.visible = joy || ex === 'strain'; c.scale.setScalar(ex === 'joy' ? 1.15 : 1); });
    F.grin.visible = ex === 'joy';
    if (F.grin.visible) F.grin.scale.set(1, 0.85 + 0.25 * Math.abs(Math.sin(time * 9)), 1);
    F.brows.forEach((b, i) => {
      const sd = i ? 1 : -1;
      b.rotation.z = (ex === 'worried' || ex === 'shock' ? 0.4 : ex === 'strain' || ex === 'focus' ? -0.35 : ex === 'joy' ? 0.15 : 0) * sd;
      b.position.y = (b.userData.y0 !== undefined ? b.userData.y0 - 0.045 : eyeY) + (ex === 'shock' ? 0.07 : ex === 'joy' ? 0.06 + 0.008 * Math.sin(time * 12) : ex === 'worried' ? 0.052 : ex === 'strain' ? 0.036 : 0.045);
    });
  }
  // Blender'da modellenen klasik Türk amcası (araclar/amca-blender.py): eklem düğümleri torso/head/arm-*,
  // el uçları, göz/ağız yerleri; bacak, paça ve terlik ayrı parçalar (oyunun bacak hareketi uzatır)
  // nicemlenmiş (int16) öznitelikleri float'a çevir: dönüşüm uygulanınca kırpılmasın
  function deq(geo) {
    for (const k in geo.attributes) {
      const a = geo.attributes[k]; if (a.array instanceof Float32Array && !a.normalized) continue;
      const s = a.itemSize, arr = new Float32Array(a.count * s), get = ['getX', 'getY', 'getZ', 'getW'];
      for (let i = 0; i < a.count; i++) for (let j = 0; j < s; j++) arr[i * s + j] = a[get[j]](i);
      geo.setAttribute(k, new T.BufferAttribute(arr, s));
    }
    return geo;
  }
  function centered(node, root) {   // parçayı kökün uzayına taşı, geometriyi merkezle
    const out = [];
    root.updateMatrixWorld(true);
    const inv = new T.Matrix4().copy(root.matrixWorld).invert();
    node.traverse(m => { if (m.isMesh) { const g = deq(m.geometry.clone()).applyMatrix4(new T.Matrix4().multiplyMatrices(inv, m.matrixWorld)); out.push([g, m.material]); } });
    return out;
  }
  function partGroup(parts) {   // geometri iki bacakta ortak: kaydırma rigAmca'da bir kez yapılır
    const g = new T.Group();
    for (const [geo, mt] of parts) { const m = new T.Mesh(geo, mt); m.castShadow = true; m.receiveShadow = true; g.add(m); }
    A.root.add(g); return g;
  }
  function rigAmca() {
    const o = kitClone('amca'); if (!o) return null;
    const n = k => o.getObjectByName(k);
    const b = { torso: n('torso'), head: n('head'), 'arm-left': n('arm-left'), 'arm-right': n('arm-right') };
    for (const k in b) b[k].userData.q0 = b[k].quaternion.clone();
    b.head.scale.multiplyScalar(1.22);   // oyunda kafa daha büyük: telefonda yüz okunsun
    const legs = n('legs'); legs.parent.remove(legs);
    const root = new T.Group(); root.add(o);
    o.position.copy(b.torso.position).negate();   // kalça kökte
    const eL = n('eye-left').position, mo = n('mouth').position;
    const rig = { o, root, b, hands: { 'arm-left': n('hand-left'), 'arm-right': n('hand-right') }, scale: 1, headMesh: n('head-mesh'), eye: { x: Math.abs(eL.x), y: eL.y, z: eL.z }, mouth: mo.clone(), own: true };
    // kasket ayrı grup (sevinçte zıplar)
    const capG = new T.Group(); b.head.add(capG);
    for (const k of ['cap-crown', 'cap-band', 'cap-brim', 'cap-button']) { const m = n(k); if (m) capG.add(m); }
    rig.cap = capG;
    // modelin kaşları: kendi merkezinde döner
    root.updateMatrixWorld(true);
    rig.brows = ['brow0', 'brow1'].map(k => {
      const m = n(k), c = new T.Box3().setFromObject(m).getCenter(new T.Vector3());
      const pv = new T.Group(); b.head.add(pv); b.head.worldToLocal(c); pv.position.copy(c); pv.updateMatrixWorld(true); pv.attach(m);
      pv.userData.y0 = pv.position.y; return pv;
    });
    // bacak parçaları
    const nl = k => legs.getObjectByName(k);
    const th = centered(nl('leg-thigh'), legs), sh = [...centered(nl('leg-shin'), legs), ...centered(nl('leg-hem'), legs)], sl = centered(nl('slipper'), legs);
    const ctr = parts => { const bb = new T.Box3(); parts.forEach(([g]) => { g.computeBoundingBox(); bb.union(g.boundingBox); }); return bb; };
    const tb = ctr(th), shb = ctr(centered(nl('leg-shin'), legs));
    const mv = (parts, c) => parts.forEach(([g]) => g.translate(-c.x, -c.y, -c.z));
    mv(th, tb.getCenter(new T.Vector3())); mv(sh, shb.getCenter(new T.Vector3())); mv(sl, nl('slipper').position);
    rig.legParts = { th, sh, sl, len: tb.max.y - tb.min.y };
    return rig;
  }
  function kitReady() {
    KIT.ready = true;
    if (KIT.g.amca && useAmca()) return kitReadyCommon();
    // amca: Kenney "mini karakter" (kel, sakallı); sakal griye, gömlek açık maviye
    const s = 1.75;
    const r = A.k = rigKenney('character-male-b', s, [['head-mesh', [[0, 2, 7, 3], [3, 3, 2, 2]]], ['body-mesh', [[7, 2, 1, 1], [0, 2, 3, 3]]]]);
    r.root.rotation.y = Math.PI / 2;   // yürüme yönü +x
    A.ic.add(r.root);
    r.b['leg-left'].scale.setScalar(0.001); r.b['leg-right'].scale.setScalar(0.001);   // kısa bacaklar gizli: bacaklar oyunun kendi çizimi
    // kafa malzemesi ayrı: zorlanınca kızarır
    if (r.headMesh) { r.headMesh.material = r.headMesh.material.clone(); A.kHeadMat = r.headMesh.material; A.kHeadBase = A.kHeadMat.color.clone(); }
    const hb = r.hb, hp = r.b.head.position;
    const top = hb ? hb.max.y - (r.b.torso.position.y + hp.y) : 0.33, front = hb ? hb.max.z - (r.b.torso.position.z + hp.z) : 0.14;
    const wid = hb ? (hb.max.x - hb.min.x) : 0.3, dep = hb ? (hb.max.z - hb.min.z) : 0.28;
    A.kTop = top; A.kFront = front;
    // kasket: Kenney'nin köşeli tarzında yassı şapka + siperlik
    const capG = new T.Group(); capG.position.set(0, top - 0.035, -0.005); r.b.head.add(capG);
    const capM = ownClay('#55585e');
    mesh(rbox(wid * 0.66, 0.06, dep * 0.86, 0.022), capM, capG, 0, 0.02, -0.01);
    mesh(rbox(wid * 0.6, 0.03, dep * 0.76, 0.012), capM, capG, 0, 0.055, -0.02);
    mesh(rbox(wid * 0.56, 0.016, 0.075, 0.007), '#46484d', capG, 0, -0.002, dep * 0.43 + 0.02).rotation.x = 0.14;
    mesh(sph(0.01), '#46484d', capG, 0, 0.072, -0.02);
    A.kFace = faceKit(r, front, top * 0.5, wid * 0.2, { brow: '#eeeeea', nose: '#e39a78', mouthY: 0.088 });
    A.kCap = capG; A.kCapY = capG.position.y; A.kJoy = 0;
    // eski üst gövde gizli
    for (const m of [A.torso, A.head, A.uaF, A.faF, A.uaB, A.faB, A.handF, A.handB]) m.visible = false;
    // bacaklar Kenney renginde (kot mavisi)
    A.legs.forEach((L, i) => { const c = i ? '#4f74c8' : '#41609f'; L.th.material = clay(c); L.sh.material = clay(c); });
    kitReadyCommon(true);
  }
  function useAmca() { return true; }
  // kostüm: modeldeki malzemeleri ada göre boyar; fes ayrı şekil
  let costumeWant = null;
  function costume(c) {
    costumeWant = c;
    const r = A.k; if (!r || !r.own) return;
    const set = (names, cols, metal) => r.o.traverse(m => {
      if (!m.isMesh || !m.material) return;
      const i = names.indexOf(m.material.name); if (i < 0) return;
      if (!m.userData.ownMat) { m.material = m.material.clone(); m.userData.ownMat = true; }
      m.material.color.set(cols[Math.min(i, cols.length - 1)]);
      m.material.metalness = metal ? 0.65 : 0; m.material.roughness = metal ? 0.3 : (m.userData.r0 ?? (m.userData.r0 = m.material.roughness));
    });
    // bacak parçaları ayrı gruplarda (iki bacak ortak malzeme)
    const setLegs = (names, cols, metal) => A.legs.forEach(L => L.ft.traverse(m => {
      if (!m.isMesh) return; const i = names.indexOf(m.material.name); if (i < 0) return;
      m.material.color.set(cols[Math.min(i, cols.length - 1)]); m.material.metalness = metal ? 0.65 : 0; m.material.roughness = metal ? 0.3 : 0.55;
    }));
    set(['kasket', 'kasket-koyu'], c.kasket.renk);
    set(['yelek', 'yelek-kenar'], c.yelek.renk);
    setLegs(['deri', 'deri-koyu'], c.terlik.renk, c.terlik.metal);
    const fes = c.kasket.id === 'fes';
    if (fes && !r.fes) {
      r.fes = new T.Group(); r.cap.add(r.fes);
      const fm = toon('#c0272d', { roughness: 0.8 });
      const body = new T.Mesh(new T.CylinderGeometry(0.115, 0.15, 0.2, 28), fm); body.position.set(0, 0.36, 0.0); body.castShadow = true; r.fes.add(body);
      const top = new T.Mesh(new T.CircleGeometry(0.115, 28), fm); top.rotation.x = -Math.PI / 2; top.position.set(0, 0.461, 0); r.fes.add(top);
      const ip = new T.Mesh(new T.CylinderGeometry(0.006, 0.006, 0.13, 6), toon('#1c1c1c')); ip.position.set(0.07, 0.42, -0.06); ip.rotation.z = 0.6; r.fes.add(ip);
      const pus = new T.Mesh(new T.ConeGeometry(0.025, 0.08, 10), toon('#1c1c1c')); pus.position.set(0.11, 0.35, -0.08); r.fes.add(pus);
    }
    if (r.fes) r.fes.visible = fes;
    r.cap.children.forEach(m => { if (m !== r.fes) m.visible = !fes; });
  }
  function kitReadyCommon(kenney) {
    if (!kenney) {
      const r = A.k = rigAmca();
      r.root.rotation.y = Math.PI / 2;   // yürüme yönü +x
      A.ic.add(r.root);
      if (r.headMesh) { r.headMesh.material = r.headMesh.material.clone(); A.kHeadMat = r.headMesh.material; A.kHeadBase = A.kHeadMat.color.clone(); }
      A.kTop = r.eye.y + 0.2; A.kFront = r.eye.z;
      A.kFace = faceKit(r, r.mouth.z, r.eye.y, r.eye.x, { mouthY: r.eye.y - r.mouth.y + 0.012, es: 0.9, brows: r.brows, mouth: r.mouth });
      A.kCap = r.cap; A.kCapY = 0; A.kJoy = 0;
      setTimeout(() => costumeWant && costume(costumeWant), 0);
      for (const m of [A.torso, A.head, A.uaF, A.faF, A.uaB, A.faB, A.handF, A.handB]) m.visible = false;
      // bacaklar: modelin pantolon ve terlik parçaları
      const P = r.legParts;
      A.legs.forEach(L => {
        L.th.visible = L.sh.visible = L.ft.visible = false;
        L.th = partGroup(P.th); L.th.userData.len = P.len;
        L.sh = partGroup(P.sh); L.sh.userData.len = P.len;
        L.ft = partGroup(P.sl);
      });
    }
    // yapılmış nesneleri yeniden kur
    houseShops = null;
    for (const [sh, o] of shopObjs) { disposeGroup(o.grp); shopObjs.delete(sh); }
    for (const [h, o] of hazObjs) { disposeGroup(o.grp); hazObjs.delete(h); }
    // her engel türünün ortak parçalarını şimdi bir kez kur: ilk karşılaşmada takılma olmasın
    for (const type of ['crack', 'banana', 'puddle', 'cat', 'islak', 'top', 'guvercin']) disposeGroup(buildHazard({ x: -100, w: 0.5, type, seed: 1 }).grp);
  }
  const KP = new T.Vector3();
  function updateKAmca(p, ex, time) {
    const r = A.k;
    const ta = Math.atan2(p.neck.x - p.hip.x, p.neck.y - p.hip.y);
    r.root.position.set(p.hip.x, p.hip.y + 0.02, 0);
    r.b.torso.quaternion.copy(r.b.torso.userData.q0); r.b.torso.rotateX(ta);
    const ha = Math.atan2(p.head.x - p.neck.x, p.head.y - p.neck.y);
    r.b.head.quaternion.copy(r.b.head.userData.q0); r.b.head.rotateX(Math.max(-0.6, Math.min(0.6, ha - ta)));
    const flap = p.flap || 0, jit = (p.flapW || 0) * 0.3 * flap;
    const ang = h => Math.atan2(h.x - p.shoulder.x, p.shoulder.y - h.y) - ta;
    const aF = ang(p.handF), aB = ang(p.handB);
    // yakın kol (kameraya dönük) = arm-right; uzak = arm-left
    aimArm(r.b['arm-right'], -1, aF * (1 - 0.8 * flap), 0.2 + flap * (2.3 + jit));
    // sevinç: uzak kol (poşetli) havada sallanır, kasket zıplar, gövde hoplar
    A.kJoy += ((ex === "joy" ? 1 : 0) - A.kJoy) * 0.15;
    const jw = A.kJoy * (1 - flap);
    const wa = aB * (1 - 0.8 * flap) * (1 - jw) + 0.35 * jw, wp = 0.2 + flap * (2.3 - jit) + jw * (2.3 + Math.sin(time * 15) * 0.4);
    aimArm(r.b['arm-left'], 1, wa, wp);
    if (jw > 0.01) {
      r.root.position.y += Math.abs(Math.sin(time * 11)) * 0.03 * jw;
      r.b.head.rotateZ(Math.sin(time * 7) * 0.12 * jw);
    }
    A.kCap.position.y = A.kCapY + jw * Math.max(0, Math.sin(time * 11)) * 0.06;
    A.kCap.rotation.x = -jw * Math.max(0, Math.sin(time * 11)) * 0.25;
    // yüz
    const F = A.kFace;
    F.mouthO.visible = ex === 'shock' || ex === 'dizzy';
    F.teeth.visible = ex === 'strain';
    faceExpr(F, ex, time, F.eyeY);
    F.sweat.forEach((s, k) => {
      s.visible = ex === 'strain' || ex === 'worried';
      const t = (time * 1.6 + k * 0.33) % 1;
      s.position.set((k - 1) * 0.1, A.kTop * 0.8 - t * 0.15, A.kFront - 0.04);
    });
    if (A.kHeadMat) A.kHeadMat.color.copy(A.kHeadBase).lerp(new T.Color('#ff8f80'), ex === 'strain' ? 0.45 + 0.1 * Math.sin(time * 20) : ex === 'dizzy' ? 0.2 : 0);
    if (A.dusRag) return;   // düşerken poşetler elden fırlar (savur)
    // iki poşet Kenney ellerine: önde sarkaç (S.bag), arkada kendi sarkacı
    r.hands['arm-right'].getWorldPosition(KP);
    const b = S.bag || { x: p.handF.x, y: p.handF.y - 0.24 };
    A.bag.position.set(KP.x, KP.y + 0.02, KP.z + 0.04);
    A.bag.rotation.z = Math.max(-1, Math.min(1, Math.atan2(b.x - p.handF.x, p.handF.y - b.y) * 0.8));
    r.hands['arm-left'].getWorldPosition(KP);
    A.bag2.position.set(KP.x, KP.y + 0.02, KP.z - 0.02);
    A.bag2.rotation.z = posetSalla(KP.x, time);
  }

  // esnaf: Kenney karakteri, iskeletle pozlanır
  const KEEPER_MODEL = { bakkal: 'character-male-e', manav: 'character-male-a', kahve: 'character-male-d', simit: 'character-male-f', berber: 'character-male-d' };
  // Blender esnafı (araclar/esnaf-blender.py): amca ile aynı düğümler + leg-*/knee-* (oturunca bükülür)
  function rigEsnaf(n) {
    const o = kitClone(n); if (!o) return null;
    const q = k => o.getObjectByName(k);
    const b = {};
    for (const k of ['torso', 'head', 'arm-left', 'arm-right', 'leg-left', 'leg-right', 'knee-left', 'knee-right']) { b[k] = q(k); b[k].userData.q0 = b[k].quaternion.clone(); }
    const root = new T.Group(); root.add(o);
    o.position.copy(b.torso.position).negate();
    root.updateMatrixWorld(true);
    const brows = ['brow0', 'brow1'].map(k => {
      const m = q(k), c = new T.Box3().setFromObject(m).getCenter(new T.Vector3());
      const pv = new T.Group(); b.head.add(pv); b.head.worldToLocal(c); pv.position.copy(c); pv.updateMatrixWorld(true); pv.attach(m);
      pv.userData.y0 = pv.position.y; return pv;
    });
    const eL = q('eye-left').position;
    return { o, root, b, hands: { 'arm-left': q('hand-left'), 'arm-right': q('hand-right') }, scale: 1, headMesh: q('head-mesh'),
      eye: { x: Math.abs(eL.x), y: eL.y, z: eL.z }, mouth: q('mouth').position.clone(), brows, hipY: b.torso.position.y, legY: b.torso.position.y + b['leg-left'].position.y };
  }
  function buildEKeeper(type, en) {
    const r = rigEsnaf(en);
    const rig = { root: new T.Group(), type, k: r, kit: true, blend: true };
    rig.sitting = type === 'bakkal' || type === 'kahve';
    rig.turn = new T.Group(); rig.root.add(rig.turn);
    rig.body = new T.Group(); rig.turn.add(rig.body);
    rig.body.add(r.root);
    if (rig.sitting) {
      kitProp('chair', 0.95, rig.turn, 0, 0, -0.12, 0);
      // kalça eklemi oturak hizasında; uyluk öne, baldır aşağı
      r.root.position.set(0, 0.5 + (r.hipY - r.legY), -0.08);
      for (const sd of ['left', 'right']) { r.b['leg-' + sd].rotateX(-Math.PI / 2); r.b['knee-' + sd].rotateX(Math.PI / 2); }
    } else r.root.position.set(0, r.hipY, 0);
    rig.face = faceKit(r, r.mouth.z, r.eye.y, r.eye.x, { mouthY: r.eye.y - r.mouth.y + 0.012, es: 0.9, brows: r.brows, mouth: r.mouth });
    rig.top = r.eye.y + 0.2;
    const hand = r.hands['arm-right'];
    if (type === 'berber') {
      rig.scis = new T.Group(); hand.add(rig.scis);
      rig.blades = [mesh(rbox(0.2, 0.025, 0.03, 0.01), clay('#9aa5b1'), rig.scis, 0.1, 0, 0), mesh(rbox(0.2, 0.025, 0.03, 0.01), clay('#9aa5b1'), rig.scis, 0.1, 0, 0)];
    }
    if (type === 'kahve' && en === 'esnaf-kahve') kitProp('cup-tea', 0.09, hand, 0.02, -0.02, 0);
    return rig;
  }
  function buildKKeeper(type, variant = 0) {
    const en = 'esnaf-' + (type === 'kahve' && variant ? 'kahve2' : type);
    if (KIT.g[en]) return buildEKeeper(type, en);
    const ks = 1.9;
    const n = type === 'kahve' && variant ? 'character-male-f' : KEEPER_MODEL[type];
    const r = rigKenney(n, ks);
    const rig = { root: new T.Group(), type, k: r, kit: true };
    rig.sitting = type === 'bakkal' || type === 'kahve';
    rig.turn = new T.Group(); rig.root.add(rig.turn);
    rig.body = new T.Group(); rig.turn.add(rig.body);
    rig.body.add(r.root);
    const legLen = r.b.torso.position.y * ks;
    if (rig.sitting) {
      kitProp('chair', 0.95, rig.turn, 0, 0, -0.12, 0);
      rig.hipY = 0.5; r.root.position.set(0, rig.hipY, -0.05);
      for (const nm of ['leg-left', 'leg-right']) { r.b[nm].quaternion.copy(r.b[nm].userData.q0); r.b[nm].rotateX(-Math.PI / 2); }
      // oturunca bacak yerden kalkar: kısa bacak için ayak ucu yere değmez, sorun değil (Kenney oranı)
    } else { rig.hipY = legLen; r.root.position.set(0, legLen, 0); }
    const hb = r.hb, top = hb ? hb.max.y - (r.b.torso.position.y + r.b.head.position.y) : 0.33;
    const front = hb ? hb.max.z - (r.b.torso.position.z + r.b.head.position.z) : 0.14;
    rig.face = faceKit(r, front, top * 0.5, (hb ? hb.max.x - hb.min.x : 0.3) * 0.2);
    rig.top = top;
    if (type === 'berber') {
      rig.scis = new T.Group(); r.hands['arm-right'].add(rig.scis); rig.scis.scale.setScalar(1 / ks);
      rig.blades = [mesh(rbox(0.2, 0.025, 0.03, 0.01), clay('#9aa5b1'), rig.scis, 0.1, 0, 0), mesh(rbox(0.2, 0.025, 0.03, 0.01), clay('#9aa5b1'), rig.scis, 0.1, 0, 0)];
    }
    if (type === 'simit') { const sg = new T.Group(); sg.scale.setScalar(1 / ks); r.hands['arm-right'].add(sg); kitProp('donut', 0.07, sg, 0, -0.05, 0); }
    if (type === 'kahve' && !variant) { const cg = new T.Group(); cg.scale.setScalar(1 / ks); r.hands['arm-right'].add(cg); kitProp('cup-tea', 0.09, cg, 0, -0.02, 0); }
    return rig;
  }
  function poseKKeeper(rig, state, t, faceSign) {
    const r = rig.k;
    rig.turn.rotation.y = faceSign * 0.5;
    rig.body.position.set(0, 0, 0); r.root.rotation.set(0, 0, 0);
    r.b.head.quaternion.copy(r.b.head.userData.q0);
    let aR = [0.15, 0.25], aL = [0.1, 0.25], mouth = false, brow = 0;
    if (state === 'greet') { aR = [0.3, 2.7 + Math.sin(t * 14) * 0.35]; }
    else if (state === 'warn') { aR = [1.4, 0.4]; aL = [1.3, 0.4]; mouth = true; brow = 0.4; }
    else if (state === 'shock') { rig.body.position.y = Math.max(0, Math.sin(Math.min(t, 0.5) / 0.5 * Math.PI)) * 0.3; aR = [0.2, 2.8]; aL = [0.2, 2.8]; mouth = true; brow = 0.5; }
    else if (state === 'laugh') { rig.body.position.x = Math.sin(t * 30) * 0.02; r.b.head.rotateZ(0.2 + Math.sin(t * 22) * 0.08); aR = [0.6, 0.5]; aL = [0.6, 0.5]; mouth = true; brow = -0.2; }
    else if (state === 'clap') { const c = Math.abs(Math.sin(t * 12)); aR = [1.3, 0.35 + 0.3 * c]; aL = [1.3, 0.35 + 0.3 * c]; mouth = true; }
    else {
      rig.body.position.y = Math.sin(t * 2) * 0.006;
      if (rig.type === 'berber') { aR = [1.2, 0.3]; rig.blades[0].rotation.y = 0.3 * Math.abs(Math.sin(t * 8)); rig.blades[1].rotation.y = -0.3 * Math.abs(Math.sin(t * 8)); }
      if (rig.type === 'simit') aR = [0.9, 0.3];
      if (rig.type === 'kahve') aR = [1.1, 0.3];
    }
    aimArm(r.b['arm-right'], -1, aR[0], aR[1]);
    aimArm(r.b['arm-left'], 1, aL[0], aL[1]);
    rig.face.mouthO.visible = mouth && state !== 'laugh' && state !== 'clap'; rig.face.teeth.visible = false;
    rig.face.sweat.forEach(s => s.visible = false);
    if (rig.blend) {   // canlı göz: kırpar, sevinçte ^^ olur
      const ex = state === 'greet' || state === 'laugh' || state === 'clap' ? 'joy' : state === 'shock' ? 'shock' : state === 'warn' ? 'worried' : 'calm';
      faceExpr(rig.face, ex, t + rig.root.id * 0.7, rig.face.eyeY);
      return;
    }
    rig.face.brows.forEach((b, i) => { b.rotation.z = brow * (i ? 1 : -1); b.position.y = rig.top * 0.5 + 0.035 + Math.max(0, brow) * 0.04; });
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
  function resize(w, h) {
    W = w; H = h; renderer.setSize(w, h, false);
    camera.aspect = w / h;
    // dar (dikey) ekranda görüş alanını genişlet: amca ve önündeki yol sığsın
    camera.fov = w / h < 0.75 ? CAM.fov + (0.75 - w / h) * 40 : CAM.fov;
    camera.updateProjectionMatrix();
  }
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
    resize(W, H);
    scene.traverse(o => { if (o.material) o.material.needsUpdate = true; });
  }

  const ink = null;   // son işlem yok: doğrudan modern 3D çizim

  // gün saati: gök, ışık rengi/şiddeti, gece ışıklı pencereler (2 m'de bir güncellenir)
  let gunKey = -1;
  const gc6 = [0, 1, 2, 3, 4, 5].map(() => new T.Color());
  const hx = c => '#' + c.getHexString();
  function updateGun(x) {
    x = Math.max(0, x) % GUN_L; const key = Math.round(x / 2); if (key === gunKey) return; gunKey = key;
    let i = 0; while (i < GUN.length - 2 && x > GUN[i + 1][0]) i++;
    const a = GUN[i], b = GUN[i + 1], t = Math.min(1, Math.max(0, (x - a[0]) / (b[0] - a[0])));
    for (let j = 0; j < 6; j++) gc6[j].lerpColors(gunRenk[i][j], gunRenk[i + 1][j], t);
    paintSky(hx(gc6[0]), hx(gc6[1]), hx(gc6[2]));
    hemi.color.copy(gc6[3]); hemi.groundColor.copy(gc6[4]); hemi.intensity = a[6] + (b[6] - a[6]) * t;
    sun.color.copy(gc6[5]); sun.intensity = a[8] + (b[8] - a[8]) * t;
    const g = geceAt(x);
    rim.intensity = 0.55 + 0.5 * g;
    vcMatSky.color.setScalar(1 - 0.55 * g);
    litMat.color.setScalar(0.85 + 0.5 * g); if (fenerM) fenerM.emissiveIntensity = 0.15 + 1.5 * g;
  }

  let lastSeed = -1;
  function render(v) {
    const { pose, ex, time, camX, shake, dt } = v;
    frameDt = Math.min(0.1, dt || 1 / 60);
    autoQuality(dt);
    const sd = Math.floor(time * 8) % 7;
    if (sd !== lastSeed) { seedU.value = sd; lastSeed = sd; }
    updateTiles(camX); updateHouses(camX); updateSky(camX, time); updateGun(camX);
    strip.position.x = camX;
    dashes.forEach((d, i) => { d.position.x = Math.floor(camX / 2) * 2 - 6 + i * 2; });
    const amcaX = pose.hip.x;
    updateShops(camX, time, amcaX);
    updateHazards(camX, time, v.front, S.mode === 'play');
    updateCoins(camX, time); updateHedef(camX, time); updateTeyze(time);
    updateAmca(pose, ex, time);
    updateParticles();
    const sx = shake ? (Math.random() - 0.5) * shake * 0.08 : 0, sy = shake ? (Math.random() - 0.5) * shake * 0.08 : 0;
    // menüde amcaya yakın vitrin kamerası (kostüm ekranı açıkken amca üst yarıda); oyunda yumuşakça oyun açısına geçer
    const mt = S.mode === 'menu' ? 1 : 0;
    menuK += (mt - menuK) * Math.min(1, (dt || 1 / 60) * 2.5);
    ekranK += ((S.ekran ? 1 : 0) - ekranK) * Math.min(1, (dt || 1 / 60) * 5);
    // düşüşte kamera yaklaşır; bitiş ekranı açılınca öyle kalır
    dusK += ((S.mode === 'fall' || S.mode === 'over' ? 1 : 0) - dusK) * Math.min(1, (dt || 1 / 60) * 6);
    const M = { ahead: 4.6 + 0.9 * ekranK, up: 1.3 + 0.3 * ekranK, side: 0.6, lookAhead: 0.1, lookUp: 1.3 - 1.0 * ekranK, lookZ: 0, fov: 34 };
    const yk = S.mode === 'fall' || S.mode === 'over' ? Math.max(0, pose.hip.y - 0.75) * 0.62 : 0; izleY += (yk - izleY) * Math.min(1, (dt || 1 / 60) * 9);
    const D = { ahead: 5.1 + izleY * 0.8, up: 2.4, side: 1.9, lookAhead: 0.1, lookUp: 0.75 + izleY, lookZ: -0.25, fov: 36 };
    const c = {}; for (const k in M) { c[k] = CAM[k] + (D[k] - CAM[k]) * dusK; c[k] += (M[k] - c[k]) * menuK; }
    const fv = W / H < 0.75 ? c.fov + (0.75 - W / H) * 40 : c.fov;
    if (Math.abs(fv - camera.fov) > 0.01) { camera.fov = fv; camera.updateProjectionMatrix(); }
    camera.position.set(camX + c.ahead + sx, c.up + sy, c.side);
    camera.lookAt(camX + c.lookAhead, c.lookUp, c.lookZ);
    sun.position.set(camX + 5, 9, 5); sun.target.position.set(camX + 0.5, 0, -0.5);
    if (ink) ink.render(); else renderer.render(scene, camera);
  }
  let menuK = 1, ekranK = 0, dusK = 0, izleY = 0;
  const pv = new T.Vector3();
  function project(x, y, z = 0) {
    pv.set(x, y, z).project(camera);
    return [(pv.x + 1) / 2 * W, (1 - pv.y) / 2 * H];
  }
  const legs = () => A.legs.map(L => L.ft).map(m => ({ x: m.position.x, y: m.position.y, z: m.position.z }));
  kitLoad();
  return { dbgGeos: () => { const m = new Map(); scene.traverse(o => { if (o.geometry) m.set(o.geometry.uuid, o.geometry.type + (shared.has(o.geometry) ? '*' : '') + ':' + (o.name || (o.parent && o.parent.name) || '')); }); return [...m.entries()]; }, dbgLegs: () => A.legs.map(L => [L.th, L.sh, L.ft].map(o => { const b = new T.Box3().setFromObject(o); return [b.min.toArray().map(v => +v.toFixed(2)), b.max.toArray().map(v => +v.toFixed(2)), o.children.length, +o.scale.y.toFixed(2), +o.rotation.z.toFixed(2)]; })).concat([[A.k.legParts.len]]), dbgHaz: () => [...hazObjs].map(([h, o]) => { const b = new T.Box3().setFromObject(o.grp); return [h.type, h.x.toFixed(2), b.min.toArray().map(v => v.toFixed(2)).join(','), b.max.toArray().map(v => v.toFixed(2)).join(','), o.cat ? o.cat.children.length : '-']; }), kitReady: () => KIT.ready, cam: o => { Object.assign(CAM, o || {}); resize(W, H); return CAM; }, costume, info: () => ({ geo: renderer.info.memory.geometries, tex: renderer.info.memory.textures, calls: renderer.info.render.calls, tris: renderer.info.render.triangles, objs: (() => { let n = 0; scene.traverse(() => n++); return n; })() }), render, project, resize, teyzeZ: () => TY.z, esyaCarp, isLow: () => low, setLow, inkOn: () => !!ink, legs, keeperZ: SHOP_Z + 0.55, tilesVisible: () => tiles.visible && !tiles.frustumCulled };
};
})();
