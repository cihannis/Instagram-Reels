# vendor/three.min.js nasıl üretildi

three.js r158 çekirdeği + GLTFLoader + MeshoptDecoder + SkeletonUtils, tek IIFE dosyası (window.THREE).

```sh
mkdir paket && cd paket && npm init -y && npm i three@0.158.0 esbuild@0.24
cat > giris.js <<'JS'
import * as THREE from 'three';
import { GLTFLoader } from 'three/examples/jsm/loaders/GLTFLoader.js';
import { MeshoptDecoder } from 'three/examples/jsm/libs/meshopt_decoder.module.js';
import * as SkeletonUtils from 'three/examples/jsm/utils/SkeletonUtils.js';
window.THREE = Object.assign({}, THREE, { GLTFLoader, MeshoptDecoder, SkeletonUtils });
JS
npx esbuild giris.js --bundle --minify --format=iife --legal-comments=none --outfile=three.min.js
```

Lisans: three.js MIT (vendor/three-LICENSE.txt); meshoptimizer çözücüsü MIT (Arseny Kapoulkine).
