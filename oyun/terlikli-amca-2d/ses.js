// Sesler ve özgün 9/8'lik müzik: hepsi WebAudio ile kodla üretilir, ses dosyası yok.
(function () {
'use strict';
let ac = null, out = null, wet = null, noiseBuf = null, comp = null, mz = null, mzT = 0, mzI = 0, duruyor = false, muted = false, yan = 1;
try { muted = localStorage.getItem('defter.sessiz') === '1'; } catch (e) {}
function ctx() { if (muted) return null; if (!ac) { const AC = window.AudioContext || window.webkitAudioContext; if (!AC) return null; kur(new AC()); } if (ac.state === 'suspended' && !duruyor) ac.resume(); return ac; }
  function kur(c) {
      ac = c; mz = null; mzI = 0;
      // ana zincir: sıkıştırıcı + hafif oda yankısı
      comp = ac.createDynamicsCompressor();
      comp.threshold.value = -18; comp.knee.value = 12; comp.ratio.value = 3; comp.attack.value = 0.004; comp.release.value = 0.2;
      const master = ac.createGain(); master.gain.value = 0.9;
      comp.connect(master); master.connect(ac.destination);
      out = ac.createGain(); out.connect(comp);
      const conv = ac.createConvolver();
      const len = Math.floor(ac.sampleRate * 0.7), ir = ac.createBuffer(2, len, ac.sampleRate);
      for (let ch = 0; ch < 2; ch++) { const d = ir.getChannelData(ch); for (let i = 0; i < len; i++) d[i] = (Math.random() * 2 - 1) * Math.pow(1 - i / len, 3.2); }
      conv.buffer = ir;
      wet = ac.createGain(); wet.gain.value = 0.16;
      out.connect(conv); conv.connect(wet); wet.connect(comp);
      noiseBuf = ac.createBuffer(1, ac.sampleRate, ac.sampleRate);
      const d = noiseBuf.getChannelData(0);
      for (let i = 0; i < d.length; i++) d[i] = Math.random() * 2 - 1;
  }
  function dest(pan) {
    if (!pan || !ac.createStereoPanner) return out;
    const p = ac.createStereoPanner(); p.pan.value = pan; p.connect(out); return p;
  }
  function env(g, t0, a, peak, dur) {
    g.gain.setValueAtTime(0.0001, t0);
    g.gain.exponentialRampToValueAtTime(peak, t0 + a);
    g.gain.exponentialRampToValueAtTime(0.0001, t0 + dur);
  }
  // filtreli gürültü; freq dizisi verilirse süpürür
  function noise(t0, dur, type, f0, f1, q, peak, a = 0.003, pan = 0) {
    const s = ac.createBufferSource(); s.buffer = noiseBuf;
    s.playbackRate.value = 0.8 + Math.random() * 0.4;
    const f = ac.createBiquadFilter(); f.type = type; f.Q.value = q;
    f.frequency.setValueAtTime(f0, t0); f.frequency.exponentialRampToValueAtTime(f1, t0 + dur);
    const g = ac.createGain(); env(g, t0, a, peak, dur);
    s.connect(f); f.connect(g); g.connect(dest(pan));
    s.start(t0, Math.random() * 0.5); s.stop(t0 + dur + 0.05);
  }
  function osc(t0, dur, type, f0, f1, peak, a = 0.01, pan = 0, lp = 6000) {
    const o = ac.createOscillator(); o.type = type;
    o.frequency.setValueAtTime(f0, t0); o.frequency.exponentialRampToValueAtTime(f1, t0 + dur);
    const f = ac.createBiquadFilter(); f.type = 'lowpass'; f.frequency.value = lp;
    const g = ac.createGain(); env(g, t0, a, peak, dur);
    o.connect(f); f.connect(g); g.connect(dest(pan));
    o.start(t0); o.stop(t0 + dur + 0.05);
    return o;
  }
  function bell(t0, f, peak, dur = 1.4) {
    [[1, 1], [2.76, 0.45], [5.4, 0.22], [8.9, 0.1]].forEach(([r, a]) => osc(t0, dur / r ** 0.4, 'sine', f * r, f * r * 0.999, peak * a, 0.003));
  }
  // sayılar: re'den yarım ses; '-' uzat, '.' sus. Her satır bir ölçü (9 sekizlik); 16 ölçü döner.
  const EZGI = ['7 8 7 5 4 5 7 - -', '5 7 5 4 1 4 5 - -', '4 5 4 1 0 1 4 5 4', '1 - 0 - . 0 0 - .',
    '7 8 7 5 4 5 7 - -', '5 7 5 4 1 4 5 - -', '4 5 7 8 10 8 7 5 4', '5 4 1 - 0 - 0 - .',
    '12 - 10 12 13 12 10 8 7', '8 - 7 8 10 8 7 5 4', '7 - 5 7 8 7 5 4 1', '4 1 0 - . 7 7 - .',
    '12 - 10 12 13 12 10 8 7', '8 - 7 8 10 8 7 5 4', '4 5 7 5 4 1 4 1 0', '0 - - - . 0 12 - -'].map(m => m.split(' '));
  const KOK = [0, 5, 0, 0, 0, 5, 1, 0, 5, 0, 1, 0, 5, 0, 1, 0];                       // ölçünün bas sesi
  const AKOR = { 0: [0, 4, 7], 1: [1, 5, 8], 5: [5, 8, 12] };
  const hz = n => 293.66 * Math.pow(2, n / 12);
  function mnota(t, dur, type, f, peak, lp, a = 0.008) {
    const o = ac.createOscillator(), f1 = ac.createBiquadFilter(), g1 = ac.createGain();
    o.type = type; o.frequency.value = f; f1.type = 'lowpass'; f1.frequency.setValueAtTime(lp, t); f1.frequency.exponentialRampToValueAtTime(Math.max(200, lp * 0.45), t + dur);
    env(g1, t, a, peak, dur); o.connect(f1); f1.connect(g1); g1.connect(mz); o.start(t); o.stop(t + dur + 0.03); return o;
  }
  function mvur(t, tip) {
    if (tip === 'dum') mnota(t, 0.16, 'sine', 92, 0.34, 900, 0.003).frequency.exponentialRampToValueAtTime(58, t + 0.14);
    else {
      const s = ac.createBufferSource(), f = ac.createBiquadFilter(), g1 = ac.createGain(), k = tip === 'tek' ? 1 : 0.4;
      s.buffer = noiseBuf; f.type = 'bandpass'; f.frequency.value = tip === 'tek' ? 2300 : 5200; f.Q.value = 1.3; env(g1, t, 0.002, 0.17 * k, 0.05); s.connect(f); f.connect(g1); g1.connect(mz); s.start(t, Math.random() * 0.5); s.stop(t + 0.08);
    }
  }
  function mvurus(i, t, e) {   // i: şarkının kaçıncı sekizliği, e: sekizlik süresi
    const b = Math.floor(i / 9) % 16, k = i % 9, m = EZGI[b], n = m[k];
    if (n !== '-' && n !== '.') {
      let u = 1; while (k + u < 9 && m[k + u] === '-') u++;
      const d = e * u * 0.94, f = hz(+n), o = mnota(t, d, 'square', f, 0.075, 1500, 0.018);        // klarnet
      if (u > 1) { const l = ac.createOscillator(), lg = ac.createGain(); l.frequency.value = 5.6; lg.gain.value = f * 0.011; l.connect(lg); lg.connect(o.frequency); l.start(t + e * 0.6); l.stop(t + d); }
      else { o.frequency.setValueAtTime(f * 0.972, t); o.frequency.exponentialRampToValueAtTime(f, t + 0.03); }   // sese hafif kayarak girer
      mnota(t, Math.min(d, 0.3), 'triangle', f * 2, 0.022, 3200, 0.004);
    }
    const kok = KOK[b];
    if (k === 0 || k === 4 || k === 6) mnota(t, e * 1.5, 'triangle', hz(kok - 24 + (k === 4 ? 7 : 0)), 0.2, 700, 0.006);
    if (k === 2 || k === 5 || k === 8) for (const q of AKOR[kok]) mnota(t + q * 0.0012, 0.16, 'sawtooth', hz(q), 0.022, 2400, 0.003);
    if (k === 0 || k === 4) mvur(t, 'dum'); else if (k === 2 || k === 6 || k === 8) mvur(t, 'tek'); else mvur(t, 'ka');
    if (b % 4 === 3 && k > 5) mvur(t + e / 2, 'ka');
  }
  // müzik katı (genlik) duruma göre: düşüşte kısılır; teyze yaklaşınca hızlanır
  function muzikCal(kat, hizli) {
    if (!ac || muted || duruyor) return;
    const n = ac.currentTime;
    if (!mz) { mz = ac.createGain(); mz.gain.value = 0.0001; mz.connect(comp); const y = ac.createGain(); y.gain.value = 0.35; mz.connect(y); y.connect(wet); mzT = n + 0.15; }
    mz.gain.setTargetAtTime(Math.max(0.0001, 0.55 * kat), n, 0.12);
    if (mzT < n - 0.3) mzT = n + 0.05;                                          // sekme uyuduysa birikmiş notaları çalma
    const e = 0.172 / hizli;
    while (mzT < n + 0.22) { mvurus(mzI++, mzT, e); mzT += e; }
  }

const cal = f => { const c = ctx(); if (c && !duruyor) f(c.currentTime + 0.004); };
window.Ses = {
  ac() { duruyor = false; ctx(); }, sessiz: () => muted,
  degistir() { muted = !muted; try { localStorage.setItem('defter.sessiz', muted ? '1' : '0'); } catch (e) {} this.duraklat(muted); },
  duraklat(on) { duruyor = on; if (!ac) return; if (on) ac.suspend(); else ctx(); },
  muzik: muzikCal,
  kalk() { cal(t => noise(t, 0.2, 'bandpass', 700, 2200, 0.9, 0.05, 0.06)); },
  adim() { cal(t => { yan = -yan; const k = 0.9 + Math.random() * 0.2; noise(t, 0.045, 'bandpass', 2600 * k, 1500 * k, 1.1, 0.5, 0.002, yan * 0.12); osc(t, 0.09, 'sine', 150 * k, 70, 0.22, 0.004); noise(t + 0.06, 0.035, 'bandpass', 2000 * k, 1300 * k, 1.3, 0.22, 0.002); }); },
  aferin() { cal(t => [784, 988, 1175].forEach((f, i) => bell(t + i * 0.08, f, 0.06, 0.8))); },
  teyze() { cal(t => [[0, 0.16, 430, 610], [0.18, 0.26, 640, 380]].forEach(([d, l, a, b]) => osc(t + d, l, 'sawtooth', a, b, 0.05, 0.02, -0.4, 1500))); },
  dus(n) { cal(t => { osc(t + 0.02, 0.7, 'triangle', 1150, 260, 0.08, 0.02, 0, 3000); if (n === 'leke') { noise(t, 0.4, 'bandpass', 3200, 700, 0.8, 0.35, 0.004); noise(t, 0.25, 'lowpass', 900, 300, 0.7, 0.25, 0.003); } else if (n === 'ayrildi') noise(t + 0.03, 0.3, 'bandpass', 1500, 4200, 3, 0.28, 0.01); else if (n === 'terlik') { noise(t, 0.06, 'bandpass', 2200, 1200, 0.8, 0.7, 0.001); osc(t, 0.1, 'sine', 210, 90, 0.25, 0.002); } }); },
  gum() { cal(t => { osc(t, 0.4, 'sine', 95, 38, 0.45, 0.003); noise(t, 0.22, 'lowpass', 600, 150, 0.7, 0.4, 0.002); }); },
  not() { cal(t => { for (let i = 0; i < 3; i++) noise(t + 0.16 + i * 0.07, 0.06, 'bandpass', 3200, 2400, 2.5, 0.12, 0.01); }); }   // kırmızı kalem
};
})();
