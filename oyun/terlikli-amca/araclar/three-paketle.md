# vendor/three.min.js nasıl üretildi

three.js r158 çekirdeği + GLTFLoader + SkeletonUtils, tek IIFE dosyası (window.THREE).

```sh
mkdir paket && cd paket && npm init -y && npm i three@0.158.0 esbuild@0.24
cat > giris.js <<'JS'
import * as THREE from 'three';
import { GLTFLoader } from 'three/examples/jsm/loaders/GLTFLoader.js';
import * as SkeletonUtils from 'three/examples/jsm/utils/SkeletonUtils.js';
window.THREE = Object.assign({}, THREE, { GLTFLoader, SkeletonUtils });
JS
npx esbuild giris.js --bundle --minify --format=iife --legal-comments=none --outfile=three.min.js
```

Lisans: three.js MIT (vendor/three-LICENSE.txt).

Modeller meshopt sıkıştırması olmadan saklanır (çözücü gerekmesin): `npx @gltf-transform/cli copy girdi.glb cikti.glb`.

Paketledikten sonra `node araclar/three-yamala.mjs` çalıştır: GLTFLoader içindeki WebP/AVIF test görsellerini (data: URI) çıkarır, yoksa herkese açık artifact açılmıyor.
