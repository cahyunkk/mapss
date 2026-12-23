# Kerajaan Aeria — Rencana Induk

> Dokumen kerja untuk branch `arena/796009c6-mapss`. Semua desain kingdom, nama, layout, dan generator di repository ini dibuat original. Dunia vanilla tidak akan diberi custom world border.

## 1. Status dan keputusan lingkungan

Tanggal pemeriksaan: 2026-12-20 (UTC).

- Repositori awal hanya berisi `README.md`; konfigurasi dan generator kini sudah dikembangkan di branch ini.
- Python 3.11.2 dan `.venv` tersedia dengan `numpy`, `nbtlib`, dan `Pillow`; Java 21.0.13.1 diinstal melalui `jdk4py` di environment yang di-ignore.
- Server vanilla **1.21** telah diverifikasi terhadap metadata Mojang: 51.623.779 byte, SHA-1 `450698d1863ab5180c25d7c804ef0fe6369dd1ba`.
- Paper **1.21 build 130** telah diverifikasi dengan SHA-256 `ab9bb1afc3cea6978a0c03ce8448aa654fe8a9c4dddf341e7cbda1b0edaa73f5` dan berhasil mencapai `Done` pada world disposable dengan cache Paperclip offline.
- `base_world/vanilla` adalah world disposable read-only dengan seed analisis `184729`, DataVersion 3953, 400 chunk full dan 1.364 chunk parsial. Ini bukan world final dan tidak boleh dijadikan bukti kingdom selesai.
- Analisis disposable 256×256 membaca 256/256 chunk full dan menghasilkan 3 situs/2 road requests dengan warning karena area kecil. `sites.json` final tetap `pending_world_analysis`.
- FAWE belum diinstal/dijalankan, tidak ada paste, dan verifikasi in-game masih pending. `output/world/` tetap placeholder.

### Status offline dan verifikasi terkini (2026-12-20)

- 32 modul Sponge Schematic v2 telah dibangun dan dibaca ulang tanpa mismatch; validator schematic melaporkan 32/32 valid dengan registry yang tersedia.
- **39 unit/smoke test lulus**, termasuk seluruh modul, varian generator, rotation, roof/window/bridge geometry, ruins stairwell, packed Anvil, chunk parsial, border state, footprint rotation/collision, placement geometry, multi-resolution terrain audit, analyzer pada fixture sintetis, dan offline terrain adaptation plan.
- Demo synthetic 512 saat ini menghasilkan 23 situs dan 25 road requests dengan 0 footprint overlap pada check offline. Demo 256 menghasilkan 6 situs/8 road requests. Laporan sengaja `passed=false` karena vanilla-structure dan foundation/in-game verification masih pending; `checks_passed=true` hanya untuk check yang dijalankan.
- Candidate disposable seed **991827**, origin `(0,0)`: 9.216/9.216 chunk full, 47 situs/49 road requests. Regenerasi audit step 1 menemukan **22 slope errors dan 16 sampled-water sites**. Offline adaptation plan telah dibuat untuk 47/47 situs tanpa mengubah world; collision pada grid hasil plan memiliki 0 error dan 0 sampled-water sites, tetapi `passed=false` karena world application dan verifikasi mandatory masih pending. Artifact ada di `output/verification/candidate-991827/`; root `sites.json` tetap pending.
- Preview top-down/isometrik seluruh 32 modul telah diperiksa; contact sheet tersedia di `previews/landmarks/`.
- `small_town` dan `fort` telah ditambahkan ke export dan placement plan. Katedral adalah situs `cathedral` tersendiri; dimensi `78×114` diaudit pada semua rotasi. Circumradius konservatifnya 70 blok, sedangkan collision memakai rectangle exact dan placement mencatat lower-X/Z origin serta pivot.
- Base-world disposable SHA-256 manifest diperiksa ulang: **15/15 file OK**. Laporan ada di `output/verification/base_world_hashes.json`.
- Registry npm **3.120.0** telah diaudit: entri `1.21` pada `data.js` secara eksplisit memetakan `blocks.json` ke `1.21.1`; compact mapping **1.060/1.060 exact match**. Provenance dan hash ada di `data/registry_provenance.json`; target world tetap DataVersion 3953. Reader sudah diuji pada chunk vanilla 1.21 nyata dan mendukung deflate/gzip/uncompressed; LZ4 dan chunk eksternal `.mcc` memerlukan konversi server sebelum analisis.
- Laporan runtime dan world terdapat di `output/verification/`; binary dan cache runtime tetap di `.tools/` yang di-ignore.

## 2. Target dunia

- Minecraft Java Edition **1.21**, DataVersion **3953**. Untuk 1.21.1 gunakan DataVersion 3955 dan ubah konfigurasi secara eksplisit; jangan mencampur keduanya.
- Dunia infinite vanilla, tanpa custom world border (tag border default vanilla tetap ada). Hanya kingdom + margin yang di-pre-generate dan diubah.
- `KINGDOM_SIZE=1024` secara default; didukung hingga 2048. `MARGIN=256` blok.
- Koordinat memakai sistem Minecraft: X timur, Z selatan, Y vertikal. Posisi kingdom dan spawn akan ditulis setelah analisis seed/terrain; `(0,0)` pada konfigurasi contoh bukan keputusan akhir.
- Seed kandidat: `184729`, `730241`, `991827`. Candidate terrain terkuat saat ini adalah `991827` pada origin `(0,0)`, tetapi seed/origin final tetap belum dipromosikan. Seed harus dinilai dengan sampel terrain yang sama; seed pengguna selalu menang.
- Spawn dekat ibu kota setelah situs final ditentukan. Koordinat final akan dicantumkan di `sites.json`, `README.md`, dan manifest.

## 3. Strategi pembagian pekerjaan

1. **Konfigurasi dan kontrak data** — `core/config.py`, koordinat, palet, validasi blok.
2. **Dunia dasar dan pemilihan seed** — world disposable vanilla/Paper sudah dibuat; perluas pre-generation hanya kingdom + margin, lalu pilih seed/origin dari terrain. Analisis `.mca` dilakukan per chunk/region, bukan memuat seluruh dunia.
3. **Analisis dan pemilihan situs** — heightmap, air, lereng, biome, kerapatan pohon; skor situs dan aturan jarak/kepadatan.
4. **Jalan** — A* dengan biaya lereng/air, jembatan di air, tangga/terowongan bila diperlukan, dan pemudaran di tepi.
5. **Struktur vanilla bentrok** — keputusan per kasus: lore, hapus bersih, atau geser situs; tidak menghapus struktur di luar kingdom.
6. **Modul bangunan** — landmark tangan terstruktur + struktur generatif berparameter. Semua modul dapat diekspor sebagai Sponge Schematic v2.
7. **Penerapan ke salinan dunia** — metode utama yang disiapkan adalah `.schem` + FAWE/RCON; direct write ke `.mca` tidak diklaim aman sebelum diuji pada salinan kecil.
8. **Verifikasi dan iterasi** — validator, collision/foundation/lighting/nature/border checks, preview, lalu satu putaran kualitas untuk kastil, katedral, ibu kota, transisi terrain, dan tepi.

### Metode penulisan yang dipilih sementara

Metode **B (schematic + FAWE)** dipilih untuk implementasi offline. Schematic telah diuji round-trip dengan `nbtlib`, dan Paper 1.21 sudah lulus smoke test pada world disposable; penerapan FAWE dan kompatibilitas paste dengan server 1.21 masih menjadi cek yang belum dilakukan. Metode A (penulisan chunk sendiri) tidak dipakai untuk output akhir sampai ada uji pada salinan dunia kecil.

## 4. Aturan pemilihan situs

Setiap kandidat diberi skor dari data terrain, bukan dipilih acak buta:

| Situs | Kriteria utama | Larangan |
|---|---|---|
| Ibu kota | dataran/plateau luas, ketinggian sedang, dekat air, akses jalan | lereng curam, air dalam, tapak tidak menyatu |
| Kastil | bukit/tebing dekat ibu kota, pandangan terbuka, jurang/air untuk jembatan bila ada | fondasi mengambang, tebing terpotong lurus |
| Katedral | plaza luas dekat ibu kota, akses jalan, fondasi datar | tertabrak capital/gate, lereng curam |
| Kincir (5–8) | punggung bukit/tepi dataran tinggi, angin dan ruang terbuka | lereng curam, hutan padat |
| Desa (8–12) | dekat air dan lahan subur, lereng landai, biome sesuai | air dalam, tapak sempit, tabrakan dengan situs lain |
| Menara pengawas (10–20) | titik tinggi dan simpul jalan/perbatasan | fondasi di air/lereng ekstrem |
| Benteng kecil (3–5) | kendali jalan dan jarak pandang | tumpang tindih dengan kota/kastil |
| Kota kecil bertembok (1–2) | dataran luas dan akses jalan | kepadatan berlebih di pusat |
| Reruntuhan | hutan/gunung terpencil | merusak terrain di tepi |
| Landmark unik | siluet terlihat dari jauh dan titik tinggi/tepi | tidak menghalangi jalan utama |

Jarak antar situs dan kepadatan rumah diturunkan menuju tepi. Terrain di zona perbatasan **tidak diubah**. Jalan utama menjadi tanah/setapak dan beberapa pos kecil dapat berada di luar tepi sebagai undangan eksplorasi.

Selector dapat memakai scoring grid 4-blok dengan `audit_grid` beresolusi lebih tinggi. Footprint, border, center water, dan slope diperiksa pada audit grid; collision step 1 memeriksa setiap blok dalam bounds. Slope/water yang memerlukan terracing, retaining wall, atau foundation adaptation tetap harus diverifikasi sebelum paste—candidate tidak otomatis siap dibangun.

## 5. Daftar landmark dan generator

- Ibu kota bertembok dengan 3–4 gerbang, distrik, pasar, tavern, guild, menara jam, perpustakaan, rumah variatif.
- Katedral gothic besar, menara lonceng, plaza patung.
- Kastil kerajaan dengan menara utama, benteng berlapis, halaman, ruang takhta, dan jembatan bila diperlukan.
- 5–8 kincir angin; 8–12 desa dengan karakter pertanian, nelayan/dermaga, anggur, penambang, peternak, hutan.
- 10–20 menara pengawas, 3–5 benteng kecil, 1–2 kota kecil bertembok.
- Reruntuhan + dungeon, pohon raksasa, menara kristal, patung besar.
- Jalan raya/jalan desa/setapak, jembatan batu lengkung, dermaga, ladang, kebun, lampu, tanda, pos jaga, gerobak.

Landmark utama dirancang dengan primitif terstruktur. Rumah, menara, pagar, ladang, lampu, dan gerobak memakai generator berparameter dengan seed, variasi bahan/roof/orientasi, dan aturan zona.

## 6. Struktur proyek

```text
PLAN.md, PROGRESS.md, README.md
core/       konfigurasi, IO dunia read-only, builder, blok, noise, palet, adaptasi terrain
analysis/   analisis world, pemilihan situs, A* jalan
landmarks/  satu file per landmark
generators/ rumah, menara, desa, pohon, ladang, dekorasi
tools/      build schematics, validasi, collision, preview, server test
base_world/vanilla/ world vanilla 1.21 disposable read-only untuk analisis; bukan
  base final dan tidak disertakan dalam Git
output/world/ hasil akhir; belum dibuat dan folder ini masih placeholder
output/schem/ modul schematics
previews/   analisis, rencana, akhir, render landmark
sites.json  hasil pemilihan situs setelah analisis dunia
```

## 7. Urutan kerja dan kriteria selesai

1. Tulis dokumen dan periksa environment — **selesai untuk pemeriksaan awal**.
2. Install dependensi dan tulis tes kontrak — dikerjakan.
3. Perluas world disposable dengan Paper/Chunky pada area kingdom + margin; simpan salinan dasar read-only dan working copy terpisah.
4. Pilih seed/posisi dan analisis terrain; simpan `previews/analysis.png` dan `sites.json`.
5. Hitung jalan, tentukan konflik vanilla, lalu bangun modul dan terapkan ke **salinan** dunia.
6. Jalankan semua validator yang relevan; perbaiki temuannya sebelum menandai modul selesai.
7. Render dan lihat preview; lakukan iterasi kualitas minimal satu putaran.
8. `server_test` dengan dunia hasil; bila tidak dapat dijalankan, catat sebagai manual secara terus terang.

### Kriteria selesai

- Region/chunk terbaca, `level.dat` benar, blok valid, tanpa world border.
- Tidak ada bounding-box collision, fondasi mengambang, struktur di air dalam, atau pohon menembus bangunan.
- Area yang tidak diubah mayoritas; transisi tapak halus; tidak ada persegi datar buatan di alam.
- Terrain pada zona perbatasan identik dengan dunia dasar; chunk luar hasil generate menyambung tanpa celah/tebing buatan.
- Preview sudah diperiksa secara visual dan server test lulus, atau keterbatasan tersebut dicatat sebagai manual.

## 8. Perkiraan waktu dan memori

- Analisis massal: numpy, streaming per region/chunk; target memori analisis < 1 GiB untuk region tipikal, tergantung ukuran region dan jumlah chunk.
- Pembangunan modul: per modul/region, bukan seluruh kingdom dalam RAM.
- Pre-generasi 1024×1024 + margin dan pembangunan lengkap: diperkirakan beberapa jam hingga puluhan jam tergantung CPU, disk, FAWE, dan jumlah detail; tidak ada klaim waktu final sampai analisis dan verifikasi selesai.
- Disk: world + region + output schematics; sediakan minimal 8–16 GiB free untuk dunia 1024 + margin dan salinan kerja, lebih jika world besar.

## 9. Batasan verifikasi

Tampilan asli, perilaku mob, pencahayaan, kompatibilitas FAWE, dan sambungan chunk vanilla hanya dapat diverifikasi dengan Minecraft/server nyata. Paper startup pada world disposable sudah dibuktikan, tetapi FAWE paste dan seluruh review in-game tetap **perlu dicek manual/pending**. Tidak ada klaim bahwa `output/world` siap dibuka sebelum tahap final lulus.
