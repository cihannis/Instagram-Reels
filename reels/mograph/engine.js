// Kod tabanlı hareketli grafik motoru. Tarayıcıda çalışır; window.renderAt(t) her karede çağrılır.
// Her öğe kendi zamanına (at) göre deterministik hesaplanır: aynı t -> aynı kare.
(function () {
  const W = 1080, H = 1920;
  const clamp = (x, a = 0, b = 1) => Math.max(a, Math.min(b, x));
  const ease = {
    outCubic: t => 1 - Math.pow(1 - t, 3),
    inOutCubic: t => (t < 0.5 ? 4 * t * t * t : 1 - Math.pow(-2 * t + 2, 3) / 2),
    outBack: t => { const c1 = 1.70158, c3 = c1 + 1; return 1 + c3 * Math.pow(t - 1, 3) + c1 * Math.pow(t - 1, 2); },
    outElastic: t => (t === 0 || t === 1) ? t : Math.pow(2, -10 * t) * Math.sin((t * 10 - 0.75) * (2 * Math.PI) / 3) + 1,
  };
  const prog = (t, at, dur) => clamp((t - at) / dur);
  const fmt = n => Math.round(n).toLocaleString('tr-TR');
  const el = (tag, cls, html) => { const e = document.createElement(tag); if (cls) e.className = cls; if (html != null) e.innerHTML = html; return e; };
  const esc = s => String(s).replace(/&/g, '&amp;').replace(/</g, '&lt;');
  // *kelime* -> vurgulu
  const rich = s => esc(s).replace(/\*([^*]+)\*/g, '<span class="hl">$1</span>');

  const root = document.getElementById('stage');
  const SPEC = window.SPEC;
  const DUR = SPEC.duration;
  const accent = SPEC.accent || '#FACC15';
  document.documentElement.style.setProperty('--accent', accent);
  const updaters = [];

  // Okunabilirlik için üst/alt karartma
  if (SPEC.shade !== false) {
    root.appendChild(el('div', 'shade'));
  }

  // Genel çıkış: sahne sonunda öğeler hafifçe kaybolur (geçişte üst üste binmesin)
  const outAlpha = (t, g) => {
    const end = g.until != null ? g.until : DUR + 1;
    return 1 - prog(t, end, 0.25);
  };

  const builders = {
    title(g) {
      const box = el('div', 'title');
      box.style.top = (g.y ?? 0.16) * H + 'px';
      box.style.fontSize = (g.size || 96) + 'px';
      const words = [];
      // *vurgu* birden çok kelimeyi kapsayabilir: önce satırı parçala, sonra kelimelere böl
      String(g.text).split(/\n/).forEach(line => {
        const ln = el('div', 'line');
        line.split(/(\*[^*]+\*)/).filter(Boolean).forEach(part => {
          const hl = part.startsWith('*') && part.endsWith('*');
          part.replace(/^\*|\*$/g, '').split(' ').filter(Boolean).forEach(w => {
            const sp = el('span', 'word' + (hl ? ' hl' : ''), esc(w));
            ln.appendChild(sp); ln.appendChild(document.createTextNode(' '));
            words.push(sp);
          });
        });
        box.appendChild(ln);
      });
      root.appendChild(box);
      const at = g.at || 0, step = g.step ?? 0.07;
      return t => {
        const oa = outAlpha(t, g);
        words.forEach((w, i) => {
          const p = prog(t, at + i * step, 0.35);
          w.style.opacity = clamp(p * 3) * oa;
          w.style.transform = `translateY(${(1 - ease.outCubic(p)) * 50}px) scale(${0.6 + 0.4 * ease.outBack(p)})`;
        });
      };
    },

    stamp(g) {
      const s = el('div', 'stamp', `<div class="st-main">${esc(g.text)}</div>` + (g.sub ? `<div class="st-sub">${esc(g.sub)}</div>` : ''));
      s.style.top = (g.y ?? 0.34) * H + 'px';
      s.style.setProperty('--c', g.color || '#22C55E');
      root.appendChild(s);
      const at = g.at || 0, rot = g.rotate ?? -10;
      return t => {
        const p = prog(t, at, 0.22);
        const shake = t > at + 0.22 && t < at + 0.5 ? Math.sin((t - at) * 90) * 6 * (1 - prog(t, at + 0.22, 0.28)) : 0;
        s.style.opacity = clamp(p * 2) * outAlpha(t, g);
        s.style.transform = `translate(-50%, -50%) translate(${shake}px, 0) rotate(${rot}deg) scale(${3 - 2 * ease.outCubic(p)})`;
      };
    },

    tag(g) {
      const side = g.side || 'left';
      const s = el('div', 'tag ' + side, (g.icon ? `<div class="tg-icon">${esc(g.icon)}</div>` : '') +
        `<div class="tg-body"><div class="tg-label">${esc(g.label || '')}</div><div class="tg-value">${rich(g.value || '')}</div></div>`);
      s.style.top = (g.y ?? 0.5) * H + 'px';
      root.appendChild(s);
      const at = g.at || 0;
      return t => {
        const p = ease.outBack(prog(t, at, 0.45));
        const dx = (1 - p) * (side === 'left' ? -900 : 900);
        s.style.opacity = clamp(prog(t, at, 0.15)) * outAlpha(t, g);
        s.style.transform = `translateX(${dx}px)`;
      };
    },

    counter(g) {
      const s = el('div', 'counter');
      s.style.top = (g.y ?? 0.42) * H + 'px';
      s.innerHTML = `<div class="ct-label">${esc(g.label || '')}</div><div class="ct-value"></div>` + (g.note ? `<div class="ct-note">${esc(g.note)}</div>` : '');
      root.appendChild(s);
      const v = s.querySelector('.ct-value');
      const at = g.at || 0, dur = g.dur || 1.6, pre = g.prefix || '', suf = g.suffix || '';
      return t => {
        const p = ease.outCubic(prog(t, at, dur));
        const a = (g.from || 0) + ((g.to || 0) - (g.from || 0)) * p;
        let txt = pre + fmt(a);
        if (g.to2 != null) txt += ' – ' + fmt((g.from || 0) + (g.to2 - (g.from || 0)) * p);
        v.textContent = txt + suf;
        const pop = prog(t, at - 0.2, 0.3);
        const done = prog(t, at + dur, 0.25);
        s.style.opacity = clamp(pop * 2) * outAlpha(t, g);
        s.style.transform = `translate(-50%, 0) scale(${(0.7 + 0.3 * ease.outBack(pop)) * (1 + 0.12 * Math.sin(done * Math.PI))})`;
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
      const at = g.at || 0, gap = g.gap ?? 0.5;
      return t => rows.forEach((r, i) => {
        const p = ease.outBack(prog(t, at + i * gap, 0.4));
        r.style.opacity = clamp(prog(t, at + i * gap, 0.15)) * outAlpha(t, g);
        r.style.transform = `translateX(${(1 - p) * -700}px)`;
      });
    },

    flag(g) {
      const s = el('div', 'flag', esc(g.emoji));
      s.style.top = (g.y ?? 0.3) * H + 'px';
      s.style.fontSize = (g.size || 260) + 'px';
      root.appendChild(s);
      const at = g.at || 0;
      return t => {
        const p = ease.outElastic(prog(t, at, 0.9));
        s.style.opacity = clamp(prog(t, at, 0.1)) * outAlpha(t, g);
        s.style.transform = `translate(-50%, -50%) scale(${p}) rotate(${Math.sin(t * 2.2) * 4}deg)`;
      };
    },

    cta(g) {
      const s = el('div', 'cta', `<div class="cta-btn">${esc(g.text || 'TAKİP ET')}</div>` + (g.sub ? `<div class="cta-sub">${rich(g.sub)}</div>` : ''));
      s.style.top = (g.y ?? 0.3) * H + 'px';
      root.appendChild(s);
      const at = g.at || 0;
      return t => {
        const p = ease.outBack(prog(t, at, 0.5));
        const pulse = t > at + 0.5 ? 1 + 0.05 * Math.sin((t - at) * 7) : 1;
        s.style.opacity = clamp(prog(t, at, 0.15)) * outAlpha(t, g);
        s.style.transform = `translate(-50%, 0) scale(${p * pulse})`;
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
      let minx = Math.min(ax, bx), maxx = Math.max(ax, bx), miny = Math.min(ay, by), maxy = Math.max(ay, by);
      const span = Math.max(maxx - minx, (maxy - miny) * mw / mh, 6);
      const cx = (minx + maxx) / 2, cy = (miny + maxy) / 2;
      const sw = span * 1.55, sh = sw * mh / mw;
      const vb = [cx - sw / 2, cy - sh / 2, sw, sh];
      const S = mw / sw;
      let paths = '';
      (window.WORLD || []).forEach(c => {
        const hi = c.iso === g.highlight, home = c.iso === 'TUR';
        c.polys.forEach(poly => poly.forEach(ring => {
          const d = 'M' + ring.map(([lo, la]) => px(lo, la).map(v => v.toFixed(2)).join(',')).join('L') + 'Z';
          paths += `<path d="${d}" class="${hi ? 'land hi' : home ? 'land home' : 'land'}" />`;
        }));
      });
      const mx = (ax + bx) / 2, my = (ay + by) / 2 - Math.hypot(bx - ax, by - ay) * 0.35;
      const route = `M${ax},${ay} Q${mx},${my} ${bx},${by}`;
      box.innerHTML = `<svg viewBox="${vb.join(' ')}" width="${mw}" height="${mh}">
          <g style="stroke-width:${1.2 / S}">${paths}</g>
          <path id="route" d="${route}" style="stroke-width:${7 / S}" class="route"/>
        </svg>
        <div class="pin a"><div class="dot"></div><div class="pl">${esc(A.name)}</div></div>
        <div class="pin b"><div class="dot"></div><div class="pl">${esc(B.name)}</div></div>
        <div class="plane">✈️</div>
        ${g.info ? `<div class="map-info">${rich(g.info)}</div>` : ''}`;
      root.appendChild(box);
      const route_el = box.querySelector('#route');
      const len = route_el.getTotalLength();
      const toPx = (x, y) => [(x - vb[0]) * S, (y - vb[1]) * S];
      const pa = box.querySelector('.pin.a'), pb = box.querySelector('.pin.b'), plane = box.querySelector('.plane');
      const info = box.querySelector('.map-info');
      [[pa, ax, ay], [pb, bx, by]].forEach(([p, x, y]) => { const [X, Y] = toPx(x, y); p.style.left = X + 'px'; p.style.top = Y + 'px'; });
      const at = g.at || 0, fly = g.fly || 2.2;
      return t => {
        const oa = outAlpha(t, g);
        box.style.opacity = clamp(prog(t, at, 0.3)) * oa;
        box.style.transform = `translateX(-50%) scale(${0.92 + 0.08 * ease.outCubic(prog(t, at, 0.6))})`;
        const p = ease.inOutCubic(prog(t, at + 0.4, fly));
        // rota: çizginin görünen kısmı uçakla birlikte uzar
        route_el.style.opacity = p > 0 ? 1 : 0;
        const visible = len * p;
        route_el.style.strokeDasharray = `${visible} ${len}`;
        const pt = route_el.getPointAtLength(visible), pt2 = route_el.getPointAtLength(Math.min(len, visible + 0.5));
        const [X, Y] = toPx(pt.x, pt.y);
        const ang = Math.atan2(pt2.y - pt.y, pt2.x - pt.x) * 180 / Math.PI;
        plane.style.left = X + 'px'; plane.style.top = Y + 'px';
        plane.style.opacity = p > 0 && p < 1 ? 1 : (p >= 1 ? clamp(1 - prog(t, at + 0.4 + fly, 0.3)) : 0);
        plane.style.transform = `translate(-50%,-50%) rotate(${ang + 45}deg)`;
        pa.style.transform = `translate(-50%,-50%) scale(${ease.outBack(prog(t, at + 0.2, 0.4))})`;
        pb.style.transform = `translate(-50%,-50%) scale(${ease.outBack(prog(t, at + 0.4 + fly, 0.4))})`;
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
    updaters.push(b(g));
  });

  window.renderAt = t => { updaters.forEach(u => u(t)); };
  window.READY = true;
})();
