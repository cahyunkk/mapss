# Aeria / mapss

Original fantasy-kingdom modules and world-analysis tools for **Minecraft Java
Edition 1.21 / DataVersion 3953**. The kingdom is named **Aeria**; all names,
layouts, and generators in this repository are original.

> **Status penting (2026-12-20):** 32 modul offline, generator, analyzer,
> validator, dan preview sudah dikerjakan. Java 21, server vanilla 1.21, dan
> Paper 1.21 build 130 telah dijalankan pada world **disposable**. World final
> kingdom 1024×1024 + margin **belum dihasilkan**; `base_world/vanilla` hanya
> world analisis read-only, `output/world/` adalah placeholder, dan `sites.json`
> tetap `pending_world_analysis`. FAWE paste dan verifikasi in-game juga masih
> pending. Jangan mengklaim kingdom final selesai sebelum seluruh verifikasi
> di bawah lulus.
>
> Candidate terrain seed **991827**, origin **(0,0)** telah dianalisis sebagai
> disposable: 9.216/9.216 chunk full dan layout 47 situs/49 road requests
> disimpan sebagai candidate dengan terrain adaptation wajib. Audit step 1
> menemukan slope ekstrem dan water samples; offline adaptation plan sudah
> dibuat di `output/verification/candidate-991827/adaptation/`, tetapi world
> belum diubah dan verifikasi final tetap pending. `sites.json` root tetap
> `pending_world_analysis`.

## Apa yang sudah tersedia

- 32 modul Sponge Schematic v2 di `output/schem/`, termasuk ibu kota bertembok,
  Kastil Vaeloria, katedral gothic, gerbang, small town, fort, menara jam,
  kincir, enam karakter desa, reruntuhan/dungeon, menara kristal, pohon raksasa, jembatan, rumah,
  ladang, dan dekorasi.
- Parser block-state dan registry Java 1.21 di `data/blocks_1.21.json`.
- Builder dengan primitif box, hollow box, cylinder, sphere, dome, line, ring,
  stairs, slab, door, trapdoor, fence/wall, window, arch, pitched/stepped roof,
  tower, battlements, spiral stairs, bridge, rotasi 4 arah, dan `blit`.
- Sponge v2 reader/writer dengan gzip NBT, palette, unsigned varint, dan urutan
  block `x + z*Width + y*Width*Length`.
- Read-only Anvil/region reader untuk Java 1.21: gzip/zlib/uncompressed chunks,
  paletted block states/biomes, heightmaps, air, dan tree density. Sudah diuji
  pada chunk vanilla 1.21 nyata; hanya chunk `full` yang dipakai untuk terrain.
- Terrain-scored site selection dengan exact module footprints dan deterministic
  rotasi 90°, A* roads dengan penalty slope/water/forest, bridge requests, dan
  fading trails. Collision memakai rotated rectangles; conservative circumscribed
  radii hanya untuk terrain search dan fallback records lama.
- Local terrain adaptation helpers dengan protected-border mask.
- Validator schematic/world, collision/foundation/lighting checks, optional
  headless server smoke test, dan FAWE placement template.
- Top-down/relief dan isometric voxel previews. Preview adalah representasi
  skematik, bukan tekstur atau render game yang sesungguhnya.

## Verifikasi yang benar-benar sudah dijalankan

| Pemeriksaan | Status saat penulisan README |
|---|---|
| Unit tests (`unittest`) | **39 tes lulus**; jalankan ulang perintah di bawah |
| Schematic round-trip dan Java block registry | 32 modul dibangun dan dibaca ulang tanpa mismatch |
| Exact 1.21 registry provenance | `minecraft-data@3.120.0`: npm entry `1.21` memetakan `1.21.1/blocks.json`; **1.060/1.060 compact entries exact match** |
| Footprint/rotation audit | Katedral `78×114` mempunyai conservative circumradius 70; collision exact memakai rotated rectangles, termasuk edge-touch dan manifest mismatch tests |
| Demo synthetic 512 | 23 situs, 25 road requests, 0 footprint overlap pada check offline; verifikasi vanilla dan footprint-wide terrain tetap pending |
| Demo synthetic 256 | 6 situs, 8 road requests; tetap synthetic, bukan koordinat final |
| Candidate terrain seed 991827 | Origin `(0,0)`; **9.216 chunk full**, 47 situs/49 road requests; offline adaptation plan tersedia, tetapi world belum diubah dan audit final tetap pending |
| Preview visual | Top-down dan isometric landmark sudah diperiksa dan direvisi |
| World validator pada world vanilla nyata | **Lulus format** pada world disposable: DataVersion 3953, 400 chunk full, 1.364 chunk parsial dipisahkan; bukan validasi kingdom final |
| Analisis terrain nyata | **Disposable 256×256**: 256/256 chunk full, 3 situs/2 road requests; warning karena area kecil, bukan koordinat final |
| Paper server smoke test | **Lulus** dengan Paper 1.21 build 130 + cache offline; server mencapai `Done` dan berhenti bersih |
| Base-world hash recheck | **Lulus** untuk 15 entri manifest world disposable; bukan verifikasi world final |
| Border identity dengan world dasar | **Pending** untuk kingdom final; border default vanilla dikenali, custom border belum diterapkan |
| FAWE paste | **Pending** — FAWE belum diinstal/dijalankan; tidak ada paste |
| In-game lighting, mob spawning, tekstur | **Manual/pending** — belum diverifikasi di game |

Demo hanya menguji algoritma pada terrain sintetis. File `sites_demo.json`,
`previews/*demo.png`, dan `output/demo/` diberi label demo dan tidak boleh
dijadikan koordinat kingdom final.

## Quick start offline

Dari root repository:

```bash
python3 -m venv .venv
.venv/bin/python -m pip install --upgrade pip
.venv/bin/pip install -r requirements.txt
.venv/bin/python -m unittest discover -s tests -v
.venv/bin/python tools/build_schematics.py
.venv/bin/python tools/build_demo.py --size 512
.venv/bin/python tools/validator.py --schem-dir output/schem --json
```

`tools/build_schematics.py` juga dapat dipanggil sebagai modul:

```bash
.venv/bin/python -m tools.build_schematics
```

Hasil utama:

```text
output/schem/*.schem
output/schem/manifest.json
previews/landmarks/*.png
previews/landmarks/*_iso.png
sites_demo.json
previews/analysis_demo.png
previews/plan_demo.png
output/demo/
```

## Arsitektur dan konvensi

```text
PLAN.md, PROGRESS.md, README.md
core/          config, blocks, builder, schematic, terrain_adapt, world_io
analysis/      analyze_world, site_selection, roads, offline terrain adaptation, synthetic demo
data/          compact Java block/property registry and provenance
generators/    houses, towers, villages, trees, fields, decor
landmarks/     capital, castle, cathedral, gates, clock, ruins, crystal, etc.
tools/         build, preview, validator, collision, server test, FAWE plan
tests/         unit tests and synthetic Anvil fixtures
base_world/    disposable vanilla 1.21 analysis world — read-only, not final
output/world/  final-world destination — currently NOT a world
output/schem/  offline modules and manifest
output/verification/ runtime and disposable-world verification reports
previews/      analysis, plan, and landmark images
sites.json     final sites after real analysis; currently pending
```

Koordinat mengikuti Minecraft Java: **+X timur, +Z selatan, +Y naik**. Secara
default kingdom adalah `[0,1024) × [0,1024)` dengan margin 256 blok. Candidate
terrain memakai seed `991827`, origin `(0,0)`, dan disimpan terpisah di
`output/verification/candidate-991827/`; ini **bukan pemilihan world final**.
Analisis disposable awal memakai seed `184729` dan area 256×256 di sekitar
`(-128,-128)`. Posisi final dan penerapan terrain adaptation pada working world
harus diselesaikan sebelum candidate dipromosikan ke `sites.json` root.

Modul menggunakan local `y=0` sebagai lapisan fondasi terendah. Placement plan
memakai offset fondasi `-2`; sebelum paste, sesuaikan dengan terrain nyata dan
pastikan fondasi menyentuh tanah tanpa floating blocks.

## Koordinat, ringkasan, dan perbaikan berikutnya

| Item | Koordinat/status saat ini |
|---|---|
| Kingdom Aeria | candidate seed `991827`, origin `(0,0)`, `[0,1024) × [0,1024)`, margin 256; final pending |
| Ibu kota / Kastil Vaeloria | koordinat candidate tersedia; terrain adaptation/final review pending |
| Katedral Aeria / plaza patung | situs `cathedral` tersendiri; koordinat candidate tersedia |
| Desa, kincir, menara, fort, small town, ruins | koordinat candidate tersedia; jangan pakai demo sebagai final |
| Spawn | pending, harus dekat ibu kota final |
| Demo synthetic | `sites_demo.json` (512: 23 situs) hanya untuk test algoritma |

Ringkasan: 32 schematic original, reader/writer Sponge v2, analyzer Anvil,
generator berparameter, **39 test lulus**, dan seluruh preview landmark telah
diperiksa. Paper smoke test pada world disposable **lulus**; dunia final, seed
final, koordinat final, terrain adaptation, FAWE paste, dan verifikasi in-game
**belum selesai**.

Perbaikan berikutnya yang paling berdampak:

1. Perluas world disposable ke area kingdom + margin yang lengkap, lalu jalankan
   analyzer dengan compression deflate dan registry exact 1.21.
2. Pilih seed/origin dari terrain nyata, lalu validasi jarak capital–cathedral,
   road/bridge, dan footprint seluruh situs.
3. Dapatkan FAWE yang kompatibel dengan Paper 1.21, terapkan modul bertahap pada
   working copy, periksa fondasi, lighting, struktur vanilla, dan sambungan chunk luar.
4. Ulangi Paper headless test dan review in-game sebelum menulis `output/world`
   sebagai deliverable final.

## Workflow dunia nyata di komputer Anda

Bagian ini adalah workflow untuk world nyata di komputer Anda. Java/Paper sudah
pernah diuji di sandbox, tetapi kingdom final masih membutuhkan area lengkap dan
verifikasi berikut. Jangan menjalankan paste pada world dasar.

### 1. Siapkan Java, Paper, Chunky, dan FAWE

1. Instal Java 21 (Temurin/OpenJDK 21) dan verifikasi `java -version`.
2. Unduh Paper server untuk **Minecraft Java 1.21**, Chunky yang kompatibel,
   dan FAWE/WorldEdit yang kompatibel dari sumber resmi masing-masing.
3. Buat server baru dan backup server.properties sebelum mengubahnya. Contoh
   parameter yang relevan (sesuaikan dengan instalasi Anda):

   ```properties
   level-name=world
   level-seed=184729
   level-type=minecraft\:normal
   generate-structures=true
   online-mode=false
   spawn-protection=0
   max-tick-time=-1
   sync-chunk-writes=false
   region-file-compression=deflate
   ```

   **Jangan** menambahkan `/worldborder set`, WorldBorder plugin, atau membatasi
   dunia. `level-seed` adalah contoh kandidat; seed Anda sendiri selalu dipakai.
   `region-file-compression=deflate` dipilih karena reader offline mendukung
   gzip/zlib/uncompressed; LZ4 (compression type 4) dan chunk eksternal `.mcc`
   harus dikonversi melalui server terlebih dahulu sebelum analisis.
4. Jalankan server sekali agar world vanilla tergenerate, lalu pasang Chunky
   dan FAWE sesuai dokumentasi versi yang Anda unduh.

Dokumentasi referensi: [Paper server.properties](https://docs.papermc.io/paper/reference/server-properties/),
[Chunky commands](https://github.com/pop4959/Chunky/wiki/Commands),
[FAWE commands](https://github.com/IntellectualSites/FastAsyncWorldEdit-Documentation/wiki/Commands).

### 2. Pre-generate HANYA kingdom + margin

Untuk default `KINGDOM_SIZE=1024`, `MARGIN=256`, origin `(0,0)`:

- kingdom: X/Z `[0,1024)`;
- build area dengan margin: X/Z `[-256,1280)`;
- center Chunky: `(512,512)`;
- radius Chunky: `(1024 + 2×256) / 2 = 768` blok.

Dari server console (bukan chat, jadi tanpa slash):

```text
chunky world world
chunky center 512 512
chunky radius 768
chunky shape square
chunky selection
chunky start
```

Periksa `chunky selection` sebelum `start`. Untuk origin `(ox,oz)` dan size `S`,
gunakan:

```text
centerX = ox + S/2
centerZ = oz + S/2
radius  = (S + 2*MARGIN)/2
```

Jangan gunakan `chunky worldborder` untuk tugas ini; tugasnya adalah selection
manual, bukan world border. Hentikan/pause tugas setelah area selesai, lalu
matikan server dengan aman. Di luar area tersebut dunia tetap infinite dan
akan tergenerate vanilla saat pemain menjelajah.

### 3. Preserve base world dan buat working copy

Jangan mengedit world yang baru saja Anda simpan sebagai base. Buat salinan
terpisah, misalnya:

```bash
cp -a world output/base_world/vanilla
cp -a world output/working_world
```

Pastikan destination belum berisi world lain; jangan menimpa file milik Anda.
`output/base_world/vanilla` harus tetap read-only. Semua paste dan eksperimen
berikutnya memakai `output/working_world` atau salinan lain; jangan menulis ke
`base_world/`.

### 4. Analisis terrain dan pilih situs

Dari repository ini, dengan `.venv` yang sama:

```bash
.venv/bin/python analysis/analyze_world.py \
  --world output/working_world \
  --seed 184729 --kingdom-size 1024 --margin 256 \
  --origin-x 0 --origin-z 0 --step 4
```

Analyzer membaca `level.dat`, hanya chunk yang memotong build area, dan menulis:

```text
output/analysis/terrain.npz
output/analysis/metrics.json
output/analysis/roads.json
previews/analysis.png
previews/plan.png
sites.json
```

Untuk analisis disposable, tambahkan `--sites /path/to/disposable/sites.json`
dan `--preview-dir /path/to/disposable/previews` agar `sites.json` final dan
preview utama tidak tertimpa. Default tetap menulis `sites.json` di root untuk
workflow kingdom final.

Jika ada chunk yang belum di-pre-generate, ulangi Chunky untuk area tersebut.
Jangan mengisi chunk kosong dengan terrain buatan. `--fast` hanya untuk
pemeriksaan awal karena water/tree analysis menjadi tidak lengkap.

Tinjau `sites.json`, `previews/analysis.png`, dan `previews/plan.png`. Seed dan
origin final harus dicatat di `PLAN.md`. Bila seed atau origin berubah, ulangi
analisis dari world dasar yang sesuai.

### 5. Collision dan adaptasi terrain

```bash
.venv/bin/python tools/collision_check.py \
  --sites sites.json --terrain output/analysis/terrain.npz
```

Collision memakai footprint rectangle setelah rotasi 90°. Pemeriksaan terrain
memakai seluruh sampel di dalam footprint: bounds di luar grid, sampel unseen,
center di air, dan slope ekstrem dilaporkan. Sampel water di tepi footprint
menjadi warning untuk terrain adaptation. Dengan `--step 1`, water/slope
diperiksa per blok dalam footprint; fondasi, struktur vanilla, dan review
in-game tetap `pending`. Records lama tanpa footprint memakai fallback radius
konservatif dan ditandai di laporan.

Perbaiki overlap, situs di air, lereng ekstrem, atau fondasi yang mengambang.
Gunakan `core/terrain_adapt.py` untuk `clear_site`, `foundation`,
`retaining_wall`, `terrace`, dan `blend_edges` hanya pada tapak lokal. Zona
perbatasan kingdom harus tetap identik dengan world dasar.

Struktur vanilla yang bentrok diputuskan per kasus: jadikan bagian lore dan
sambungkan jalan, hapus dengan bersih bila benar-benar bentrok, atau geser situs.
Struktur vanilla di luar kingdom tidak boleh dihapus.

### 6. Build modul dan siapkan placement plan

```bash
.venv/bin/python tools/build_schematics.py
.venv/bin/python tools/placement_plan.py
```

Placement plan berada di `output/fawe/placement_plan.json` dan checklist ber-komentar di
`output/fawe/fawe_commands.txt`. Plan ini **belum dieksekusi** dan text file bukan
script siap jalan. Setiap placement menyimpan module, footprint, rotasi, pivot,
serta bounds X/Z; koordinatnya masih harus melewati terrain, collision, rotasi,
clipboard pivot, dan fondasi checks.

### 7. Paste dengan FAWE pada working copy

1. Salin file `.schem` ke `plugins/FastAsyncWorldEdit/schematics/` di server
   working copy (bukan folder world dasar).
2. Restart server working copy dan pastikan FAWE mengenali file dengan
   `//schem list`.
3. Untuk setiap placement, baca `rotation_pivot_xyz` dan
   `footprint.bounds_xz`. **Jangan menganggap `paste_xyz` sebagai center clipboard**:
   nilai itu adalah lower X/Z origin geometri setelah rotasi. Load module, terapkan
   rotasi dengan FAWE, dan verifikasi origin/pivot clipboard pada salinan kecil.
   Jalankan `//paste -n -a` untuk memeriksa selection tanpa paste; selection harus
   cocok dengan bounds yang direncanakan. Baru setelah itu jalankan `//paste -a`.

   `-a` skip air blocks agar terrain di balik schematic tidak ikut terhapus. Uji
   `//rotate 90`, `//rotate 180`, atau `//rotate 270` pada salinan kecil sebelum
   menerapkannya ke modul besar; teleport saja tidak menetapkan pivot clipboard.
4. Gunakan `//undo` bila paste salah. Jangan paste seluruh kingdom sekaligus;
   kerjakan per situs/region dan simpan backup setelah setiap tahap.
5. Jalan, jembatan, dermaga, ladang, dan dekorasi harus dipasang mengikuti road
   plan serta heightmap nyata. Template tidak menggantikan pengecekan manual.

### 8. Validasi akhir dan server test

```bash
.venv/bin/python tools/validator.py --world output/working_world --schem-dir output/schem --json
.venv/bin/python tools/server_test.py \
  --world output/working_world --jar /path/to/paper-1.21.jar --accept-eula
# Untuk Paperclip offline dengan cache/libraries yang sudah disiapkan:
.venv/bin/python tools/server_test.py \
  --world output/working_world --jar /path/to/paper-1.21.jar \
  --runtime-dir /path/to/prepared-paperclip --accept-eula
```

`--accept-eula` hanya menulis `eula=true` di direktori server sementara yang
dibuat tool; world dan instalasi server Anda tidak diubah. Tanpa flag, tool
melaporkan `skipped` dengan alasan EULA belum diterima.

`server_test.py` membuat salinan sementara, menjalankan Paper headless, menunggu
`Done` atau error, lalu menghentikan proses. `--runtime-dir` menyalin
`cache/libraries/plugins` dari instalasi Paperclip yang sudah disiapkan ke direktori
uji; ini memungkinkan patch offline tanpa download. Bila Java/JAR tidak ada, hasilnya
`skipped`, bukan lulus.

Setelah semua checks lulus, salin working world yang sudah diverifikasi ke
`output/world/` dan catat spawn serta koordinat landmark di README/PLAN.

## Mengganti seed, KINGDOM_SIZE, origin, atau situs

- `KingdomConfig` di `core/config.py` adalah sumber parameter bersama.
- CLI analyzer menerima `--seed`, `--kingdom-size`, `--margin`, `--origin-x`,
  dan `--origin-z`. Size default 1024 dan didukung hingga 2048.
- DataVersion untuk Java **1.21 adalah 3953**. Java **1.21.1 adalah 3955**;
  proyek saat ini menolak percampuran keduanya. Jika Anda memilih 1.21.1,
  ubah target secara eksplisit di config, schematic writer, registry, dan semua
  pengujian, lalu ulangi validasi.
- Untuk mengubah situs tanpa mengubah terrain, edit `sites.json` dengan hati-hati
  dan jalankan collision check lagi. Untuk mengubah seed/origin, jangan memakai
  ulang situs lama tanpa analisis ulang.
- Jangan mengubah ketinggian di zona perbatasan. Chunk vanilla berikutnya harus
  menyambung secara deterministik dengan world dasar.

## Checklist verifikasi manual di Minecraft

Wajib diperiksa secara langsung sebelum mengklaim selesai:

- [ ] Tidak ada custom world border; tag border default vanilla dikenali dan dunia tetap infinite.
- [ ] Chunk di luar tepi kingdom menyambung tanpa celah/tebing buatan.
- [ ] Terrain pada border zone identik dengan base world.
- [ ] Tidak ada struktur vanilla yang tertabrak atau dihapus tanpa keputusan lore.
- [ ] Tidak ada bangunan floating, fondasi tidak menyentuh tanah, atau pohon yang
  menembus bangunan.
- [ ] Interior memiliki pencahayaan cukup; mob tidak spawn di ruang tertutup.
- [ ] Pintu, tangga, jembatan, air, dan block states berperilaku benar di game.
- [ ] Siluet kastil/katedral/ibu kota, transisi terrain, dan pemudaran tepi terlihat
  natural dari sudut pandang pemain.
- [ ] FAWE mengenali semua `.schem` dan paste tidak merusak terrain sekitar.
- [ ] Server memuat world tanpa error; koordinat spawn dan landmark dicatat.

## Estimasi waktu dan memori

- Analisis massal memakai NumPy dan streaming per region/chunk; target memori
  analisis di bawah 1 GiB untuk region tipikal, bergantung pada detailed block
  decoding dan ukuran area.
- Pembangunan modul diproses per modul/region, bukan memuat seluruh kingdom.
- Pre-generasi 1024×1024 + margin dan pembangunan lengkap dapat memakan beberapa
  jam hingga puluhan jam tergantung CPU, disk, Chunky, dan FAWE. Sediakan minimal
  8–16 GiB free disk untuk world, salinan kerja, dan output; lebih jika world
  sudah besar.
- Angka waktu final baru dapat diperkirakan setelah world nyata dan hardware
  tersedia; tidak ada klaim waktu final di repository ini.

## Sumber format dan data

- Sponge Schematic Specification v2:
  https://github.com/SpongePowered/Schematic-Specification/blob/master/versions/schematic-2.md
- Compact block/property facts berasal dari `minecraft-data` npm 3.120.0;
  mapping npm `1.21` dan hash provenance terdapat di `data/README.md` serta
  `data/registry_provenance.json`. Tidak ada texture, model, atau aset berhak
  cipta lainnya yang disalin.
- Chunk/Anvil packing mengikuti format paletted container Java 1.16+; reader ini
  sudah diuji pada world vanilla 1.21 nyata. LZ4 type 4 dan chunk eksternal
  `.mcc` tetap belum didukung dan harus dikonversi melalui server.

## Batasan saat ini

Repository ini telah menghasilkan dan menguji **world vanilla disposable**, tetapi
belum memilih seed/origin final, menganalisis area kingdom lengkap, atau melakukan
paste FAWE. `output/world/` sengaja berisi penjelasan, bukan world palsu. Ikuti
workflow di atas, jalankan verifikasi nyata, dan perbarui `PROGRESS.md` setelah
setiap tahap agar pekerjaan dapat dilanjutkan.
