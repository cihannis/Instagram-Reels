# Terlikli Amca Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Telefonda oynanan, bas-tut-bırak ile adım attırılan, ragdoll düşüşlü sonsuz yürüme oyunu (tek HTML).
**Architecture:** Tek `index.html`; sabit adımlı (1/120 s) simülasyon, yürürken kinematik poz (2 kemikli bacak IK), düşüşte Verlet ragdoll. Canvas çizim, WebAudio ses. Test kancası `window.__game`.
**Tech Stack:** HTML5 Canvas, vanilla JS, WebAudio; test: Node + Playwright (önceden kurulu).
**Spec:** docs/superpowers/specs/2026-12-20-terlikli-amca-design.md

## Global Constraints
- Dış kütüphane/CDN/ağ isteği yok; tek dosya `oyun/terlikli-amca/index.html`.
- Dikey ekran, dokunmatik öncelikli (Pointer Events), klavye Space de çalışır.
- Arayüz Türkçe. Özgün karakter/görünüm.
- Dünya birimi metre. Ayak uzunluğu 0.24 m. Uzanma r = 0.10 + v·t; v = 1.2 m/s (0 m) → 2.0 m/s (300 m+). r > 1.40 → "split" düşüşü.
- Tehlike genişliği ≤ 0.90 m, tehlikeler arası güvenli boşluk ≥ 0.45 m (her zaman çözülebilir).
- Ayak aralığı [x−0.12, x+0.12] bir tehlikeyle > 0.04 m örtüşürse düşüş (sebep = tehlike türü).

## Review Focus
- Parmak ekrandan dışarı kayınca / pointercancel → bırakma sayılmalı, takılı kalmamalı.
- Uygulama arka plana atılırsa (visibilitychange) basılıyken → oyun duraklar, geri gelince parmak kalkmış sayılır.
- 120 Hz ekranlarda oyun hızı aynı olmalı (sabit zaman adımı).
- İkinci parmak / çift dokunma → yok sayılır.
- Ekran döndürme/boyut değişimi → yeniden ölçekleme, oyun bozulmaz.

---

### Task 1: Oyun çekirdeği + test kancası
**Files:** Create `oyun/terlikli-amca/index.html`, `oyun/terlikli-amca/test.mjs`
**Interfaces (Produces):** `window.__game = { reset(seed:number), manual(on:boolean), tick(sec:number), press(), release(), state():{mode:'menu'|'play'|'fall'|'over', front:number, back:number, reach:number, holding:boolean, dist:number, best:number, reason:string|null}, hazards():Array<{x:number,w:number,type:string}> }`
- [ ] Test: `otomatik oyuncu 60 m düşmeden gider` (tehlike listesinden güvenli iniş için tutma süresi hesaplar).
- [ ] Test: `tehlikeye basınca düşer` (sebep tehlike türü), `uzun tutunca split`.
- [ ] Çalıştır → FAIL; çekirdeği yaz (seed'li RNG mulberry32, tehlike üretimi, adım durumu); → PASS; commit.

### Task 2: Çizim (amca, mahalle, tehlikeler)
- [ ] Amca: kasket, bıyık, yelek, terlik, file poşet; bacak IK, kol sallanması. Arka plan: paralaks renkli mahalle evleri. Tehlikeler: çatlak, muz kabuğu, su birikintisi, uyuyan kedi.
- [ ] Playwright ekran görüntüsü (390×844) al, gözle kontrol; commit.

### Task 3: Düşüş, menü, skor, ses
- [ ] Test: `düşünce over moduna geçer`, `en iyi skor localStorage'a yazılır ve reset sonrası korunur`.
- [ ] Verlet ragdoll (pozdan başlatılır, ileri momentum), tehlikeye göre komik balon ("Hoppaa!", "Vay terliğim!", "Pisst!", "Of dizim!", "Ayyy!"), bitiş ekranı, menü/ipucu, WebAudio sesleri. → PASS; commit.

### Task 4: Sağlamlık + yayın
- [ ] Test: `pointercancel bırakma sayılır`, `visibility hidden duraklatır`, `ikinci parmak yok sayılır`.
- [ ] Uygula → PASS; claude.ai artifact olarak yayınla, linki gönder; commit + push.
