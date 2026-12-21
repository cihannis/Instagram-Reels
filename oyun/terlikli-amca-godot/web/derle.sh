#!/bin/bash
# Web derlemesi: Godot dışa aktarımı + .pck'yi JS içine göm (artifact sunucusu .pck sunmuyor) + özel kabuk
set -e
cd "$(dirname "$0")/.."
G=${GODOT:-godot}
OUT=${1:-build/site}
mkdir -p build/web "$OUT"
touch build/.gdignore
"$G" --headless --path . --export-release "Web" build/web/index.html
cp build/web/index.js build/web/index.wasm build/web/index.audio.worklet.js build/web/index.audio.position.worklet.js "$OUT"/ 2>/dev/null || cp build/web/index.js build/web/index.wasm "$OUT"/
python3 - "$OUT" <<'PY'
import base64, os, sys
out = sys.argv[1]
pck = open('build/web/index.pck', 'rb').read()
open(os.path.join(out, 'oyun-paketi.js'), 'w').write("window.OYUN_PAKETI='" + base64.b64encode(pck).decode() + "';\n")
html = open('web/kabuk.html').read().replace('WASM_BOYUT', str(os.path.getsize('build/web/index.wasm')))
open(os.path.join(out, 'index.html'), 'w').write(html)
print('pck', len(pck), 'bayt')
PY
cp fontlar/OFL.txt "$OUT"/BANGERS-OFL.txt
ls -la "$OUT"
