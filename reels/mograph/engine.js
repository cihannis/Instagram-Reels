// Kod tabanlı hareketli grafik motoru — seyahat teması (pasaport damgası, biniş kartı, posta pulu, fiş, eski harita).
// Tarayıcıda çalışır; window.renderAt(t) her karede çağrılır. Aynı t -> aynı kare (deterministik).
(function () {
  const W = 1080, H = 1920, FPS = 30;
  const clamp = (x, a = 0, b = 1) => Math.max(a, Math.min(b, x));
  const lerp = (a, b, p) => a + (b - a) * p;
  const ease = {
    outCubic: t => 1 - Math.pow(1 - t, 3),
    outQuint: t => 1 - Math.pow(1 - t, 5),
    inCubic: t => t * t * t,
    inOutCubic: t => (t < 0.5 ? 4 * t * t * t : 1 - Math.pow(-2 * t + 2, 3) / 2),
    outBack: t => { const c1 = 1.70158, c3 = c1 + 1; return 1 + c3 * Math.pow(t - 1, 3) + c1 * Math.pow(t - 1, 2); },
    // yumuşak yay: kâğıt bir nesnenin yerine oturması
    spring: t => t >= 1 ? 1 : 1 - Math.exp(-6 * t) * Math.cos(9 * t),
  };
  const prog = (t, at, dur) => clamp((t - at) / dur);
  const fmt = n => Math.round(n).toLocaleString('tr-TR');
  const el = (tag, cls, html) => { const e = document.createElement(tag); if (cls) e.className = cls; if (html != null) e.innerHTML = html; return e; };
  const esc = s => String(s).replace(/&/g, '&amp;').replace(/</g, '&lt;');
  const rich = s => esc(s).replace(/\*([^*]+)\*/g, '<span class="hl">$1</span>');
  const rnd = seed => () => { seed = (seed * 16807) % 2147483647; return (seed - 1) / 2147483646; };
  const PLANE = 'M21 16v-2l-8-5V3.5c0-.83-.67-1.5-1.5-1.5S10 2.67 10 3.5V9l-8 5v2l8-2.5V19l-2 1.5V22l3.5-1 3.5 1v-1.5L13 19v-5.5l8 2.5z';
  const planeSvg = (cls, size) => `<svg class="${cls}" viewBox="0 0 24 24" width="${size}" height="${size}"><path d="${PLANE}"/></svg>`;

  // tekrarlanabilir barkod (dikey çubuklar); vertical=false -> yatay şerit
  const barcode = (seed, w, h, wide) => {
    const R = rnd(seed); let bars = '', x = 0;
    while (x < w) { const bw = 1 + Math.floor(R() * 4); if (R() > 0.4) bars += `<rect x="${x}" y="0" width="${bw}" height="${h}"/>`; x += bw + 1 + Math.floor(R() * 2); }
    return `<svg class="barcode" viewBox="0 0 ${w} ${h}" preserveAspectRatio="none">${bars}</svg>`;
  };
  // pasaport sayfası gilyoş deseni: iç içe dalgalı çizgiler
  const guilloche = (w, h, seed) => {
    let p = '';
    for (let k = 0; k < 26; k++) {
      let d = '';
      for (let x = 0; x <= w; x += 8) {
        const y = h * 0.5 + Math.sin(x / 47 + k * 0.42) * (60 + k * 6) * Math.cos(x / 131 - k * 0.2);
        d += (x ? 'L' : 'M') + x + ',' + y.toFixed(1);
      }
      p += `<path d="${d}"/>`;
    }
    return `<svg class="guilloche" viewBox="0 0 ${w} ${h}" preserveAspectRatio="none">${p}</svg>`;
  };
  // yırtık kâğıt kenarı: düzensiz kenarlı maske
  const tornMask = (node, side, seed) => {
    const R = rnd(seed), w = 820, eh = 26;
    let d = side === 'top' ? `M0,${eh}` : 'M0,0';
    for (let x = 0; x <= w; x += 9 + Math.floor(R() * 9)) {
      const y = side === 'top' ? 4 + R() * (eh - 8) : eh - 4 - R() * (eh - 8);
      d += ` L${x},${y.toFixed(1)}`;
    }
    d += side === 'top' ? ` L${w},${eh} Z` : ` L${w},0 Z`;
    const svg = `<svg xmlns='http://www.w3.org/2000/svg' width='${w}' height='${eh}' viewBox='0 0 ${w} ${eh}' preserveAspectRatio='none'><path d='${d}' fill='black'/></svg>`;
    const url = `url("data:image/svg+xml,${encodeURIComponent(svg)}")`;
    const solid = 'linear-gradient(#000,#000)';
    if (side === 'top') {
      node.style.webkitMaskImage = `${url}, ${solid}`;
      node.style.webkitMaskSize = `100% ${eh}px, 100% calc(100% - ${eh - 1}px)`;
      node.style.webkitMaskPosition = `0 0, 0 ${eh - 1}px`;
    } else {
      node.style.webkitMaskImage = `${solid}, ${url}`;
      node.style.webkitMaskSize = `100% calc(100% - ${eh - 1}px), 100% ${eh}px`;
      node.style.webkitMaskPosition = `0 0, 0 100%`;
    }
    node.style.webkitMaskRepeat = 'no-repeat';
  };

  const root = document.getElementById('stage');
  const SPEC = window.SPEC;
  const DUR = SPEC.duration;
  const accent = SPEC.accent || '#C8102E';
  document.documentElement.style.setProperty('--accent', accent);
  const updaters = [];

  // ortak SVG filtreleri: mürekkep dokusu ve kâğıt grenı
  root.insertAdjacentHTML('beforeend', `<svg width="0" height="0" style="position:absolute">
    <filter id="ink" x="-5%" y="-5%" width="110%" height="110%">
      <feTurbulence type="fractalNoise" baseFrequency="0.035" numOctaves="2" seed="4" result="w"/>
      <feDisplacementMap in="SourceGraphic" in2="w" scale="5" result="d"/>
      <feTurbulence type="fractalNoise" baseFrequency="0.75" numOctaves="2" seed="9" result="n"/>
      <feColorMatrix in="n" type="matrix" values="0 0 0 0 0  0 0 0 0 0  0 0 0 0 0  -3.2 0 0 0 2.75" result="m"/>
      <feComposite in="d" in2="m" operator="in"/>
    </filter></svg>`);

  if (SPEC.shade !== false) root.appendChild(el('div', 'shade'));

  const endAt = g => (g.until != null ? g.until : DUR + 1);
  const outP = (t, g) => ease.inCubic(prog(t, endAt(g), 0.3));

  // ---------- üstte uçuş çizgisi: videonun ne kadarının geçtiğini uçak gösterir ----------
  if (SPEC.progress && SPEC.progress.total > 0 && SPEC.progress.browser) {
    const bar = el('div', 'flightbar', `<div class="fb-line"></div><div class="fb-done"></div>${planeSvg('fb-plane', 46)}`);
    root.appendChild(bar);
    const done = bar.querySelector('.fb-done'), plane = bar.querySelector('.fb-plane');
    const L = W - 2 * 70;
    updaters.push(t => {
      const p = clamp((SPEC.progress.start + Math.min(t, DUR)) / SPEC.progress.total);
      done.style.width = (p * L) + 'px';
      plane.style.transform = `translate(${p * L - 23}px, -23px) rotate(90deg)`;
    });
  }

  const builders = {
    // Dergi tarzı başlık: serif kelimeler maskeden yükselir, *vurgu* el yazısıyla yazılır ve altı çizilir.
    title(g) {
      const box = el('div', 'title');
      box.style.top = (g.y ?? 0.16) * H + 'px';
      const size = g.size || 96;
      box.style.fontSize = size + 'px';
      const words = [], hands = [];
      let kick = null;
      if (g.kicker) {  // küçük etiket (örn. "BÖLÜM 1 / 2"): bagaj etiketi şeridi gibi
        kick = el('div', 'tkick', `<span>✈</span> ${esc(g.kicker)}`);
        box.appendChild(kick);
      }
      String(g.text).split(/\n/).forEach(line => {
        const ln = el('div', 'line');
        line.split(/(\*[^*]+\*)/).filter(Boolean).forEach(part => {
          if (part.startsWith('*') && part.endsWith('*')) {
            const h = el('span', 'hand', `<span class="hand-t">${esc(part.slice(1, -1))}</span>` +
              `<svg class="uline" viewBox="0 0 300 30" preserveAspectRatio="none"><path d="M4 20 C 60 8, 120 26, 180 14 S 270 10, 296 16"/></svg>`);
            h.style.fontSize = (size * 1.32) + 'px';
            ln.appendChild(h); ln.appendChild(document.createTextNode(' '));
            hands.push({ h, order: words.length });
          } else {
            part.split(' ').filter(Boolean).forEach(w => {
              const mask = el('span', 'wmask');
              const sp = el('span', 'word', esc(w));
              mask.appendChild(sp); ln.appendChild(mask); ln.appendChild(document.createTextNode(' '));
              words.push(sp);
            });
          }
        });
        box.appendChild(ln);
      });
      root.appendChild(box);
      const paths = hands.map(({ h }) => h.querySelector('path'));
      const at = g.at || 0, step = g.step ?? 0.07;
      return t => {
        const o = outP(t, g);
        box.style.opacity = 1 - o;
        box.style.transform = `translateY(${-o * 40}px)`;
        if (kick) {
          const kp = ease.outBack(prog(t, (g.at || 0) + 0.05, 0.5));
          kick.style.opacity = clamp(kp, 0, 1);
          kick.style.transform = `translateY(${(1 - kp) * 30}px) rotate(-2deg) scale(${0.85 + 0.15 * kp})`;
        }
        words.forEach((w, i) => {
          const p = ease.outQuint(prog(t, at + i * step, 0.6));
          w.style.transform = `translateY(${(1 - p) * 110}%)`;
        });
        hands.forEach(({ h, order }, k) => {
          const st = at + order * step + 0.15;
          const p = ease.inOutCubic(prog(t, st, 0.75));
          h.querySelector('.hand-t').style.clipPath = `inset(-20% ${100 - p * 100}% -20% -5%)`;
          const u = ease.outCubic(prog(t, st + 0.65, 0.45));
          const len = 340;
          paths[k].style.strokeDasharray = `${len}`;
          paths[k].style.strokeDashoffset = `${len * (1 - u)}`;
        });
      };
    },

    // Pasaport sayfası (gilyoş desenli, cilt gölgeli) + üstüne basılan mürekkep damgası ve arkada eski bir giriş damgası
    stamp(g) {
      const wrap = el('div', 'shad passport-w');
      wrap.style.top = (g.y ?? 0.14) * H + 'px';
      const col = g.color || '#1D6B3A';
      const top = g.top || '';
      wrap.innerHTML = `<div class="passport paperfx">
          ${guilloche(820, 560, 7)}
          <div class="pp-bind"></div>
          <div class="pp-head"><span>PASAPORT · PASSPORT</span><span>VİZELER / VISAS</span></div>
          <div class="pp-num">${g.page || 14}</div>
          <svg class="pp-old" viewBox="0 0 200 200"><circle cx="100" cy="100" r="88"/><circle cx="100" cy="100" r="66"/>
            <path id="arcT" d="M30 100 A70 70 0 0 1 170 100" fill="none" stroke="none"/>
            <text><textPath href="#arcT" startOffset="50%" text-anchor="middle">${esc(g.old || 'GİRİŞ · ENTRY')}</textPath></text>
            <text x="100" y="108" text-anchor="middle" class="big">${esc(g.oldDate || '2026')}</text>
            <path d="M58 132 h84" /></svg>
          <div class="pp-stamp" style="--c:${col}">
            <div class="ps-inner">
              ${top ? `<div class="ps-top">${esc(top)}</div>` : ''}
              <div class="ps-main">${esc(g.text)}</div>
              ${g.sub ? `<div class="ps-sub">${esc(g.sub)}</div>` : ''}
            </div>
          </div>
          <div class="sheen"></div>
        </div>`;
      root.appendChild(wrap);
      const st = wrap.querySelector('.pp-stamp');
      const at = g.at || 0, rot = g.rotate ?? -9;
      return t => {
        const o = outP(t, g);
        const pg = ease.spring(prog(t, at - 0.55, 0.8));
        const v = Math.abs(pg - ease.spring(prog(t - 1 / FPS, at - 0.55, 0.8))) * 300;
        wrap.style.opacity = clamp(prog(t, at - 0.55, 0.12)) * (1 - o);
        wrap.style.transform = `translateX(-50%) perspective(1800px) translateY(${(1 - clamp(pg, 0, 1.2)) * 260 + o * 80}px) rotateX(${(1 - clamp(pg, 0, 1.1)) * 28}deg) rotate(${lerp(5, 2, clamp(pg, 0, 1))}deg)`;
        wrap.firstElementChild.style.filter = v > 1.5 ? `blur(${Math.min(6, v * 0.25)}px)` : 'none';
        const p = prog(t, at, 0.15);
        const press = ease.inCubic(p);
        const after = prog(t, at + 0.15, 0.4);
        st.style.opacity = p > 0 ? 1 : 0;
        const sc = p < 1 ? lerp(1.9, 1, press) : 1 + 0.03 * Math.sin(after * Math.PI) * (1 - after);
        st.style.transform = `translate(-50%,-50%) rotate(${rot}deg) scale(${sc})`;
        st.style.filter = p < 1 ? `url(#ink) blur(${(1 - press) * 4}px)` : 'url(#ink)';
        const shake = p >= 1 && after < 1 ? Math.sin(after * 34) * 7 * (1 - after) : 0;
        wrap.style.translate = `0 ${shake}px`;
      };
    },

    // Biniş kartı: renkli koçan, rota (IST ✈ TBS), alanlar, iki sıra delik, barkod koçanı
    tag(g) {
      const side = g.side || 'left';
      const wrap = el('div', 'shad ticket-w ' + side);
      wrap.style.top = (g.y ?? 0.5) * H + 'px';
      const route = g.route ? String(g.route).split(/[-→>⇄]+/).map(x => x.trim()) : null;
      const fields = (g.fields || []).map(([k, v]) => `<div class="tk-f"><i>${esc(k)}</i><b>${esc(v)}</b></div>`).join('');
      wrap.innerHTML = `<div class="ticket paperfx">
          <div class="tk-stub"><div class="tk-icon">${esc(g.icon || '✈️')}</div><div class="tk-code">${esc(g.code || '')}</div></div>
          <div class="tk-main">
            <div class="tk-head"><span>${esc(g.header || 'BURADAN ORAYA')}</span><span class="tk-dots">● ● ●</span></div>
            ${route ? `<div class="tk-route"><div><b>${esc(route[0])}</b><i>${esc(g.fromName || '')}</i></div>
              <div class="tk-arc"><svg viewBox="0 0 220 60" preserveAspectRatio="none"><path class="arc" d="${g.vehicle ? 'M8 46 L212 46' : 'M8 50 Q110 -8 212 50'}"/></svg>${g.vehicle ? `<span class="tk-plane tk-veh">${esc(g.vehicle)}</span>` : planeSvg('tk-plane', 44)}</div>
              <div><b>${esc(route[1] || '')}</b><i>${esc(g.toName || '')}</i></div></div>` : ''}
            <div class="tk-label">${esc(g.label || '')}</div>
            <div class="tk-value">${rich(g.value || '')}</div>
            ${fields ? `<div class="tk-fields">${fields}</div>` : ''}
          </div>
          <div class="tk-bar">${barcode(String(g.label || g.value).length * 97 + 13, 150, 64)}<div class="tk-serial">${esc(g.serial || 'BO-2026')}</div></div>
          <div class="sheen"></div>
        </div>`;
      root.appendChild(wrap);
      const arc = wrap.querySelector('.arc'), tplane = wrap.querySelector('.tk-plane');
      const alen = arc ? arc.getTotalLength() : 0;
      const at = g.at || 0, sign = side === 'left' ? -1 : 1;
      const f = tt => ease.spring(prog(tt, at, 0.95));
      return t => {
        const p = f(t), pv = f(t - 1 / FPS);
        const o = outP(t, g);
        const v = Math.abs(p - pv) * 900;
        wrap.style.opacity = clamp(prog(t, at, 0.1)) * (1 - o);
        wrap.style.transform = `perspective(1800px) translateX(${(1 - clamp(p, 0, 1.2)) * 980 * sign + o * 980 * -sign}px) rotateY(${(1 - clamp(p, 0, 1.1)) * 35 * -sign}deg) rotate(${lerp(sign * 10, sign * -1.8, clamp(p, 0, 1.1))}deg)`;
        wrap.firstElementChild.style.filter = v > 2 ? `blur(${Math.min(8, v * 0.12)}px)` : 'none';
        if (arc) {
          const q = 0.86 * ease.inOutCubic(prog(t, at + 0.45, 1.1));  // uçak varış kodunun önünde durur
          const pt = arc.getPointAtLength(alen * q), pt2 = arc.getPointAtLength(Math.min(alen, alen * q + 0.5));
          const host = tplane.parentElement, sx = host.offsetWidth / 220, sy = host.offsetHeight / 60;
          tplane.style.left = pt.x * sx + 'px';
          tplane.style.top = pt.y * sy + 'px';
          tplane.style.opacity = q > 0 ? 1 : 0.0;
          const ang = Math.atan2((pt2.y - pt.y) * sy, (pt2.x - pt.x) * sx) * 180 / Math.PI;
          // kara taşıtı (emoji): düz çizgide, sağa bakacak şekilde aynalanır, hafif sarsıntı
          tplane.style.transform = g.vehicle ? `translate(-50%,-62%) scaleX(-1) translateY(${Math.sin(t * 40) * 1.2}px)`
            : `translate(-50%,-50%) rotate(${ang + 90}deg)`;
          arc.style.strokeDasharray = `${alen * q} ${alen}`;
        }
      };
    },

    // Termal fiş (yırtık üst kenar): başlık + kalemler satır satır basılır. Toplam (counter) aynı fişin altına eklenir.
    list(g) {
      const stack = el('div', 'shad rcstack');
      stack.style.top = (g.y ?? 0.2) * H + 'px';
      const s = el('div', 'receipt top paperfx');
      s.innerHTML = `<div class="rc-logo">${planeSvg('rc-plane', 54)}<span>${esc(g.brand || 'BURADAN ORAYA')}</span></div>
        <div class="rc-head">${esc(g.title || 'SEYAHAT BÜTÇESİ')}</div><div class="rc-sub">${esc(g.subtitle || 'kişi başı · tahmini')}</div>`;
      const rows = (g.items || []).map(it => {
        const r = el('div', 'rc-row', `<span class="rc-ic">${esc(it.icon || '')}</span><span class="rc-t">${esc(it.text)}</span><span class="rc-dots"></span><span class="rc-v">${esc(it.value || '')}</span>`);
        s.appendChild(r); return r;
      });
      s.insertAdjacentHTML('beforeend', '<div class="sheen"></div>');
      stack.appendChild(s);
      root.appendChild(stack);
      tornMask(s, 'top', 11);
      builders._stack = stack;
      const at = g.at || 0, gap = g.gap ?? 0.4;
      return t => {
        const o = outP(t, g);
        const p = ease.spring(prog(t, at, 0.9));
        stack.style.opacity = clamp(prog(t, at, 0.15)) * (1 - o);
        stack.style.transform = `translateX(-50%) perspective(2000px) translateY(${(1 - clamp(p, 0, 1.2)) * -420}px) rotateX(${(1 - clamp(p, 0, 1.1)) * -20}deg) rotate(${lerp(-6, -1.5, clamp(p, 0, 1.1))}deg)`;
        rows.forEach((r, i) => {
          const q = prog(t, at + 0.4 + i * gap, 0.28);
          r.style.clipPath = `inset(0 ${100 - q * 100}% 0 0)`;
        });
      };
    },

    counter(g) {
      const stack = builders._stack;
      const s = el('div', 'receipt bottom paperfx' + (stack ? ' attached' : ''));
      s.innerHTML = `<div class="rc-sep"></div><div class="rc-total">${esc(g.label || 'TOPLAM')}</div><div class="rc-big"></div>` +
        (g.note ? `<div class="rc-note">${esc(g.note)}</div>` : '') +
        `<div class="rc-bc">${barcode(31, 620, 70, true)}</div><div class="rc-thanks">${esc(g.thanks || '✈ İYİ YOLCULUKLAR ✈')}</div><div class="sheen"></div>`;
      let host = stack;
      if (!host) { host = el('div', 'shad rcstack'); host.style.top = (g.y ?? 0.45) * H + 'px'; root.appendChild(host); }
      host.appendChild(s);
      tornMask(s, 'bottom', 29);
      const v = s.querySelector('.rc-big');
      const at = g.at || 0, dur = g.dur || 1.8, pre = g.prefix || '', suf = g.suffix || '';
      return t => {
        if (!stack) { host.style.transform = 'translateX(-50%) rotate(-1.5deg)'; host.style.opacity = 1 - outP(t, g); }
        const show = ease.outCubic(prog(t, at - 0.4, 0.5));
        s.style.clipPath = `inset(0 0 ${100 - show * 100}% 0)`;
        s.style.visibility = show > 0 ? 'visible' : 'hidden';
        const p = ease.outCubic(prog(t, at, dur));
        const a = (g.from || 0) + ((g.to || 0) - (g.from || 0)) * p;
        let txt = pre + fmt(a);
        if (g.to2 != null) txt += '–' + fmt((g.from || 0) + (g.to2 - (g.from || 0)) * p);
        v.textContent = txt + suf;
        const done = prog(t, at + dur, 0.45);
        v.style.transform = `scale(${1 + 0.07 * Math.sin(done * Math.PI)})`;
      };
    },

    // Posta pulu: tırtıklı kenar, gravür çerçeve, ülke adı, değer; üstüne mürekkepli posta damgası
    flag(g) {
      const s = el('div', 'shad pst-w');
      s.innerHTML = `<div class="poststamp"><div class="pst-in paperfx">
          <div class="pst-frame"></div>
          <div class="pst-top">${esc(g.native || '')}</div>
          <div class="pst-flag">${esc(g.emoji)}</div>
          <div class="pst-name">${esc(g.label || '')}</div>
          <div class="pst-val">${esc(g.value || '')}</div>
          <div class="sheen"></div></div></div>
          <svg class="postmark" viewBox="0 0 260 120"><circle cx="60" cy="60" r="48"/><circle cx="60" cy="60" r="38"/>
          <text x="60" y="56" text-anchor="middle">${esc(g.postmark || '')}</text><text x="60" y="78" text-anchor="middle" class="pm-d">${esc(g.date || '')}</text>
          <path d="M120 30 q 17 -10 34 0 t 34 0 t 34 0 t 34 0 M120 50 q 17 -10 34 0 t 34 0 t 34 0 t 34 0 M120 70 q 17 -10 34 0 t 34 0 t 34 0 t 34 0 M120 90 q 17 -10 34 0 t 34 0 t 34 0 t 34 0"/></svg>`;
      s.style.top = (g.y ?? 0.3) * H + 'px';
      root.appendChild(s);
      const pm = s.querySelector('.postmark');
      const at = g.at || 0, rot = g.rotate ?? -6;
      return t => {
        const p = ease.spring(prog(t, at, 1.0));
        const o = outP(t, g);
        s.style.opacity = clamp(prog(t, at, 0.12)) * (1 - o);
        s.style.transform = `translate(-50%, -50%) perspective(1600px) translateY(${(1 - clamp(p, 0, 1.2)) * -520}px) rotateX(${(1 - clamp(p, 0, 1.1)) * 40}deg) rotate(${lerp(rot - 28, rot, clamp(p, 0, 1.1))}deg)`;
        const m = prog(t, at + 0.8, 0.13);
        pm.style.opacity = m > 0 ? 0.9 : 0;
        pm.style.transform = `scale(${lerp(1.6, 1, ease.inCubic(m))})`;
      };
    },

    // Ülke kimliği: pasaport veri sayfası (gilyoş, hologramlı fotoğraf alanı, alanlar sırayla yazılır, altta MRZ satırları)
    idcard(g) {
      const wrap = el('div', 'shad id-w');
      wrap.style.top = (g.y ?? 0.15) * H + 'px';
      const fields = g.fields || [];
      wrap.innerHTML = `<div class="idpage paperfx">
          ${guilloche(900, 760, 3)}
          <div class="id-head"><span>${esc(g.header || 'ÜLKE KİMLİĞİ · COUNTRY PROFILE')}</span><span>${esc(g.code || '')}</span></div>
          <div class="id-body">
            <div class="id-photo"><div class="id-flag">${esc(g.emoji || '')}</div><div class="id-holo"></div><div class="id-name">${esc(g.name || '')}</div></div>
            <div class="id-fields">${fields.map(f => `<div class="id-f"><i>${esc(f.label)}</i><b><span class="id-ic">${esc(f.icon || '')}</span>${rich(f.value)}</b></div>`).join('')}</div>
          </div>
          <div class="id-mrz">${(g.mrz || []).map(l => `<div>${esc(l)}</div>`).join('')}</div>
          <div class="sheen"></div>
        </div>`;
      root.appendChild(wrap);
      const rows = [...wrap.querySelectorAll('.id-f')];
      const mrz = wrap.querySelector('.id-mrz');
      const holo = wrap.querySelector('.id-holo');
      const at = g.at || 0, gap = g.gap ?? 0.9;
      const times = fields.map((f, i) => (f.at != null ? f.at : at + 0.6 + i * gap));
      return t => {
        const o = outP(t, g);
        const p = ease.spring(prog(t, at, 0.95));
        wrap.style.opacity = clamp(prog(t, at, 0.12)) * (1 - o);
        wrap.style.transform = `translateX(-50%) perspective(2000px) translateY(${(1 - clamp(p, 0, 1.2)) * 700 + o * -120}px) rotateX(${(1 - clamp(p, 0, 1.1)) * -30}deg) rotate(${lerp(-7, -1.2, clamp(p, 0, 1.1))}deg)`;
        rows.forEach((r, i) => {
          const q = prog(t, times[i], 0.35);
          r.style.opacity = q > 0 ? 1 : 0;
          r.querySelector('b').style.clipPath = `inset(-10% ${100 - q * 100}% -10% 0)`;
          r.querySelector('i').style.opacity = clamp(q * 3);
        });
        const hp = prog(t, at + 0.3, 1.2);
        holo.style.backgroundPosition = `${lerp(-60, 160, hp)}% 50%`;
        const m = prog(t, times.length ? times[times.length - 1] + 0.4 : at + 1, 0.6);
        mrz.style.clipPath = `inset(0 ${100 - m * 100}% 0 0)`;
      };
    },

    // Yer etiketi: iğneli el yazısı not kâğıdı (mutlaka görülecek yer)
    place(g) {
      const wrap = el('div', 'shad place-w');
      wrap.style.top = (g.y ?? 0.2) * H + 'px';
      wrap.innerHTML = `<div class="place paperfx"><div class="pl-pin"></div>
          ${g.kicker ? `<div class="pl-k">${esc(g.kicker)}</div>` : ''}
          <div class="pl-t">${rich(g.title || '')}</div>${g.sub ? `<div class="pl-s">${esc(g.sub)}</div>` : ''}<div class="sheen"></div></div>`;
      root.appendChild(wrap);
      const at = g.at || 0, rot = g.rotate ?? -3;
      return t => {
        const o = outP(t, g);
        const p = prog(t, at, 1.4);
        const drop = ease.outBack(clamp(p / 0.35));
        const swing = Math.exp(-4.5 * p) * Math.sin(p * 14) * 9;
        wrap.style.opacity = clamp(prog(t, at, 0.1)) * (1 - o);
        wrap.style.transform = `translateX(-50%) translateY(${(1 - drop) * -300}px) rotate(${p >= 1 ? rot : rot + swing}deg)`;
      };
    },

    // Kartpostal kapanış
    cta(g) {
      const s = el('div', 'postcard', `<div class="pc-l"><div class="pc-hand">${rich(g.text || 'Sıradaki durak?')}</div>
        ${g.sub ? `<div class="pc-sub">${rich(g.sub)}</div>` : ''}</div><div class="pc-r"><div class="pc-stamp">✈️</div><div class="pc-lines"><i></i><i></i><i></i></div></div>`);
      s.style.top = (g.y ?? 0.3) * H + 'px';
      root.appendChild(s);
      const at = g.at || 0;
      return t => {
        const p = ease.spring(prog(t, at, 0.9));
        const o = outP(t, g);
        s.style.opacity = clamp(prog(t, at, 0.15)) * (1 - o);
        s.style.transform = `translateX(-50%) translateY(${(1 - clamp(p, 0, 1.2)) * 700}px) rotate(${lerp(8, -3, clamp(p, 0, 1.1))}deg)`;
      };
    },

    // Sondaki hatırlatıcı: Beğen · Paylaş · Takip et — üç kâğıt rozet sırayla belirir, sonra tek tek "dokunulur"
    social(g) {
      const ic = {
        like: '<path class="fillable" d="M12 20.5 4.2 12.9A4.9 4.9 0 0 1 11.1 6l.9.9.9-.9a4.9 4.9 0 0 1 6.9 6.9z"/>',
        share: '<path class="fillable" d="M3 11.2 21 3l-6.6 18-3.1-7.4z"/><path d="M11.3 13.6 21 3"/>',
        follow: '<g class="plus"><circle cx="9" cy="8" r="3.6"/><path d="M2.4 20.2c0-3.7 2.9-6.1 6.6-6.1s6.6 2.4 6.6 6.1"/><path d="M19 7.5v7M15.5 11h7"/></g>' +
                '<path class="check" d="M5 12.6l4.6 4.6L19.2 7.4"/>',
      };
      const items = [['like', g.like || 'BEĞEN'], ['share', g.share || 'PAYLAŞ'], ['follow', g.follow || 'TAKİP ET']];
      const row = el('div', 'social');
      row.style.top = (g.y ?? 0.115) * H + 'px';
      const parts = items.map(([k, label]) => {
        const b = el('div', 'sc-item ' + k, `<div class="sc-ring"></div><div class="sc-btn"><svg viewBox="0 0 24 24">${ic[k]}</svg></div><div class="sc-label">${esc(label)}</div>`);
        row.appendChild(b); return b;
      });
      root.appendChild(row);
      const at = g.at || 0;
      return t => {
        parts.forEach((b, k) => {
          const inP = ease.spring(prog(t, at + k * 0.18, 0.7));
          b.style.opacity = clamp(prog(t, at + k * 0.18, 0.1));
          const tap = at + 0.75 + k * 0.45;
          const tp = prog(t, tap, 0.35);
          const press = tp > 0 && tp < 1 ? 1 - 0.18 * Math.sin(tp * Math.PI) : 1;
          const after = prog(t, tap + 0.12, 0.4);
          const boing = 1 + 0.16 * Math.sin(after * Math.PI) * (after < 1 ? 1 : 0);
          b.style.transform = `translateY(${(1 - clamp(inP, 0, 1.2)) * -160}px) scale(${clamp(inP, 0, 1.2) * press * boing}) rotate(${(k - 1) * 4}deg)`;
          const on = t >= tap + 0.12;
          b.classList.toggle('on', on);
          const ring = b.querySelector('.sc-ring');
          const r = prog(t, tap + 0.1, 0.6);
          ring.style.opacity = r > 0 && r < 1 ? (1 - r) : 0;
          ring.style.transform = `translate(-50%,-50%) scale(${0.8 + r * 0.9})`;
          if (k === 1) {  // paylaş: kâğıt uçak kısa bir süzülüş yapar
            const f = prog(t, tap + 0.1, 0.5);
            b.querySelector('svg').style.transform = f > 0 && f < 1 ? `translate(${Math.sin(f * Math.PI) * 14}px, ${-Math.sin(f * Math.PI) * 14}px)` : 'none';
          }
        });
      };
    },

    // Eski kâğıt harita: kesik çizgili uçuş rotası, iğneler, el yazısı etiketler, köşelerde bant
    map(g) {
      const box = el('div', 'map');
      const mw = 940, mh = g.height || 740;
      box.style.top = (g.y ?? 0.22) * H + 'px';
      box.style.width = mw + 'px'; box.style.height = mh + 'px';
      const A = g.from, B = g.to;
      const latMid = (A.lat + B.lat) / 2;
      const kx = Math.cos(latMid * Math.PI / 180);
      const px = (lon, lat) => [lon * kx, -lat];
      const [ax, ay] = px(A.lon, A.lat), [bx, by] = px(B.lon, B.lat);
      const minx = Math.min(ax, bx), maxx = Math.max(ax, bx), miny = Math.min(ay, by), maxy = Math.max(ay, by);
      const span = Math.max(maxx - minx, (maxy - miny) * mw / mh, 6);
      const cx = (minx + maxx) / 2, cy = (miny + maxy) / 2;
      const sw = span * 1.5, sh = sw * mh / mw;
      const vb = [cx - sw / 2, cy - sh / 2 - sh * 0.04, sw, sh];
      const S = mw / sw;
      let land = '', hi = '';
      (window.WORLD || []).forEach(c => {
        c.polys.forEach(poly => poly.forEach(ring => {
          const d = 'M' + ring.map(([lo, la]) => px(lo, la).map(v => v.toFixed(2)).join(',')).join('L') + 'Z';
          if (c.iso === g.highlight) hi += `<path d="${d}"/>`;
          else land += `<path d="${d}"/>`;
        }));
      });
      const mx = (ax + bx) / 2, my = (ay + by) / 2 - Math.hypot(bx - ax, by - ay) * 0.32;
      const route = `M${ax},${ay} Q${mx},${my} ${bx},${by}`;
      let grid = '';
      for (let gx = Math.floor(vb[0] / 5) * 5; gx < vb[0] + vb[2]; gx += 5) grid += `<line x1="${gx}" y1="${vb[1]}" x2="${gx}" y2="${vb[1] + vb[3]}"/>`;
      for (let gy = Math.floor(vb[1] / 5) * 5; gy < vb[1] + vb[3]; gy += 5) grid += `<line x1="${vb[0]}" y1="${gy}" x2="${vb[0] + vb[2]}" y2="${gy}"/>`;
      box.innerHTML = `<div class="map-paper"><svg viewBox="${vb.join(' ')}" width="${mw}" height="${mh}">
          <g class="grid" style="stroke-width:${1.2 / S}">${grid}</g>
          <g class="land" style="stroke-width:${1.6 / S}">${land}</g>
          <g class="land hi" style="stroke-width:${2.4 / S}">${hi}</g>
          <path id="route" d="${route}" class="route" style="stroke-width:${5 / S};stroke-dasharray:${16 / S} ${12 / S}"/>
        </svg>
        <svg class="compass" viewBox="-50 -50 100 100"><circle r="44"/><path d="M0 -42 L8 0 L0 42 L-8 0 Z"/><path class="n" d="M0 -42 L8 0 L-8 0 Z"/><text y="-30" text-anchor="middle">N</text></svg>
        <div class="pin a"><div class="pin-h"></div><div class="pl">${esc(A.name)}</div></div>
        <div class="pin b"><div class="pin-h"></div><div class="pl">${esc(B.name)}</div></div>
        ${planeSvg('plane', 74)}</div>
        <div class="tape t1"></div><div class="tape t2"></div>
        ${g.info ? `<div class="map-info">${rich(g.info)}</div>` : ''}`;
      root.appendChild(box);
      const route_el = box.querySelector('#route');
      const len = route_el.getTotalLength();
      const dashes = `${16 / S} ${12 / S}`;
      const toPx = (x, y) => [(x - vb[0]) * S, (y - vb[1]) * S];
      const pa = box.querySelector('.pin.a'), pb = box.querySelector('.pin.b'), plane = box.querySelector('.plane');
      const info = box.querySelector('.map-info');
      [[pa, ax, ay], [pb, bx, by]].forEach(([p, x, y]) => { const [X, Y] = toPx(x, y); p.style.left = X + 'px'; p.style.top = Y + 'px'; });
      // kesik çizgiyi açığa çıkarmak için maske: rotanın kopyası, düz çizgi, dasharray ile büyür
      const svg = box.querySelector('.map-paper svg');
      svg.insertAdjacentHTML('afterbegin', `<defs><mask id="rm" maskUnits="userSpaceOnUse" x="${vb[0]}" y="${vb[1]}" width="${vb[2]}" height="${vb[3]}">
        <path id="rmask" d="${route}" fill="none" stroke="#fff" stroke-width="${14 / S}" stroke-linecap="round"/></mask></defs>`);
      route_el.setAttribute('mask', 'url(#rm)');
      const rmask = svg.querySelector('#rmask');
      const at = g.at || 0, fly = g.fly || 2.2;
      return t => {
        const o = outP(t, g);
        const pin = ease.spring(prog(t, at, 0.9));
        box.style.opacity = clamp(prog(t, at, 0.15)) * (1 - o);
        box.style.transform = `translateX(-50%) translateY(${(1 - clamp(pin, 0, 1.2)) * 500 + o * -200}px) rotate(${lerp(-8, -1.5, clamp(pin, 0, 1.1))}deg)`;
        const p = ease.inOutCubic(prog(t, at + 0.5, fly));
        const visible = len * p;
        rmask.style.strokeDasharray = `${visible} ${len + 1}`;
        route_el.style.strokeDasharray = dashes;
        const pt = route_el.getPointAtLength(visible), pt2 = route_el.getPointAtLength(Math.min(len, visible + 0.3));
        const [X, Y] = toPx(pt.x, pt.y);
        const ang = Math.atan2(pt2.y - pt.y, pt2.x - pt.x) * 180 / Math.PI;
        plane.style.left = X + 'px'; plane.style.top = Y + 'px';
        plane.style.opacity = p > 0 ? 1 : 0;
        plane.style.transform = `translate(-50%,-50%) rotate(${ang + 90}deg) scale(${1 + 0.3 * Math.sin(Math.PI * p)})`;
        const drop = (pEl, st) => {
          const q = prog(t, st, 0.5);
          pEl.style.opacity = q > 0 ? 1 : 0;
          pEl.style.transform = `translate(-50%,-100%) translateY(${(1 - ease.outBack(q)) * -80}px)`;
        };
        drop(pa, at + 0.3);
        drop(pb, at + 0.4 + fly);
        if (info) {
          const q = ease.spring(prog(t, at + 0.7 + fly, 0.7));
          info.style.opacity = clamp(q * 3); info.style.transform = `translateX(-50%) rotate(${lerp(10, 3, clamp(q, 0, 1.1))}deg) scale(${clamp(q, 0, 1.2)})`;
        }
      };
    },
  };

  (SPEC.elements || []).forEach(g => {
    const b = builders[g.type];
    if (!b) throw new Error('Bilinmeyen grafik: ' + g.type);
    updaters.unshift(b(g));
  });

  window.renderAt = t => { updaters.forEach(u => u(t)); };
  window.READY = true;
})();
