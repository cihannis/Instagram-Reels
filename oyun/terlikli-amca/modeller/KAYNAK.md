# 3D modeller

## amca.glb (Terlikli Amca)
Bu proje için **Blender** (ücretsiz, açık kaynak) ile koddan modellendi: `araclar/amca-blender.py`. Özgün çalışma, oyunun kendi varlığıdır.
Yeniden üretmek: `pip install bpy` → `python araclar/amca-blender.py ham.glb` → `gltf-transform weld` + `quantize` → `node araclar/modelleri-paketle.mjs`.

## Diğerleri
Esnaf ve eşyalar **Kenney** (https://kenney.nl) paketlerinden, **CC0 1.0** (kamu malı) lisanslı: ticari kullanım serbest, isim vermek zorunlu değil.
GLB biçimine çevrilmiş kopyalar: https://huggingface.co/datasets/codepawl/kenney-glb (`objects/` katmanı).

| Dosya | Kenney paketi |
|---|---|
| character-male-a/b/d/e/f | Mini Characters |
| animal-cat | Cube Pets |
| banana, apple, orange, pear, donut, cup-tea | Food Kit |
| stoolBar, chair, tableRound, pottedPlant, plantSmall1, trashcan | Furniture Kit |
| display-fruit, display-bread, display-cans, display-flowers | Mini Shop |
| detail-light-single, detail-bench, tree-small | Retro Urban Kit |

amca.glb yüklenemezse yedek olarak Kenney character-male-b kullanılır (renkleri değiştirilmiş, kasketli).
Teşekkürler Kenney!
