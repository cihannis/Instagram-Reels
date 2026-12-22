# 3D modeller

## amca.glb (Terlikli Amca)
Bu proje için **Blender** (ücretsiz, açık kaynak) ile koddan modellendi: `araclar/amca-blender.py`. Özgün çalışma, oyunun kendi varlığıdır.
Yeniden üretmek: `pip install bpy` → `python araclar/amca-blender.py ham.glb` → `gltf-transform weld` + `quantize` → `node araclar/modelleri-paketle.mjs`.

## esnaf-*.glb (bakkal, manav, simitçi, berber, kahvedeki iki dayı, kovalayan teyze)
Amca ile aynı tarzda Blender ile koddan modellendi: `araclar/esnaf-blender.py` (özgün). Yeniden üretmek:
`python araclar/esnaf-blender.py <klasör>` → her biri için `gltf-transform weld` + `simplify --ratio 0.4 --error 0.004` + `quantize`.

## engel-*.glb (güvercin, plastik top, kova + paspas)
Blender ile koddan modellendi: `araclar/engel-blender.py` (özgün). Aynı adımlar, `simplify --ratio 0.6`.

## sokak-*.glb (fener direği, bank, çöp kutusu) ve engel-kedi.glb (uyuyan sarman)
Blender ile koddan modellendi: `araclar/sokak-blender.py` (özgün). Aynı adımlar, `simplify --ratio 0.6 --error 0.003`.

## Diğerleri
Eşyalar **Kenney** (https://kenney.nl) paketlerinden, **CC0 1.0** (kamu malı) lisanslı: ticari kullanım serbest, isim vermek zorunlu değil.
GLB biçimine çevrilmiş kopyalar: https://huggingface.co/datasets/codepawl/kenney-glb (`objects/` katmanı).

| Dosya | Kenney paketi |
|---|---|
| banana, apple, orange, pear, donut, cup-tea | Food Kit |
| stoolBar, chair, tableRound, pottedPlant, plantSmall1 | Furniture Kit |
| display-fruit, display-bread, display-cans, display-flowers | Mini Shop |
| tree-small | Retro Urban Kit |

Teşekkürler Kenney!
