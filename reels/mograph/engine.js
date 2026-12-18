// Kod tabanlı hareketli grafik motoru. Tarayıcıda çalışır; window.renderAt(t) her karede çağrılır.
// Her öğe kendi zamanına (at) göre deterministik hesaplanır: aynı t -> aynı kare.
(function () {
  const W = 1080, H = 1920, FPS = 30;
  const clamp = (x, a = 0, b = 1) => Math.max(a, Math.min(b, x));
  const lerp = (a, b, p) => a + (b - a) * p;
  const ease = {
    outCubic: t => 1 - Math.pow(1 - t, 3),
    outQuint: t => 1 - Math.pow(1 - t, 5),
    inCubic: t => t * t * t,
    inOutCubic: t => (t < 0.5 ? 4 * t * t * t : 1 - Math.pow(-2 * t + 2, 3) / 2),
    inOutQuart: t => (t < 0.5 ? 8 * t ** 4 : 1 - Math.pow(-2 * t + 2, 4) / 2),
    outBack: t => { const c1 = 1.70158, c3 = c1 + 1; return 1 + c3 * Math.pow(t - 1, 3) + c1 * Math.pow(t - 1, 2); },
    outElastic: t => (t === 0 || t === 1) ? t : Math.pow(2, -10 * t) * Math.sin((t * 10 - 0.75) * (2 * Math.PI) / 3) + 1,
  };
  const prog = (t, at, dur) => clamp((t - at) / dur);
  const fmt = n => Math.round(n).toLocaleString('tr-TR');
  const el = (tag, cls, html) => { const e = document.createElement(tag); if (cls) e.className = cls; if (html != null) e.innerHTML = html; return e; };
  const esc = s => String(s).replace(/&/g, '&amp;').replace(/</g, '&lt;');
  const rich = s => esc(s).replace(/\*([^*]+)\*/g, '<span class="hl">$1</span>');
  // hareket bulanıklığı: bir önceki kareye göre hız
  const blurFor = (f, t) => Math.min(14, Math.abs(f(t) - f(t - 1 / FPS)) * 0.22);
  // tekrarlanabilir rastgele
  const rnd = seed => () => { seed = (seed * 16807) % 2147483647; return (seed - 1) / 2147483646; };

  const root = document.getElementById('stage');
  const SPEC = window.SPEC;
  const DUR = SPEC.duration;
  const accent = SPEC.accent || '#FACC15';
  document.documentElement.style.setProperty('--accent', accent);
  const updaters = [];

  if (SPEC.shade !== false) root.appendChild(el('div', 'shade'));

  const outAlpha = (t, g) => {
    const end = g.until != null ? g.until : (SPEC.wipe ? DUR - 0.55 : DUR + 1);
    return 1 - ease.inCubic(prog(t, end, 0.3));
  };
  const outShift = (t, g) => {
    const end = g.until != null ? g.until : (SPEC.wipe ? DUR - 0.55 : DUR + 1);
    return ease.inCubic(prog(t, end, 0.3));
  };

  // ---------- hikâye tarzı ilerleme çubuğu ----------
  if (SPEC.progress && SPEC.progress.count > 1) {
    const bar = el('div', 'progress');
    const fills = [];
    for (let i = 0; i < SPEC.progress.count; i++) {
      const seg = el('div', 'pseg'); const f = el('div', 'pfill'); seg.appendChild(f); bar.appendChild(seg); fills.push(f);
    }
    root.appendChild(bar);
    const idx = SPEC.progress.index;
    updaters.push(t => fills.forEach((f, i) => {
      f.style.transform = `scaleX(${i < idx ? 1 : i > idx ? 0 : clamp(t / DUR)})`;
    }));
  }

  // ---------- sahne geçiş perdesi (sonda kapanır, sonraki sahnenin başında açılır) ----------
  if (SPEC.wipe) {
    const cols = [accent, '#ffffff', '#0f172a'];
    const panels = cols.map((c, i) => { const p = el('div', 'wipe'); p.style.background = c; p.style.zIndex = 50 + i; root.appendChild(p); return p; });
    const inDur = 0.5, outDur = 0.5;
    const dir = (SPEC.wipe_dir || 1);
    updaters.push(t => panels.forEach((p, i) => {
      // giriş: sahne başında perde sağa kayarak açılır; çıkış: sahne sonunda soldan kapanır
      const pin = SPEC.wipe_in ? ease.inOutQuart(prog(t, 0.02 + (2 - i) * 0.06, inDur)) : 1;
      const pout = ease.inOutQuart(prog(t, DUR - outDur - 0.02 - i * 0.06 + 0.12, outDur - 0.12));
      let x;
      if (pout > 0) x = lerp(-1.35, 0, pout);
      else x = lerp(0, 1.35, pin);
      p.style.transform = `translateX(${x * W * dir}px) skewX(-14deg)`;
      p.style.display = (Math.abs(x) >= 1.34) ? 'none' : 'block';
    }));
  }

  const builders = {
    title(g) {
      const box = el('div', 'title');
      box.style.top = (g.y ?? 0.16) * H + 'px';
      box.style.fontSize = (g.size || 96) + 'px';
      const words = [], bars = [];
      String(g.text).split(/\n/).forEach(line => {
        const ln = el('div', 'line');
        line.split(/(\*[^*]+\*)/).filter(Boolean).forEach(part => {
          const hl = part.startsWith('*') && part.endsWith('*');
          const ws = part.replace(/^\*|\*$/g, '').split(' ').filter(Boolean);
          ws.forEach(w => {
            const mask = el('span', 'wmask');
            const sp = el('span', 'word' + (hl ? ' hlw' : ''), esc(w));
            if (hl) { const b = el('span', 'hlbar'); mask.appendChild(b); bars.push([b, words.length]); }
            mask.appendChild(sp);
            ln.appendChild(mask); ln.appendChild(document.createTextNode(' '));
            words.push(sp);
          });
        });
        box.appendChild(ln);
      });
      root.appendChild(box);
      const at = g.at || 0, step = g.step ?? 0.06;
      return t => {
        const oa = outAlpha(t, g), os = outShift(t, g);
        words.forEach((w, i) => {
          const f = tt => ease.outQuint(prog(tt, at + i * step, 0.5));
          const p = f(t);
          w.style.transform = `translateY(${(1 - p) * 115 - os * 115}%)`;
          w.style.opacity = oa;
          w.style.filter = `blur(${blurFor(tt => f(tt) * 60, t) * 0.5}px)`;
        });
        bars.forEach(([b, wi]) => {
          const p = ease.inOutCubic(prog(t, at + wi * step + 0.25, 0.4));
          b.style.transform = `scaleX(${p})`;
          b.style.opacity = oa;
        });
      };
    },

    stamp(g) {
      const wrap = el('div', 'stampwrap');
      wrap.style.top = (g.y ?? 0.34) * H + 'px';
      const s = el('div', 'stamp', `<div class="st-main">${esc(g.text)}</div>` + (g.sub ? `<div class="st-sub">${esc(g.sub)}</div>` : ''));
      s.style.setProperty('--c', g.color || '#22C55E');
      const ring = el('div', 'shock'); ring.style.borderColor = g.color || '#22C55E';
      wrap.appendChild(ring); wrap.appendChild(s);
      root.appendChild(wrap);
      const at = g.at || 0, rot = g.rotate ?? -8;
      return t => {
        const p = ease.inCubic(prog(t, at, 0.2));
        const hit = prog(t, at + 0.2, 0.5);
        const shake = hit > 0 && hit < 1 ? Math.sin(hit * 40) * 10 * (1 - hit) : 0;
        const oa = outAlpha(t, g);
        s.style.opacity = clamp(prog(t, at, 0.08)) * oa;
        s.style.transform = `translate(-50%, -50%) translate(${shake}px, ${shake * 0.4}px) rotate(${rot}deg) scale(${lerp(3.2, 1, p) * (1 - 0.06 * Math.sin(Math.PI * clamp(hit * 3)))})`;
        s.style.filter = `blur(${(1 - p) * 8}px)`;
        const r = ease.outCubic(prog(t, at + 0.2, 0.6));
        ring.style.opacity = (r > 0 && r < 1 ? 1 - r : 0) * oa;
        ring.style.transform = `translate(-50%, -50%) scale(${0.6 + r * 1.6})`;
      };
    },

    tag(g) {
      const side = g.side || 'left';
      const s = el('div', 'tag ' + side,
        (g.icon ? `<div class="tg-icon"><span>${esc(g.icon)}</span></div>` : '') +
        `<div class="tg-body"><div class="tg-label">${esc(g.label || '')}</div><div class="tg-value">${rich(g.value || '')}</div></div>` +
        `<div class="shine"></div>`);
      s.style.top = (g.y ?? 0.5) * H + 'px';
      root.appendChild(s);
      const shine = s.querySelector('.shine'), icon = s.querySelector('.tg-icon');
      const at = g.at || 0, sign = side === 'left' ? -1 : 1;
      return t => {
        const f = tt => ease.outQuint(prog(tt, at, 0.55));
        const p = f(t);
        const dx = (1 - p) * 1000 * sign + outShift(t, g) * 1000 * -sign;
        s.style.opacity = clamp(prog(t, at, 0.1)) * outAlpha(t, g);
        s.style.transform = `translateX(${dx}px)`;
        s.style.filter = `blur(${blurFor(tt => f(tt) * 1000, t) * 0.25}px)`;
        if (icon) icon.style.transform = `scale(${ease.outBack(prog(t, at + 0.25, 0.4))}) rotate(${(1 - ease.outBack(prog(t, at + 0.25, 0.5))) * -40}deg)`;
        const sh = prog(t, at + 0.5, 0.7);
        shine.style.transform = `translateX(${lerp(-150, 1100, ease.inOutCubic(sh))}px) skewX(-20deg)`;
        shine.style.opacity = sh > 0 && sh < 1 ? 1 : 0;
      };
    },

    counter(g) {
      const s = el('div', 'counter');
      s.style.top = (g.y ?? 0.42) * H + 'px';
      s.innerHTML = `<div class="ct-label">${esc(g.label || '')}</div><div class="ct-value"></div>` + (g.note ? `<div class="ct-note">${esc(g.note)}</div>` : '');
      const cv = el('canvas', 'confetti'); cv.width = W; cv.height = H;
      root.appendChild(cv); root.appendChild(s);
      const ctx = cv.getContext('2d');
      const v = s.querySelector('.ct-value');
      const at = g.at || 0, dur = g.dur || 1.8, pre = g.prefix || '', suf = g.suffix || '';
      const R = rnd(7), parts = [];
      const cols = [accent, '#ffffff', '#22c55e', '#ef4444', '#3b82f6', '#f97316'];
      for (let i = 0; i < 90; i++) parts.push({ a: R() * Math.PI * 2, v: 600 + R() * 1300, c: cols[i % cols.length], r: R() * 6, w: 10 + R() * 12, h: 6 + R() * 8, spin: (R() - 0.5) * 18 });
      const cy = (g.y ?? 0.42) * H + 140;
      return t => {
        const p = ease.outCubic(prog(t, at, dur));
        const a = (g.from || 0) + ((g.to || 0) - (g.from || 0)) * p;
        let txt = pre + fmt(a);
        if (g.to2 != null) txt += ' – ' + fmt((g.from || 0) + (g.to2 - (g.from || 0)) * p);
        v.textContent = txt + suf;
        v.style.filter = p > 0 && p < 1 ? `blur(${(1 - p) * 2}px)` : 'none';
        const pop = prog(t, at - 0.25, 0.4);
        const done = prog(t, at + dur, 0.35);
        const oa = outAlpha(t, g);
        s.style.opacity = clamp(pop * 2) * oa;
        s.style.transform = `translate(-50%, ${outShift(t, g) * 200}px) scale(${(0.6 + 0.4 * ease.outBack(pop)) * (1 + 0.14 * Math.sin(done * Math.PI))})`;
        s.style.boxShadow = `0 24px 70px rgba(0,0,0,.5), 0 0 ${40 + 120 * Math.sin(done * Math.PI)}px ${accent}`;
        ctx.clearRect(0, 0, W, H);
        const ct = t - (at + dur);
        if (ct > 0 && ct < 2.2) {
          parts.forEach(q => {
            const x = W / 2 + Math.cos(q.a) * q.v * ct * 0.55;
            const y = cy + Math.sin(q.a) * q.v * ct * 0.55 + 900 * ct * ct;
            ctx.save(); ctx.globalAlpha = clamp(1.6 - ct) * oa; ctx.translate(x, y); ctx.rotate(q.r + q.spin * ct);
            ctx.fillStyle = q.c; ctx.fillRect(-q.w / 2, -q.h / 2, q.w, q.h); ctx.restore();
          });
        }
      };
    },

    list(g) {
      const s = el('div', 'list');
      s.style.top = (g.y ?? 0.28) * H + 'px';
      const rows = (g.items || []).map(it => {
        const r = el('div', 'li', (it.icon ? `<span class="li-icon">${esc(it.icon)}</span>` : '') + `<span class="li-text">${rich(it.text)}</span>` + (it.value ? `<span class="li-val">${rich(it.value)}</span>` : ''));
        s.appendChild(r); return r;
      });
      root.appendChild(s);
      const at = g.at || 0, gap = g.gap ?? 0.45;
      return t => rows.forEach((r, i) => {
        const f = tt => ease.outQuint(prog(tt, at + i * gap, 0.5));
        const p = f(t);
        r.style.opacity = clamp(prog(t, at + i * gap, 0.1)) * outAlpha(t, g);
        r.style.transform = `translateX(${(1 - p) * -900 + outShift(t, g) * -1100}px)`;
        r.style.filter = `blur(${blurFor(tt => f(tt) * 900, t) * 0.25}px)`;
        const val = r.querySelector('.li-val');
        if (val) val.style.transform = `scale(${ease.outBack(prog(t, at + i * gap + 0.3, 0.35))})`;
      });
    },

    flag(g) {
      const s = el('div', 'flag', esc(g.emoji));
      s.style.top = (g.y ?? 0.3) * H + 'px';
      s.style.fontSize = (g.size || 260) + 'px';
      root.appendChild(s);
      const at = g.at || 0;
      return t => {
        const p = ease.outElastic(prog(t, at, 1.0));
        s.style.opacity = clamp(prog(t, at, 0.1)) * outAlpha(t, g);
        s.style.transform = `translate(-50%, -50%) scale(${p * (1 - outShift(t, g))}) rotate(${Math.sin(t * 2.2) * 5}deg) translateY(${Math.sin(t * 1.7) * 10}px)`;
      };
    },

    cta(g) {
      const s = el('div', 'cta', `<div class="cta-btn">${esc(g.text || 'TAKİP ET')}<div class="shine"></div></div>` + (g.sub ? `<div class="cta-sub">${rich(g.sub)}</div>` : ''));
      s.style.top = (g.y ?? 0.3) * H + 'px';
      root.appendChild(s);
      const shine = s.querySelector('.shine');
      const at = g.at || 0;
      return t => {
        const p = ease.outBack(prog(t, at, 0.5));
        const pulse = t > at + 0.5 ? 1 + 0.05 * Math.sin((t - at) * 7) : 1;
        s.style.opacity = clamp(prog(t, at, 0.15)) * outAlpha(t, g);
        s.style.transform = `translate(-50%, 0) scale(${p * pulse})`;
        const sh = ((t - at - 0.6) % 1.6) / 0.8;
        shine.style.transform = `translateX(${lerp(-200, 900, clamp(sh))}px) skewX(-20deg)`;
      };
    },

    map(g) {
      const box = el('div', 'map');
      const mw = 1000, mh = g.height || 760;
      box.style.top = (g.y ?? 0.22) * H + 'px';
      box.style.height = mh + 'px';
      const A = g.from, B = g.to;
      const latMid = (A.lat + B.lat) / 2;
      const kx = Math.cos(latMid * Math.PI / 180);
      const px = (lon, lat) => [lon * kx, -lat];
      const [ax, ay] = px(A.lon, A.lat), [bx, by] = px(B.lon, B.lat);
      const minx = Math.min(ax, bx), maxx = Math.max(ax, bx), miny = Math.min(ay, by), maxy = Math.max(ay, by);
      const span = Math.max(maxx - minx, (maxy - miny) * mw / mh, 6);
      const cx = (minx + maxx) / 2, cy = (miny + maxy) / 2;
      const sw = span * 1.55, sh = sw * mh / mw;
      const vb = [cx - sw / 2, cy - sh / 2, sw, sh];
      const S = mw / sw;
      let land = '', hi = '';
      (window.WORLD || []).forEach(c => {
        c.polys.forEach(poly => poly.forEach(ring => {
          const d = 'M' + ring.map(([lo, la]) => px(lo, la).map(v => v.toFixed(2)).join(',')).join('L') + 'Z';
          if (c.iso === g.highlight) hi += `<path d="${d}" class="land hi" />`;
          else land += `<path d="${d}" class="land${c.iso === 'TUR' ? ' home' : ''}" />`;
        }));
      });
      const mx = (ax + bx) / 2, my = (ay + by) / 2 - Math.hypot(bx - ax, by - ay) * 0.35;
      const route = `M${ax},${ay} Q${mx},${my} ${bx},${by}`;
      let grid = '';
      for (let gx = Math.floor(vb[0] / 5) * 5; gx < vb[0] + vb[2]; gx += 5) grid += `<line x1="${gx}" y1="${vb[1]}" x2="${gx}" y2="${vb[1] + vb[3]}" />`;
      for (let gy = Math.floor(vb[1] / 5) * 5; gy < vb[1] + vb[3]; gy += 5) grid += `<line x1="${vb[0]}" y1="${gy}" x2="${vb[0] + vb[2]}" y2="${gy}" />`;
      box.innerHTML = `<svg viewBox="${vb.join(' ')}" width="${mw}" height="${mh}">
          <defs><filter id="glow" x="-50%" y="-50%" width="200%" height="200%"><feGaussianBlur stdDeviation="${6 / S}" result="b"/>
            <feMerge><feMergeNode in="b"/><feMergeNode in="SourceGraphic"/></feMerge></filter></defs>
          <g class="grid" style="stroke-width:${1 / S}">${grid}</g>
          <g style="stroke-width:${1.2 / S}">${land}</g>
          <g class="hig" style="stroke-width:${2.5 / S}" filter="url(#glow)">${hi}</g>
          <path d="${route}" class="route-bg" style="stroke-width:${5 / S};stroke-dasharray:${2 / S} ${16 / S}"/>
          <path id="route" d="${route}" class="route" style="stroke-width:${8 / S}" filter="url(#glow)"/>
        </svg>
        <div class="pin a"><div class="pring"></div><div class="dot"></div><div class="pl">${esc(A.name)}</div></div>
        <div class="pin b"><div class="pring"></div><div class="dot"></div><div class="pl">${esc(B.name)}</div></div>
        <div class="plane">✈️</div>
        ${g.info ? `<div class="map-info">${rich(g.info)}</div>` : ''}`;
      root.appendChild(box);
      const route_el = box.querySelector('#route');
      const hig = box.querySelector('.hig');
      const len = route_el.getTotalLength();
      const toPx = (x, y) => [(x - vb[0]) * S, (y - vb[1]) * S];
      const pa = box.querySelector('.pin.a'), pb = box.querySelector('.pin.b'), plane = box.querySelector('.plane');
      const rings = box.querySelectorAll('.pring');
      const info = box.querySelector('.map-info');
      [[pa, ax, ay], [pb, bx, by]].forEach(([p, x, y]) => { const [X, Y] = toPx(x, y); p.style.left = X + 'px'; p.style.top = Y + 'px'; });
      const at = g.at || 0, fly = g.fly || 2.2;
      return t => {
        const oa = outAlpha(t, g);
        const pin = ease.outQuint(prog(t, at, 0.6));
        box.style.opacity = clamp(prog(t, at, 0.25)) * oa;
        box.style.transform = `translateX(-50%) perspective(1400px) rotateX(${(1 - pin) * 25}deg) scale(${0.88 + 0.12 * pin}) translateY(${outShift(t, g) * -300}px)`;
        const p = ease.inOutCubic(prog(t, at + 0.4, fly));
        route_el.style.opacity = p > 0 ? 1 : 0;
        const visible = len * p;
        route_el.style.strokeDasharray = `${visible} ${len}`;
        const pt = route_el.getPointAtLength(visible), pt2 = route_el.getPointAtLength(Math.min(len, visible + 0.5));
        const [X, Y] = toPx(pt.x, pt.y);
        const ang = Math.atan2(pt2.y - pt.y, pt2.x - pt.x) * 180 / Math.PI;
        plane.style.left = X + 'px'; plane.style.top = Y + 'px';
        plane.style.opacity = p > 0 && p < 1 ? 1 : (p >= 1 ? clamp(1 - prog(t, at + 0.4 + fly, 0.3)) : 0);
        plane.style.transform = `translate(-50%,-50%) rotate(${ang + 45}deg) scale(${1 + 0.35 * Math.sin(Math.PI * p)})`;
        pa.style.transform = `translate(-50%,-50%) scale(${ease.outBack(prog(t, at + 0.2, 0.4))})`;
        const arrive = prog(t, at + 0.4 + fly, 0.4);
        pb.style.transform = `translate(-50%,-50%) scale(${ease.outBack(arrive)})`;
        rings.forEach((r, i) => {
          const ph = ((t * 0.9 + i * 0.5) % 1);
          r.style.transform = `translate(-50%,-50%) scale(${0.4 + ph * 2.2})`;
          r.style.opacity = (1 - ph) * (i === 0 ? clamp(prog(t, at + 0.2, 0.3)) : arrive);
        });
        hig.style.opacity = 0.35 + 0.65 * arrive * (0.85 + 0.15 * Math.sin(t * 5));
        if (info) {
          const q = ease.outBack(prog(t, at + 0.6 + fly, 0.45));
          info.style.opacity = clamp(q); info.style.transform = `translateX(-50%) scale(${q})`;
        }
      };
    },
  };

  (SPEC.elements || []).forEach(g => {
    const b = builders[g.type];
    if (!b) throw new Error('Bilinmeyen grafik: ' + g.type);
    updaters.unshift(b(g));  // perde ve ilerleme çubuğu en son çizilsin
  });

  window.renderAt = t => { updaters.forEach(u => u(t)); };
  window.READY = true;
})();
