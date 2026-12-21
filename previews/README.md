# Previews

- `landmarks/*.png`: preview top-down dan isometrik modul original; warna adalah
  representasi skematik, bukan tekstur Minecraft.
- `analysis_demo.png`, `plan_demo.png`: demo SYNTHETIC dengan label merah. Ini
  bukan terrain vanilla, seed terpilih, atau layout final.
- `analysis.png`, `plan.png`, dan render dunia final akan dibuat oleh
  `analysis/analyze_world.py` setelah world Java 1.21 nyata tersedia.

Semua 32 gambar landmark (top-down dan isometrik) telah diperiksa visual selama
iterasi. `contact_topdown.png` dan `contact_isometric.png` adalah contact sheet
untuk review cepat. Kastil, katedral, menara jam, ibu kota, small town, fort,
rumah, bridge, dan ruins direvisi untuk siluet, fasad, roof, atau akses yang jelas.

Demo 512 memiliki 26 situs/28 road requests; demo 256 memiliki 5 situs/4 road
requests dengan footprint fisik yang sama seperti modul. Keduanya tetap synthetic
dan tidak merupakan koordinat kingdom final.
