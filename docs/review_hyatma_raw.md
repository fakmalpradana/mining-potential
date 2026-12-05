# Review data/raw (Hyatma) terhadap contract, 22 Nov 2026

Acuan contract: Work Plan Section 9 dan 11, Guide Hyatma (task #3), `data/raw/README.md`.
Persyaratan raw di contract: file asli (tanpa olahan), seluruh unduhan di README, dan `data_inventory.md` dengan kolom `file, source_url, original_crs, resolution, units, download_date`.

## 1. Perapihan yang sudah dilakukan

| Masalah | Tindakan |
| --- | --- |
| 10 folder duplikat ` 2`, ` 3`, ` 4` (hasil ekstrak/sinkron OneDrive yang terpecah) | Isinya digabung ke folder induk. 468 file dipindah, 0 konflik nama, 0 file hilang. Folder kosongnya dihapus. |
| `04_RuralSoilSurvey` ada dua kali (root dan di dalam `00_TellusData`) | 12 file dicek byte-per-byte, identik. Salinan di dalam `00_TellusData` dipindah ke `data/raw/_to_delete/`. |
| `05_RegionalSedimentSurvey` bersarang di dalam `00_TellusData` | Dipindah ke root `raw/`, sejajar dengan survei lain. |
| `.DS_Store` dan 2 file `*.sr.lock` ESRI yang sudah usang | Dipindah ke `_to_delete/`. |

Mohon hapus `data/raw/_to_delete/` secara manual setelah dicek.

Struktur akhir:

```
data/raw/
├── 00_TellusData/            01_Electromagnetics, 02_Magnetics, 03_Radiometrics (+ 2 .gdb)
├── 01_NorthernIrelandData/   00_MineralOccurences, 01_GeologyMap250K, 02_NorthernIrelandBDY, 03_DTM_50m
├── 02_GravityAnomaly/        EIGEN-6C4, WGM2012
├── 03_SatelliteImagery20042006/
├── 04_RuralSoilSurvey/
├── 05_RegionalSedimentSurvey/
├── Data Information.docx
└── README.md
```

## 2. Sesuai contract

- Tellus grid EM (3 kHz, 14 kHz), Magnetics (MAG_RES, psg, rtp, plus tilt) dan Radiometrics (K, eTh, eU, total count, 3 rasio): lengkap, 35 m, CRS EPSG:29902.
- 3 CSV tanah wajib (`regionalsoilssaquaregiahdl`, `regionalsoilssfireassayaupge`, `regionalsoilsaxrf`) dan PDF metodologi/detection limit: ada.
- Geologi 1:250k (bedrock polygons, lines, superficial): ada, semuanya EPSG:29902.
- EIGEN-6C4 simple Bouguer: ada.
- Tanggal unduh (18/11/2026) dan CRS asli tercatat di `Data Information.docx`.

## 3. Tidak sesuai atau kurang

1. **`data_inventory.md` tidak ada.** Contract meminta tabel Markdown dengan 6 kolom. Yang ada hanya `Data Information.docx`, dan bagian C (Geologi), D (Mineral) dan E (Lainnya) kosong. Kolom `source_url` juga tidak ada. Keputusan CRS tim (task #2/#4) dan keputusan elevation channel (task #2) tidak tercatat di mana pun.
2. **Magnetics tidak lengkap.** Tidak ada `Magnetics.csv` (EM dan Radiometrics punya) dan tidak ada `Tellus_Magnetics_ESRIGRID.gdb` (EM dan Radiometrics punya). Hanya TIFF yang ada.
3. **Resolusi gravitasi tidak sesuai instruksi.** `eigen6c4_scb_2109.tif` berukuran 85x43 piksel (±0,0337°). Instruksi meminta step 0,01°. Hasilnya ±3,4x lebih kasar dari yang diminta dan akan sangat halus saat di-resample ke 250 m.
4. **Dimensi grid Tellus tidak seragam:** EM 5171x4176, Magnetics 5172x4176, Radiometrics 5170x4175. Ini bawaan sumber, bukan kesalahan Hyatma, tapi Gavin perlu tahu agar tidak mengira semuanya sejajar.
5. **Definisi CRS tidak konsisten.** TIFF radiometrics memuat WKT TM65 dengan `scale_factor=1`, sedangkan `.prj` shapefile, metadata Esri dan `.qmd` memakai `1.000035`. Semuanya diberi label 29902. Selisihnya kecil (±3,5 m per 100 km), tapi CRS tim harus satu dan tercatat. Perlu diverifikasi sebelum `grid_250m.tif` dibuat.
6. **Nama kolom ID berbeda antar CSV tanah:** `Sample`, `Sample_No`, `Sample_Number`, `Sample_Ide`, dan koordinat `EASTING` vs `Easting`. Contract mensyaratkan `sample_id` sama dengan CSV asli. Ini harus dicatat di inventory agar Lanbai dan Gavin tidak salah join.

## 4. Improvisasi (tidak ada di contract)

| Item | Catatan |
| --- | --- |
| **Produk olahan di dalam `raw`:** `FaultLine_Distance.tif`, `Slope_OSNI_O1.tif`, `Slope_OSNI_O1_pct.tif`, `eigen6c4_scb_2109_tm65.tif`, `WGM2012_Bouguer_2min_tm65.tif`, `MineralOccurences_TM65.*` | `raw` seharusnya hanya berisi file asli. Hasil olahan masuk `data/processed` dengan nama contract. `FaultLine_Distance.tif` bukan pada grid contract (867x593, origin 149173.29 bukan kelipatan 250 m, tanpa nodata -9999). Itu perlu dibuat ulang sebagai `dist_to_fault.tif`. Versi `_tm65` gravitasi resolusinya 2,5 km, tidak berguna untuk fitur 250 m. |
| `03_SatelliteImagery20042006`: Landsat 5 band 1-5 dan 7, 1,3 GB | Tidak disebut di contract, README maupun daftar fitur, dan tidak masuk pernyataan lisensi. Disimpan sebagai float64 tanpa nodata (ukuran dua kali lipat). Perlu keputusan tim: dipakai atau dikeluarkan. |
| `WGM2012` (Bouguer 2 menit, leaflet 15 MB, `.grd` 233 MB) | Gravitasi alternatif yang tidak ada di contract. Jika tidak dipakai sebagai pembanding, cukup disimpan di Drive. Sumber dan lisensinya belum tercatat. |
| `01_NorthernIrelandData/03_DTM_50m` (OSNI 50 m) | Ini solusi untuk elevation channel (`elev_m`, `slope_deg`), tapi tidak ada di contract. Contract menyebut DTM dari xyz radiometrics atau menjatuhkan fitur itu. Sumber, lisensi dan keputusannya belum tercatat. |
| `00_MineralOccurences` (3 versi: shp TM65, `PT`, `2000_PT` EPSG:4326 dengan 596 fitur, plus CSV 607 baris) | Tidak ada di contract. Dibutuhkan untuk `deposit_holdout.gpkg`, tapi ada 3 versi serupa tanpa penjelasan mana yang kanonik. `Metadata.txt` hanya berisi 63 byte dan salah menulis CRS ("WGS'84" untuk data TM65). |
| CSV tanah ekstra: `regionalsoilsaaquaregiahdl` (A horizon), `neartotal_s_hdl`, 5 GeoJSON dan 2 xlsx metadata | Tidak diminta. Berpotensi membingungkan: mana target Lanbai, tanah A atau S? |
| `05_RegionalSedimentSurvey` (8 file, sedimen sungai) | Tidak ada di contract. |
| `OSNI_COUNTIES_LARGESCALE` dan `NI_AR_Boundary` | Batas NI memang dibutuhkan untuk grid. Batas county tidak. Ada `NI_AR_BDY.zip` yang sama dengan shapefile di sebelahnya. |
| `Electromagnetics_3KHz_LowFrequency.*` | Duplikat byte-identik dari `TELLUS_..._3KHz_Acon_FLT.*` dengan nama yang berbeda. Hapus satu set. |
| 14 file `.qmd`, `.aux.xml`, `.ovr` hasil QGIS | Sidecar yang aman dibiarkan. |

## 5. Feedback untuk Hyatma

1. **Prioritas hari ini:** tulis `data_inventory.md` (6 kolom, satu baris per file asli), lengkapi bagian geologi/mineral/DTM, dan tetapkan serta catat CRS tim. Task #3 dan #2 belum bisa Accepted tanpa ini.
2. Unduh ulang gravitasi ICGEM dengan step **0,01°** dan simpan sebagai GeoTIFF sesuai instruksi.
3. Lengkapi Magnetics (CSV dan gdb) dari `Tellus_Magnetics_ASCII.zip`, atau catat alasan kalau memang tidak diperlukan.
4. Pindahkan semua produk olahan ke `data/processed` dengan nama contract, atau kerjakan ulang di sana. `raw` hanya untuk file asli.
5. Untuk setiap tambahan di luar contract (Landsat, WGM2012, DTM, sediment, mineral occurrences, tanah A dan near-total): tulis di inventory alasan dan siapa pemakainya, atau keluarkan dari `raw`. Perubahan ruang lingkup perlu disepakati dengan Akmal. Contract dikunci 22 Nov dan tim sudah sepakat data intinya apa saja.
6. Hal yang sudah bagus: unduhan Tellus dan geologi lengkap, CRS di TIFF dan GPKG konsisten, dan Data Information.docx adalah awal inventory yang baik.

## 6. Status deliverable Hyatma di `data/processed` (di luar `raw`, hanya dicek ada/tidaknya)

`grid_250m.tif`, `gravity_bouguer.tif`, `dist_to_fault.tif` (deadline 21 Nov) dan `deposit_holdout.gpkg` (21 Nov) **belum ada** di `data/processed/`. Per 22 Nov keempatnya terlambat. Perhatikan juga bahwa contract dikunci 22 Nov dan Gavin dan Akmal bergantung pada file-file ini.
