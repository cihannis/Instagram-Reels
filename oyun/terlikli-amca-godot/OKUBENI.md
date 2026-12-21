# Terlikli Amca — Godot 4.8 sürümü

Aynı oyunun Godot motoruyla baştan yazılmış hali (HTML/Three.js sürümü `../terlikli-amca/` klasöründe duruyor).
Görsel, ses ve geometri dosyası yok: hepsi kodla üretiliyor. Tek dış dosya Bangers yazı tipi (SIL OFL, `fontlar/OFL.txt`).

## Dosyalar
- `betikler/oyun.gd`: oyun mantığı (adım, uzama, iniş, tehlikeler, esnaf, ragdoll, rekor). Çizimden bağımsız.
- `betikler/sahne.gd`: 3D çizgi roman sahnesi (sokak, evler, dükkânlar, esnaf, tehlikeler, amca).
- `betikler/geo.gd`: kodla geometri + birleştirici (az çizim çağrısı).
- `betikler/arayuz.gd`: skor, menü, bitiş paneli, balonlar, efekt yazıları.
- `betikler/ses.gd`: kodla ses sentezi (filtreli gürültü, osilatör, yankı).
- `betikler/ana.gd`: girdi, sabit adımlı döngü (1/120 sn), kayıt, otomatik kalite, tarayıcı test kancası.
- `golgeler/`: toon ışık + yarım ton, ekran uzayında mürekkep konturu, gökyüzü, berber direği.

## Testler (başsız)
    godot --headless --path . --script res://testler/mantik_testi.gd
    godot --headless --path . --script res://testler/sahne_testi.gd
    godot --headless --path . --script res://testler/ses_testi.gd

## Web derlemesi
    GODOT=/yol/godot web/derle.sh build/site
Web dışa aktarım şablonları (4.8, tek iş parçacıklı) gerekir. `.pck` dosyası `oyun-paketi.js` içine gömülür.

## Android
`export_presets.cfg` içine Android ön ayarı eklenip GitHub Actions ile APK/AAB derlenecek (sonraki adım).
