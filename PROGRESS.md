# PROGRESS — Kerajaan Aeria

Log diperbarui pada 2026-12-20 (UTC). Branch: `arena/796009c6-mapss`; base:
`9f85a1708c2b02e004ed727914b37af9526396c5`.

## Environment dan keputusan

- [x] Branch dan base diperiksa; pekerjaan tetap pada branch yang ditugaskan.
- [x] Python 3.11.2 tersedia; `.venv` dibuat ulang dengan `numpy 2.4.6`,
  `nbtlib 2.0.4`, dan `Pillow 13.0.0` setelah environment turn sebelumnya tidak
  persisten. Dependensi juga didokumentasikan di `requirements.txt`.
- [x] Java 21.0.13.1 (`jdk4py`), server vanilla 1.21, dan Paper 1.21 build 130
  telah diverifikasi/dijalankan pada world disposable. Server dihentikan bersih;
  tidak ada FAWE, paste, atau direct `.mca` write.
- [x] Target tetap Minecraft Java **1.21 / DataVersion 3953**. 1.21.1 adalah
  DataVersion 3955 dan tidak boleh dicampur.
- [x] `KINGDOM_SIZE=1024`, `MARGIN=256`, infinite vanilla, tanpa custom world
  border. `base_world/vanilla/` adalah world disposable read-only; `output/world/`
  adalah placeholder.
- [x] Metode offline: original Sponge Schematic v2 modules + FAWE placement
  templates + read-only Anvil analyzer. World disposable telah dianalisis pada
  area 256×256; seed/origin final dan koordinat kingdom final belum ditentukan.

## Offline deliverables yang sudah dibuat

- [x] `core/`: config, block-state parser/rotation/registry validation, NumPy
  `BlockVolume`, primitives, rotation/blit, shared module catalog, exact
  footprint geometry, Sponge v2 reader/writer, terrain adaptation, and read-only
  Anvil/region/level.dat reader.
- [x] `analysis/`: bounded streaming world analysis, terrain-scored site selection,
  A* roads/bridges, and explicitly labelled synthetic demos.
- [x] `generators/` dan `landmarks/`: original houses, towers, villages, trees,
  fields, decor, capital, castle, cathedral, gates, clock tower, crystal tower,
  giant tree, ruins/dungeon, bridge, **small town**, and **fort**.
- [x] 32 modul diekspor ke `output/schem/` dengan manifest, SHA-256, preview
  top-down, dan preview isometrik. Semua 32 schematic melewati round-trip dan
  validator; tidak ada warning pada laporan schematic saat build terakhir.
- [x] Preview renderer diperbaiki: exposed voxel faces, readable titles, minimum
  canvas, dan contact sheet. Roof, compact windows, wall connections, bridge arch,
  dan ruins stairwell direvisi setelah inspeksi.
- [x] `tools/`: build, preview, validator, collision/foundation/lighting report,
  optional headless server test, and FAWE geometry placement template. Template
  ber-komentar dan tidak mengeksekusi perintah apa pun; pivot/bounds harus
  diverifikasi dengan no-paste preview pada salinan.

## Verifikasi yang benar-benar lulus

- [x] `python -m unittest discover -s tests -v`: **39 test lulus**.
- [x] Schematic round-trip untuk 32 modul; palette/block-state validation pada
  registry yang tersedia. Registry `minecraft-data@3.120.0` diverifikasi exact:
  entri npm `1.21` memetakan file `1.21.1/blocks.json`, dan compact mapping
  **1.060/1.060** sama; provenance di `data/registry_provenance.json`.
- [x] Synthetic Anvil fixture: level.dat, region/chunk read, packed block data,
  biome, heightmap, tree density, dan bounded `analyze_world` pipeline.
- [x] World vanilla disposable 1.21: DataVersion 3953; 4 regions, 1.764 chunk
  entries, 400 `full`, 1.364 partial; validator format lulus dan border default
  dikenali tanpa custom border. SHA-256 recheck: **15/15 manifest entries OK**.
- [x] Footprint audit: katedral `78×114` mencakup circumradius 70 pada semua
  rotasi; collision memakai exact rotated rectangles, placement mencatat pivot
  dan lower-X/Z origin, serta manifest mismatch ditolak.
- [x] Analisis terrain disposable 256×256: 256/256 chunk full, 0 unseen,
  3 situs/2 road requests; hasil disimpan terpisah dan bukan koordinat final.
- [x] Candidate disposable seed `991827`, origin `(0,0)` regenerated after recovery:
  9.216/9.216 chunk full, 0 partial, 47 situs/49 road requests. Dua pembacaan step 4
  identik exact. Collision step 4 memiliki 0 slope error dan 13 sampled-water sites;
  audit step 1 menemukan **22 slope errors dan 16 sampled-water sites**. Ini adalah
  hasil regenerasi, bukan hasil original artifact yang hilang. Candidate tetap dipertahankan
  dengan terrain adaptation wajib; `paste_allowed=false`. Artifact non-ignored ada di
  `output/verification/candidate-991827/`.
- [x] Offline adaptation plan untuk candidate 47 situs dibuat tanpa mengubah
  world: `output/verification/candidate-991827/adaptation/`. Grid hasil plan
  memiliki 47/47 situs teradaptasi, 215.933 changed cells, 25.746 water cells
  cleared, 0 unresolved sites, dan 0 error/sampled-water pada collision offline.
  Ini bukan world write; foundation, vanilla structure, border, FAWE, dan
  in-game verification tetap pending.
- [x] Paper 1.21 build 130 smoke test dengan cache offline: `status=started`,
  `passed=true`, server mencapai `Done` dan berhenti bersih.
- [x] Primitive regression tests: varints, large palette, inverse rotation with
  exact block states, solid pitched roof, glass in 2×2 windows, wall endpoints,
  rising bridge deck/underside, and open dungeon stairwell.
- [x] Demo synthetic 512: **23 situs, 25 road requests, 0 footprint overlap**
  pada check offline. Demo 256 dengan footprint fisik: **6 situs, 8 road requests**.
- [x] Placement template demo memetakan seluruh situs, termasuk cathedral,
  small town, dan fort; tidak ada FAWE command yang dijalankan.

## Verifikasi yang masih pending/manual

- [ ] Analisis kingdom final 1024×1024 + margin dan `level.dat`/chunk validation
  pada seluruh area final.
- [ ] LZ4 compression type 4 dan external `.mcc` chunks; gunakan
  `region-file-compression=deflate` atau konversi melalui server terlebih dahulu.
- [ ] Terapkan adaptation plan pada working world copy dan ulangi real terrain
  water/slope/foundation checks untuk seluruh situs final; periksa vanilla
  structure collision, protected-border identity, outside-chunk continuity, dan
  tree/nature checks.
- [ ] FAWE compatibility/loading/paste pada salinan dunia dan in-game
  lighting/mob/texture/rotation review. Paper headless startup pada disposable
  world sudah lulus, tetapi itu bukan verifikasi kingdom final.
- [ ] Final seed, origin, spawn, landmark coordinates, and `output/world` deliverable.

## Status laporan

`output/demo/collision_demo.json` dan `output/collision_report.json` dengan sengaja
memisahkan `checks_passed` dari `passed`/`verification_complete`. Check offline dapat
lulus sementara `passed=false` karena verifikasi mandatory masih pending. Jangan
mengartikan demo atau schematic validation sebagai world completion.

## Berikutnya

1. Terapkan adaptation plan offline pada working world copy tanpa mengganti
   layout 47 situs, lalu ulangi collision dan terrain audit pada world nyata.
2. Periksa foundation/floating blocks, vanilla structure collision, protected-border
   identity, outside-chunk continuity, dan tree/nature pada world nyata.
3. Dapatkan FAWE yang kompatibel dengan Paper 1.21, load schematic, dan terapkan
   modul secara bertahap hanya pada salinan.
4. Inspect preview/in-game, jalankan validator serta Paper server test ulang.
5. Baru setelah seluruh checks lulus, promote `sites.json` dan
   `output/fawe/placement_plan.json` serta tandai world selesai.

Laporan verifikasi terbaru terdapat di `output/verification/`; binary runtime dan
cache Paperclip tetap di `.tools/` yang di-ignore.
