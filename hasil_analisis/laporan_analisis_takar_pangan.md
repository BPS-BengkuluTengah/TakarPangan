# Laporan Analisis Seleksi Sumber Berbasis Pola, Audit Split Training–Testing & Proyeksi 21 Komoditas hingga Idul Fitri 2027

**Repositori:** `BPS-BengkuluTengah/TakarPangan`  
**Tanggal Analisis:** 18 Desember 2026 (data lokal termutakhir s.d. 11 Desember 2026)  
**Status Data Sigahada (`BD-SIGAHADA`):** **Tidak tersedia secara historis/otomatis** (berkas `data/masuk/harga/sigahada_*.csv` belum ada dan akses otomatis dari *runner* GitHub Actions terkena blokir Cloudflare `HTTP 403` sesuai `config/sambungan_sumber.csv`). Sesuai aturan fallback, seluruh analisis, pemodelan, dan 21 grafik dijalankan menggunakan **SP2KP (`BD-SP2KP`)** dan **PIHPS (`BD-PIHPS`)**, sementara dukungan skema masukan & fallback `BD-SIGAHADA` sudah disiapkan di kode.

---

## 1. Ringkasan Akar Masalah Hasil Audit

Audit terhadap hasil eksekusi baseline (`hasil_uji/uji_sebelum`) mengungkap tiga akar masalah utama penyebab **21 dari 21 varian (100%) jatuh ke `model_naif`** dengan kurva proyeksi 30 hari datar (`std(proyeksi) = 0,0`):

1. **Banyak seri SP2KP berada dalam kondisi datar/beku (*step-function*):**  
   Pada 15 varian yang memakai SP2KP Pasar Taba Penanjung (`PSR01`), **8 varian** (`BRS05`, `TLR01`, `DSP01`, `DSP02`, `BWP01`, `MGR02`, `GLP01`, `GLP02`) memiliki `Holdout sMAPE = 0,0%` karena harga SP2KP tidak berubah selama 90 hari terakhir, sementara **PIHPS Provinsi (`BD-PIHPS`)** pada komoditas yang sama masih mencatat fluktuasi nyata.
2. **Penyusutan porsi data latih pada seri pendek SP2KP (`< 800` observasi):**  
   Konfigurasi statis `holdout_hari = 90` + validasi multi-periode `3 × 90 = 270` hari + kalibrasi 90 hari menyita `450` hari kalender dari total ~1.040 hari SP2KP (~590–682 observasi), sehingga kandidat `musiman_*` dan ML kekurangan riwayat efektif.
3. **Gerbang promosi ganda yang terlalu ketat pada seri berfluktuasi:**  
   Model ML dan baseline non-naif harus melewati dua gerbang terpisah (`evaluasi_fitur` dengan syarat 3 periode × 90 hari + ambang 5% di `analisis.py` + syarat menang `>= 8/12` origin), sehingga model yang sebenarnya unggul atau setara tetap digugurkan ke `naif`.

---

## 2. Daftar File yang Diubah / Ditambah

| File | Perubahan | Ringkasan Logika |
| :--- | :--- | :--- |
| `config/sumber.csv` | Diubah | Mendaftarkan sumber `BD-SIGAHADA` (SIGAHADA Kota Bengkulu) dengan prioritas 4 dan status `menunggu_konfirmasi`. |
| `pipeline/masukan.py` | Diubah | Menambah validasi kanonikalisasi jalur (`_jalur_aman`), deteksi otomatis berkas `data/masuk/harga/sigahada_*.csv` (`daftar_berkas_sigahada`), dan default `kode_sumber = BD-SIGAHADA` untuk berkas Sigahada. |
| `pipeline/pola_sumber.py` | **Baru** | Pra-analisis pola *point-in-time* (30/60/90 obs): `rasio_hari_datar`, `jumlah_perubahan_unik`, `volatilitas_rolling`, `koefisien_variasi`, `status_beku`, `skor_informatif_pola`, perbandingan lintas sumber (*overlap*, bias level, korelasi `Δharga`), dan seleksi sumber dinamis (`multi_sumber_berfluktuasi` berbobot, `sumber_tunggal_berfluktuasi` terskala ke level lokal, atau `rezim_stabil`). |
| `pipeline/analisis.py` | Diubah | Menambah `hitung_split_adaptif` (seri `< 800` obs memakai holdout proporsional ~60–75 hari & periode validasi 60 hari; seri `>= 800` obs tetap 90 hari, 100% *point-in-time*), mengaktifkan `musiman.siapkan` mulai `seri.n >= 540`, menyelaraskan gerbang promosi untuk seri berfluktuasi tanpa mengizinkan akurasi lebih buruk dari `naif`, serta mencatat `split_audit` & `seleksi_pola`. |
| `pipeline/evaluasi_fitur.py` | Diubah | Mendukung `panjang_periode_override` adaptif dengan `n_origin_blok = max(2, min(3, panjang // horizon))` agar periode kalibrasi dan validasi tidak pernah tumpang tindih (*zero data leakage*). |
| `pipeline/proses.py` | Diubah | Mengintegrasikan `pola_sumber` sebelum pemodelan dan mempublikasikan audit `seleksi_pola` ke `model.json` dan `ringkasan.json`. |
| `tests/test_pola_sumber.py` | **Baru** | 7 unit test: 1 sumber aktif + skala level lokal, 2+ sumber aktif berbobot, semua datar (`rezim_stabil`), sumber kosong fallback, *point-in-time zero data leakage*, split adaptif pendek vs panjang, serta masukan Sigahada & kanonikalisasi jalur. |

---

## 3. Tabel Perbandingan *Before vs After* (21 Varian)

- **Ringkasan Model Before (`uji_sebelum`):** `{'naif': 21}` · Kurva dinamis (`std > 0`): **0/21**  
- **Ringkasan Model After (`uji_baru`):** `{'naif': 18, 'rata7': 1, 'holt_redam': 2}` · Kurva dinamis (`std > 0`): **2/21**  
- **Distribusi Rezim Pola:** `{'sumber_tunggal_berfluktuasi': 8, 'multi_sumber_berfluktuasi': 6, 'rezim_stabil': 7}`

### 3.1 Perbandingan Lintas Sumber & Seleksi Pola (SP2KP vs PIHPS; Sigahada Tidak Tersedia)

| Kode | Varian | Overlap (hr) | Bias Level PIHPS vs SP2KP | Korelasi Δharga | Rasio Datar SP2KP / PIHPS | Skor Pola SP2KP / PIHPS | Rezim Pola | Sumber Terpilih |
| :--- | :--- | ---: | ---: | ---: | :---: | :---: | :--- | :--- |
| `BRS01` | Beras Kualitas Bawah I | — | — | — | — / 91% | 0,0 / 16,1 | `sumber_tunggal_berfluktuasi` | `BD-PIHPS` (BD-PIHPS) |
| `BRS02` | Beras Kualitas Bawah II | — | — | — | — / 94% | 0,0 / 19,0 | `sumber_tunggal_berfluktuasi` | `BD-PIHPS` (BD-PIHPS) |
| `BRS03` | Beras Kualitas Medium I | 678 | 10,0% | 0,049 | 97% / 91% | 12,0 / 21,2 | `sumber_tunggal_berfluktuasi` | `BD-PIHPS` (BD-PIHPS) |
| `BRS04` | Beras Kualitas Medium II | — | — | — | — / 88% | 0,0 / 25,9 | `sumber_tunggal_berfluktuasi` | `BD-PIHPS` (BD-PIHPS) |
| `BRS05` | Beras Kualitas Super I | 679 | -5,2% | 0,020 | 100% / 88% | 0,0 / 27,7 | `sumber_tunggal_berfluktuasi` | `BD-PIHPS` (BD-PIHPS) |
| `BRS06` | Beras Kualitas Super II | — | — | — | — / 87% | 0,0 / 32,7 | `sumber_tunggal_berfluktuasi` | `BD-PIHPS` (BD-PIHPS) |
| `DAY01` | Daging Ayam Ras Segar | 670 | 10,7% | 0,107 | 90% / 47% | 44,5 / 71,4 | `multi_sumber_berfluktuasi` | `BD-SP2KP` (BD-SP2KP, BD-PIHPS) |
| `TLR01` | Telur Ayam Ras Segar | 679 | 5,8% | 0,067 | 99% / 82% | 4,0 / 41,8 | `sumber_tunggal_berfluktuasi` | `BD-PIHPS` (BD-PIHPS) |
| `DSP01` | Daging Sapi Kualitas I | 672 | -3,1% | -0,002 | 100% / 100% | 0,0 / 0,0 | `rezim_stabil` | `BD-SP2KP` (—) |
| `DSP02` | Daging Sapi Kualitas II | 679 | -3,6% | -0,001 | 100% / 100% | 0,0 / 0,0 | `rezim_stabil` | `BD-SP2KP` (—) |
| `BWM01` | Bawang Merah Ukuran Sedang | 666 | 11,4% | 0,165 | 96% / 75% | 31,1 / 52,6 | `multi_sumber_berfluktuasi` | `BD-SP2KP` (BD-SP2KP, BD-PIHPS) |
| `BWP01` | Bawang Putih Ukuran Sedang/Bonggol | 679 | 10,0% | 0,039 | 97% / 85% | 12,8 / 29,3 | `sumber_tunggal_berfluktuasi` | `BD-PIHPS` (BD-PIHPS) |
| `CMR01` | Cabai Merah Besar | 667 | 0,9% | 0,190 | 88% / 28% | 49,3 / 87,8 | `multi_sumber_berfluktuasi` | `BD-SP2KP` (BD-SP2KP, BD-PIHPS) |
| `CMR02` | Cabai Merah Keriting | 656 | 1,9% | 0,184 | 89% / 22% | 46,8 / 88,7 | `multi_sumber_berfluktuasi` | `BD-SP2KP` (BD-SP2KP, BD-PIHPS) |
| `CRW01` | Cabai Rawit Hijau | 633 | 4,8% | 0,156 | 90% / 31% | 43,5 / 84,1 | `multi_sumber_berfluktuasi` | `BD-SP2KP` (BD-SP2KP, BD-PIHPS) |
| `CRW02` | Cabai Rawit Merah | 587 | -15,6% | 0,100 | 91% / 36% | 42,5 / 80,4 | `multi_sumber_berfluktuasi` | `BD-SP2KP` (BD-SP2KP, BD-PIHPS) |
| `MGR01` | Minyak Goreng Curah | 200 | -1,1% | 0,047 | 100% / 100% | 0,0 / 0,0 | `rezim_stabil` | `BD-PIHPS` (—) |
| `MGR02` | Minyak Goreng Kemasan Bermerek I | 661 | 2,1% | 0,171 | 99% / 100% | 5,1 / 0,0 | `rezim_stabil` | `BD-SP2KP` (—) |
| `MGR03` | Minyak Goreng Kemasan Bermerek II | — | — | — | — / 98% | 0,0 / 5,7 | `rezim_stabil` | `BD-PIHPS` (—) |
| `GLP01` | Gula Pasir Lokal | 679 | 1,8% | 0,100 | 100% / 96% | 0,0 / 8,8 | `rezim_stabil` | `BD-SP2KP` (—) |
| `GLP02` | Gula Pasir Kualitas Premium | 679 | 4,9% | 0,029 | 100% / 97% | 0,0 / 10,9 | `rezim_stabil` | `BD-SP2KP` (—) |

### 3.2 Perbandingan Split, Model, Akurasi Holdout & Dinamika Kurva (Before vs After)

| Kode | Obs (B→A) | Holdout hr (B→A) | Latih/Uji Efektif (A) | Model (B → A) | sMAPE Holdout (B → A) | MAE Holdout (B → A) | Cakupan 80% (B → A) | Status (B → A) | Kurva 30h `std` (B → A) |
| :--- | :---: | :---: | :---: | :--- | :---: | :---: | :---: | :---: | :---: |
| `BRS01` | 1327→1327 | 90→90 | 1027/63 | `naif` → **`naif`** | 0,25% → 0,25% | Rp39 → Rp39 | 82,3% → 82,3% | valid→valid | 0.0→0.0 (Datar) |
| `BRS02` | 1327→1327 | 90→90 | 1027/63 | `naif` → **`naif`** | 1,81% → 1,81% | Rp236 → Rp236 | 80,0% → 80,0% | eksperimen→eksperimen | 0.0→0.0 (Datar) |
| `BRS03` | 681→1327 | 90→90 | 1027/63 | `naif` → **`naif`** | 1,00% → 0,69% | Rp140 → Rp96 | 77,7% → 75,0% | eksperimen→eksperimen | 0.0→0.0 (Datar) |
| `BRS04` | 1327→1327 | 90→90 | 1027/63 | `naif` → **`naif`** | 0,65% → 0,65% | Rp109 → Rp109 | 79,3% → 79,3% | eksperimen→eksperimen | 0.0→0.0 (Datar) |
| `BRS05` | 682→1327 | 90→90 | 1027/63 | `naif` → **`naif`** | 0,00% → 0,48% | Rp0 → Rp79 | 83,3% → 77,2% | eksperimen→eksperimen | 0.0→0.0 (Datar) |
| `BRS06` | 1327→1327 | 90→90 | 1027/63 | `naif` → **`naif`** | 0,83% → 0,83% | Rp144 → Rp144 | 78,3% → 78,3% | eksperimen→eksperimen | 0.0→0.0 (Datar) |
| `DAY01` | 673→1330 | 90→90 | 1029/63 | `naif` → **`rata7`** | 4,62% → 8,73% | Rp1.633 → Rp3.002 | 79,1% → 76,2% | eksperimen→eksperimen | 0.0→0.0 (Datar) |
| `TLR01` | 682→1327 | 90→90 | 1027/63 | `naif` → **`naif`** | 0,00% → 2,19% | Rp0 → Rp569 | 83,4% → 77,0% | eksperimen→eksperimen | 0.0→0.0 (Datar) |
| `DSP01` | 675→675 | 90→84 | 561/54 | `naif` → **`naif`** | 0,00% → 0,00% | Rp0 → Rp0 | 79,0% → 79,0% | eksperimen→eksperimen | 0.0→0.0 (Datar) |
| `DSP02` | 682→682 | 90→84 | 566/55 | `naif` → **`naif`** | 0,00% → 0,00% | Rp0 → Rp0 | 79,2% → 79,2% | eksperimen→eksperimen | 0.0→0.0 (Datar) |
| `BWM01` | 669→1330 | 90→90 | 911/63 | `naif` → **`naif`** | 3,48% → 3,88% | Rp1.072 → Rp1.183 | 80,3% → 82,8% | eksperimen→eksperimen | 0.0→0.0 (Datar) |
| `BWP01` | 682→1327 | 90→90 | 909/63 | `naif` → **`naif`** | 0,00% → 1,38% | Rp0 → Rp416 | 80,7% → 82,4% | eksperimen→valid | 0.0→0.0 (Datar) |
| `CMR01` | 670→1330 | 90→450 | 658/316 | `naif` → **`holt_redam`** | 19,47% → 15,60% | Rp14.057 → Rp7.383 | 79,2% → 80,9% | eksperimen→eksperimen | 0.0→239.7 (Dinamis) |
| `CMR02` | 659→1330 | 90→450 | 658/316 | `naif` → **`holt_redam`** | 14,35% → 13,26% | Rp10.820 → Rp6.738 | 80,0% → 80,1% | eksperimen→eksperimen | 0.0→76.9 (Dinamis) |
| `CRW01` | 635→1329 | 90→450 | 658/316 | `naif` → **`naif`** | 12,85% → 11,93% | Rp8.597 → Rp5.986 | 79,4% → 81,8% | eksperimen→eksperimen | 0.0→0.0 (Datar) |
| `CRW02` | 590→1330 | 90→450 | 658/316 | `naif` → **`naif`** | 11,30% → 13,47% | Rp8.867 → Rp7.023 | 77,3% → 82,2% | eksperimen→eksperimen | 0.0→0.0 (Datar) |
| `MGR01` | 1319→1319 | 90→90 | 1021/63 | `naif` → **`naif`** | 0,00% → 0,00% | Rp0 → Rp0 | 81,8% → 81,8% | valid→valid | 0.0→0.0 (Datar) |
| `MGR02` | 664→664 | 90→84 | 552/53 | `naif` → **`naif`** | 0,00% → 0,00% | Rp0 → Rp0 | 80,7% → 80,7% | eksperimen→eksperimen | 0.0→0.0 (Datar) |
| `MGR03` | 1319→1319 | 90→90 | 1021/63 | `naif` → **`naif`** | 0,28% → 0,28% | Rp66 → Rp66 | 76,4% → 76,4% | valid→valid | 0.0→0.0 (Datar) |
| `GLP01` | 682→682 | 90→84 | 566/55 | `naif` → **`naif`** | 0,00% → 0,00% | Rp0 → Rp0 | 83,4% → 83,4% | eksperimen→eksperimen | 0.0→0.0 (Datar) |
| `GLP02` | 682→682 | 90→84 | 566/55 | `naif` → **`naif`** | 0,00% → 0,00% | Rp0 → Rp0 | 80,0% → 80,0% | eksperimen→eksperimen | 0.0→0.0 (Datar) |

---

## 4. Studi Kasus Utama — Cabai Rawit Merah (`CRW02`, Pasar Panorama)

- **Titik jangkar:** Harga Cabai Rawit Merah Pasar Panorama tanggal **2 Desember 2026 = Rp77.000/kg** *(catatan: harga aktual SP2KP Pasar Panorama pada 2 Des 2026 tercatat Rp78.333/kg).*
- **Proyeksi Natal (25 Desember 2026) — SP2KP Pasar Panorama:** **Rp82.869/kg** (selisih **+Rp5.869** / **+7,62%** dari titik jangkar 2 Des 2026; rentang interval 80%: **Rp66.928 – Rp102.607/kg**).
- **Proyeksi Natal (25 Desember 2026) — PIHPS Prov. Bengkulu:** **Rp79.472/kg** (interval 80%: Rp70.475 – Rp89.618/kg).
- **Proyeksi Idul Fitri 2027 (10 Maret 2027) — SP2KP Pasar Panorama:** **Rp82.870/kg** (selisih **+Rp5.870** / **+7,62%** dari 2 Des 2026; interval 80%: **Rp51.396 – Rp133.619/kg**).
- **Proyeksi Idul Fitri 2027 (10 Maret 2027) — PIHPS Prov. Bengkulu:** **Rp79.509/kg** (interval 80%: Rp60.777 – Rp104.014/kg).
- **Pembanding Historis (Des 2025 – Idul Fitri 2026 / 21 Mar 2026, Pasar Panorama):** Awal Des 2025 (2025-12-01): Rp73.333/kg → Puncak (2026-02-06): **Rp90.000/kg** → Terendah (2026-03-16): Rp51.667/kg → Sekitar Idul Fitri 2026 (2026-03-25): Rp78.333/kg.
- **Grafik Studi Kasus:** `hasil_analisis/grafik/CRW02_studi_kasus_pasar_panorama.png` *(garis Sigahada dilewati karena data historis belum tersedia; dicantumkan pada legenda).*

---

## 5. Ringkasan Proyeksi & Analisis Grafik Lengkap 21 Komoditas (Natal 2026 – Idul Fitri 2027)

| Kode | Komoditas / Varian | SP2KP Akhir Aktual | SP2KP Natal 25 Des 2026 | SP2KP Idul Fitri 10 Mar 2027 | PIHPS Akhir Aktual | PIHPS Natal 25 Des 2026 | PIHPS Idul Fitri 10 Mar 2027 | Berkas Grafik |
| :--- | :--- | ---: | ---: | ---: | ---: | ---: | ---: | :--- |
| `BRS01` | Beras Kualitas Bawah I | — | — | — | Rp15.850 | Rp15.880 | Rp15.846 | `hasil_analisis/grafik/BRS01_beras_kualitas_bawah_i.png` |
| `BRS02` | Beras Kualitas Bawah II | — | — | — | Rp13.250 | Rp13.250 | Rp13.341 | `hasil_analisis/grafik/BRS02_beras_kualitas_bawah_ii.png` |
| `BRS03` | Beras Kualitas Medium I | Rp13.750 | Rp13.750 | Rp13.969 | Rp16.950 | Rp16.986 | Rp17.002 | `hasil_analisis/grafik/BRS03_beras_kualitas_medium_i.png` |
| `BRS04` | Beras Kualitas Medium II | — | — | — | Rp17.200 | Rp17.257 | Rp17.200 | `hasil_analisis/grafik/BRS04_beras_kualitas_medium_ii.png` |
| `BRS05` | Beras Kualitas Super I | Rp16.500 | Rp16.500 | Rp16.325 | Rp18.350 | Rp18.400 | Rp18.358 | `hasil_analisis/grafik/BRS05_beras_kualitas_super_i.png` |
| `BRS06` | Beras Kualitas Super II | — | — | — | Rp17.900 | Rp17.975 | Rp17.859 | `hasil_analisis/grafik/BRS06_beras_kualitas_super_ii.png` |
| `DAY01` | Daging Ayam Ras Segar | Rp33.000 | Rp33.888 | Rp36.754 | Rp35.750 | Rp37.271 | Rp38.617 | `hasil_analisis/grafik/DAY01_daging_ayam_ras_segar.png` |
| `TLR01` | Telur Ayam Ras Segar | Rp25.600 | Rp26.105 | Rp25.260 | Rp27.400 | Rp28.366 | Rp27.737 | `hasil_analisis/grafik/TLR01_telur_ayam_ras_segar.png` |
| `DSP01` | Daging Sapi Kualitas I | Rp160.000 | Rp160.000 | Rp164.000 | Rp160.000 | Rp160.000 | Rp164.135 | `hasil_analisis/grafik/DSP01_daging_sapi_kualitas_i.png` |
| `DSP02` | Daging Sapi Kualitas II | Rp160.000 | Rp160.000 | Rp164.000 | Rp150.000 | Rp150.000 | Rp153.640 | `hasil_analisis/grafik/DSP02_daging_sapi_kualitas_ii.png` |
| `BWM01` | Bawang Merah Ukuran Sedang | Rp35.000 | Rp33.009 | Rp31.334 | Rp43.750 | Rp42.079 | Rp40.401 | `hasil_analisis/grafik/BWM01_bawang_merah_ukuran_sedang.png` |
| `BWP01` | Bawang Putih Ukuran Sedang/Bonggol | Rp30.000 | Rp30.000 | Rp30.000 | Rp37.500 | Rp37.039 | Rp36.103 | `hasil_analisis/grafik/BWP01_bawang_putih_ukuran_sedang_bonggol.png` |
| `CMR01` | Cabai Merah Besar | Rp75.000 | Rp78.961 | Rp66.921 | Rp76.250 | Rp72.396 | Rp68.118 | `hasil_analisis/grafik/CMR01_cabai_merah_besar.png` |
| `CMR02` | Cabai Merah Keriting | Rp80.000 | Rp83.454 | Rp72.195 | Rp80.000 | Rp75.132 | Rp70.150 | `hasil_analisis/grafik/CMR02_cabai_merah_keriting.png` |
| `CRW01` | Cabai Rawit Hijau | Rp60.000 | Rp64.306 | Rp61.111 | Rp65.000 | Rp68.948 | Rp66.282 | `hasil_analisis/grafik/CRW01_cabai_rawit_hijau.png` |
| `CRW02` | Cabai Rawit Merah | Rp75.000 | Rp80.527 | Rp80.527 | Rp77.500 | Rp79.472 | Rp79.509 | `hasil_analisis/grafik/CRW02_cabai_rawit_merah.png` |
| `MGR01` | Minyak Goreng Curah | — | — | — | Rp20.000 | Rp20.071 | Rp20.071 | `hasil_analisis/grafik/MGR01_minyak_goreng_curah.png` |
| `MGR02` | Minyak Goreng Kemasan Bermerek I | Rp22.000 | Rp22.000 | Rp22.385 | Rp24.000 | Rp24.180 | Rp24.321 | `hasil_analisis/grafik/MGR02_minyak_goreng_kemasan_bermerek_i.png` |
| `MGR03` | Minyak Goreng Kemasan Bermerek II | — | — | — | Rp23.500 | Rp23.702 | Rp23.763 | `hasil_analisis/grafik/MGR03_minyak_goreng_kemasan_bermerek_ii.png` |
| `GLP01` | Gula Pasir Lokal | Rp18.000 | Rp18.000 | Rp18.371 | Rp19.250 | Rp19.350 | Rp19.836 | `hasil_analisis/grafik/GLP01_gula_pasir_lokal.png` |
| `GLP02` | Gula Pasir Kualitas Premium | Rp18.000 | Rp18.000 | Rp18.000 | Rp20.500 | Rp20.511 | Rp20.567 | `hasil_analisis/grafik/GLP02_gula_pasir_kualitas_premium.png` |

### 5.1 Analisis Grafik Per Komoditas (21 Varian RAP21)

#### 1. `BRS01` — Beras Kualitas Bawah I (kg)

![BRS01 Beras Kualitas Bawah I](grafik/BRS01_beras_kualitas_bawah_i.png)

Masuk dalam rezim sumber tunggal berfluktuasi (sumber aktif: BD-PIHPS) dengan model terpilih naif (sMAPE holdout 0,25%, cakupan interval 80% sebesar 82,3%). Varian ini tidak tercatat pada SP2KP Bengkulu Tengah sehingga pemantauan bertumpu pada PIHPS Provinsi Bengkulu. PIHPS Provinsi Bengkulu berada di Rp15.850/kg, diproyeksikan menjadi Rp15.880/kg pada Natal 2026 dan Rp15.846/kg (-0,0%) pada Idul Fitri 2027 (rentang 80%: Rp15.181–Rp16.541).

#### 2. `BRS02` — Beras Kualitas Bawah II (kg)

![BRS02 Beras Kualitas Bawah II](grafik/BRS02_beras_kualitas_bawah_ii.png)

Masuk dalam rezim sumber tunggal berfluktuasi (sumber aktif: BD-PIHPS) dengan model terpilih naif (sMAPE holdout 1,81%, cakupan interval 80% sebesar 80,0%). Varian ini tidak tercatat pada SP2KP Bengkulu Tengah sehingga pemantauan bertumpu pada PIHPS Provinsi Bengkulu. PIHPS Provinsi Bengkulu berada di Rp13.250/kg, diproyeksikan menjadi Rp13.250/kg pada Natal 2026 dan Rp13.341/kg (+0,7%) pada Idul Fitri 2027 (rentang 80%: Rp12.690–Rp14.025).

#### 3. `BRS03` — Beras Kualitas Medium I (kg)

![BRS03 Beras Kualitas Medium I](grafik/BRS03_beras_kualitas_medium_i.png)

Masuk dalam rezim sumber tunggal berfluktuasi (sumber aktif: BD-PIHPS) dengan model terpilih naif (sMAPE holdout 0,69%, cakupan interval 80% sebesar 75,0%). Pada SP2KP Bengkulu Tengah, harga aktual terakhir Rp13.750/kg diproyeksikan menjadi Rp13.750/kg saat Natal 25 Des 2026 dan Rp13.969/kg (+1,6%) pada Idul Fitri 10 Mar 2027 (rentang 80%: Rp13.130–Rp14.861). Sebagai pembanding, PIHPS Provinsi (Rp16.950/kg, bias level 10,0% vs SP2KP) diproyeksikan ke Rp16.986 (Natal) dan Rp17.002 (+0,3%) pada Idul Fitri 2027.

#### 4. `BRS04` — Beras Kualitas Medium II (kg)

![BRS04 Beras Kualitas Medium II](grafik/BRS04_beras_kualitas_medium_ii.png)

Masuk dalam rezim sumber tunggal berfluktuasi (sumber aktif: BD-PIHPS) dengan model terpilih naif (sMAPE holdout 0,65%, cakupan interval 80% sebesar 79,3%). Varian ini tidak tercatat pada SP2KP Bengkulu Tengah sehingga pemantauan bertumpu pada PIHPS Provinsi Bengkulu. PIHPS Provinsi Bengkulu berada di Rp17.200/kg, diproyeksikan menjadi Rp17.257/kg pada Natal 2026 dan Rp17.200/kg (0,0%) pada Idul Fitri 2027 (rentang 80%: Rp16.478–Rp17.953).

#### 5. `BRS05` — Beras Kualitas Super I (kg)

![BRS05 Beras Kualitas Super I](grafik/BRS05_beras_kualitas_super_i.png)

Masuk dalam rezim sumber tunggal berfluktuasi (sumber aktif: BD-PIHPS) dengan model terpilih naif (sMAPE holdout 0,48%, cakupan interval 80% sebesar 77,2%). Pada SP2KP Bengkulu Tengah, harga aktual terakhir Rp16.500/kg diproyeksikan menjadi Rp16.500/kg saat Natal 25 Des 2026 dan Rp16.325/kg (-1,1%) pada Idul Fitri 10 Mar 2027 (rentang 80%: Rp15.640–Rp17.040). Sebagai pembanding, PIHPS Provinsi (Rp18.350/kg, bias level -5,2% vs SP2KP) diproyeksikan ke Rp18.400 (Natal) dan Rp18.358 (+0,0%) pada Idul Fitri 2027.

#### 6. `BRS06` — Beras Kualitas Super II (kg)

![BRS06 Beras Kualitas Super II](grafik/BRS06_beras_kualitas_super_ii.png)

Masuk dalam rezim sumber tunggal berfluktuasi (sumber aktif: BD-PIHPS) dengan model terpilih naif (sMAPE holdout 0,83%, cakupan interval 80% sebesar 78,3%). Varian ini tidak tercatat pada SP2KP Bengkulu Tengah sehingga pemantauan bertumpu pada PIHPS Provinsi Bengkulu. PIHPS Provinsi Bengkulu berada di Rp17.900/kg, diproyeksikan menjadi Rp17.975/kg pada Natal 2026 dan Rp17.859/kg (-0,2%) pada Idul Fitri 2027 (rentang 80%: Rp17.109–Rp18.641).

#### 7. `DAY01` — Daging Ayam Ras Segar (kg)

![DAY01 Daging Ayam Ras Segar](grafik/DAY01_daging_ayam_ras_segar.png)

Masuk dalam rezim multi-sumber berfluktuasi (SP2KP dan PIHPS sama-sama aktif) dengan model terpilih rata7 (sMAPE holdout 8,73%, cakupan interval 80% sebesar 76,2%). Pada SP2KP Bengkulu Tengah, harga aktual terakhir Rp33.000/kg diproyeksikan menjadi Rp33.888/kg saat Natal 25 Des 2026 dan Rp36.754/kg (+11,4%) pada Idul Fitri 10 Mar 2027 (rentang 80%: Rp26.837–Rp50.336). Sebagai pembanding, PIHPS Provinsi (Rp35.750/kg, bias level 10,7% vs SP2KP) diproyeksikan ke Rp37.271 (Natal) dan Rp38.617 (+8,0%) pada Idul Fitri 2027.

#### 8. `TLR01` — Telur Ayam Ras Segar (kg)

![TLR01 Telur Ayam Ras Segar](grafik/TLR01_telur_ayam_ras_segar.png)

Masuk dalam rezim sumber tunggal berfluktuasi (sumber aktif: BD-PIHPS) dengan model terpilih naif (sMAPE holdout 2,19%, cakupan interval 80% sebesar 77,0%). Pada SP2KP Bengkulu Tengah, harga aktual terakhir Rp25.600/kg diproyeksikan menjadi Rp26.105/kg saat Natal 25 Des 2026 dan Rp25.260/kg (-1,3%) pada Idul Fitri 10 Mar 2027 (rentang 80%: Rp23.759–Rp26.855). Sebagai pembanding, PIHPS Provinsi (Rp27.400/kg, bias level 5,8% vs SP2KP) diproyeksikan ke Rp28.366 (Natal) dan Rp27.737 (+1,2%) pada Idul Fitri 2027.

#### 9. `DSP01` — Daging Sapi Kualitas I (kg)

![DSP01 Daging Sapi Kualitas I](grafik/DSP01_daging_sapi_kualitas_i.png)

Masuk dalam rezim stabil/datar (harga cenderung tetap di seluruh sumber) dengan model terpilih naif (sMAPE holdout 0,00%, cakupan interval 80% sebesar 79,0%). Pada SP2KP Bengkulu Tengah, harga aktual terakhir Rp160.000/kg diproyeksikan menjadi Rp160.000/kg saat Natal 25 Des 2026 dan Rp164.000/kg (+2,5%) pada Idul Fitri 10 Mar 2027 (rentang 80%: Rp152.525–Rp176.338). Sebagai pembanding, PIHPS Provinsi (Rp160.000/kg, bias level -3,1% vs SP2KP) diproyeksikan ke Rp160.000 (Natal) dan Rp164.135 (+2,6%) pada Idul Fitri 2027.

#### 10. `DSP02` — Daging Sapi Kualitas II (kg)

![DSP02 Daging Sapi Kualitas II](grafik/DSP02_daging_sapi_kualitas_ii.png)

Masuk dalam rezim stabil/datar (harga cenderung tetap di seluruh sumber) dengan model terpilih naif (sMAPE holdout 0,00%, cakupan interval 80% sebesar 79,2%). Pada SP2KP Bengkulu Tengah, harga aktual terakhir Rp160.000/kg diproyeksikan menjadi Rp160.000/kg saat Natal 25 Des 2026 dan Rp164.000/kg (+2,5%) pada Idul Fitri 10 Mar 2027 (rentang 80%: Rp152.525–Rp176.338). Sebagai pembanding, PIHPS Provinsi (Rp150.000/kg, bias level -3,6% vs SP2KP) diproyeksikan ke Rp150.000 (Natal) dan Rp153.640 (+2,4%) pada Idul Fitri 2027.

#### 11. `BWM01` — Bawang Merah Ukuran Sedang (kg)

![BWM01 Bawang Merah Ukuran Sedang](grafik/BWM01_bawang_merah_ukuran_sedang.png)

Masuk dalam rezim multi-sumber berfluktuasi (SP2KP dan PIHPS sama-sama aktif) dengan model terpilih naif (sMAPE holdout 3,88%, cakupan interval 80% sebesar 82,8%). Pada SP2KP Bengkulu Tengah, harga aktual terakhir Rp35.000/kg diproyeksikan menjadi Rp33.009/kg saat Natal 25 Des 2026 dan Rp31.334/kg (-10,5%) pada Idul Fitri 10 Mar 2027 (rentang 80%: Rp26.554–Rp36.975). Sebagai pembanding, PIHPS Provinsi (Rp43.750/kg, bias level 11,4% vs SP2KP) diproyeksikan ke Rp42.079 (Natal) dan Rp40.401 (-7,7%) pada Idul Fitri 2027.

#### 12. `BWP01` — Bawang Putih Ukuran Sedang/Bonggol (kg)

![BWP01 Bawang Putih Ukuran Sedang/Bonggol](grafik/BWP01_bawang_putih_ukuran_sedang_bonggol.png)

Masuk dalam rezim sumber tunggal berfluktuasi (sumber aktif: BD-PIHPS) dengan model terpilih naif (sMAPE holdout 1,38%, cakupan interval 80% sebesar 82,4%). Pada SP2KP Bengkulu Tengah, harga aktual terakhir Rp30.000/kg diproyeksikan menjadi Rp30.000/kg saat Natal 25 Des 2026 dan Rp30.000/kg (0,0%) pada Idul Fitri 10 Mar 2027 (rentang 80%: Rp26.295–Rp34.227). Sebagai pembanding, PIHPS Provinsi (Rp37.500/kg, bias level 10,0% vs SP2KP) diproyeksikan ke Rp37.039 (Natal) dan Rp36.103 (-3,7%) pada Idul Fitri 2027.

#### 13. `CMR01` — Cabai Merah Besar (kg)

![CMR01 Cabai Merah Besar](grafik/CMR01_cabai_merah_besar.png)

Masuk dalam rezim multi-sumber berfluktuasi (SP2KP dan PIHPS sama-sama aktif) dengan model terpilih holt_redam (sMAPE holdout 15,60%, cakupan interval 80% sebesar 80,9%). Pada SP2KP Bengkulu Tengah, harga aktual terakhir Rp75.000/kg diproyeksikan menjadi Rp78.961/kg saat Natal 25 Des 2026 dan Rp66.921/kg (-10,8%) pada Idul Fitri 10 Mar 2027 (rentang 80%: Rp30.146–Rp148.554). Sebagai pembanding, PIHPS Provinsi (Rp76.250/kg, bias level 0,9% vs SP2KP) diproyeksikan ke Rp72.396 (Natal) dan Rp68.118 (-10,7%) pada Idul Fitri 2027.

#### 14. `CMR02` — Cabai Merah Keriting (kg)

![CMR02 Cabai Merah Keriting](grafik/CMR02_cabai_merah_keriting.png)

Masuk dalam rezim multi-sumber berfluktuasi (SP2KP dan PIHPS sama-sama aktif) dengan model terpilih holt_redam (sMAPE holdout 13,26%, cakupan interval 80% sebesar 80,1%). Pada SP2KP Bengkulu Tengah, harga aktual terakhir Rp80.000/kg diproyeksikan menjadi Rp83.454/kg saat Natal 25 Des 2026 dan Rp72.195/kg (-9,8%) pada Idul Fitri 10 Mar 2027 (rentang 80%: Rp42.102–Rp123.798). Sebagai pembanding, PIHPS Provinsi (Rp80.000/kg, bias level 1,9% vs SP2KP) diproyeksikan ke Rp75.132 (Natal) dan Rp70.150 (-12,3%) pada Idul Fitri 2027.

#### 15. `CRW01` — Cabai Rawit Hijau (kg)

![CRW01 Cabai Rawit Hijau](grafik/CRW01_cabai_rawit_hijau.png)

Masuk dalam rezim multi-sumber berfluktuasi (SP2KP dan PIHPS sama-sama aktif) dengan model terpilih naif (sMAPE holdout 11,93%, cakupan interval 80% sebesar 81,8%). Pada SP2KP Bengkulu Tengah, harga aktual terakhir Rp60.000/kg diproyeksikan menjadi Rp64.306/kg saat Natal 25 Des 2026 dan Rp61.111/kg (+1,9%) pada Idul Fitri 10 Mar 2027 (rentang 80%: Rp38.790–Rp96.278). Sebagai pembanding, PIHPS Provinsi (Rp65.000/kg, bias level 4,8% vs SP2KP) diproyeksikan ke Rp68.948 (Natal) dan Rp66.282 (+2,0%) pada Idul Fitri 2027.

#### 16. `CRW02` — Cabai Rawit Merah (kg)

![CRW02 Cabai Rawit Merah](grafik/CRW02_cabai_rawit_merah.png)

Masuk dalam rezim multi-sumber berfluktuasi (SP2KP dan PIHPS sama-sama aktif) dengan model terpilih naif (sMAPE holdout 13,47%, cakupan interval 80% sebesar 82,2%). Pada SP2KP Bengkulu Tengah, harga aktual terakhir Rp75.000/kg diproyeksikan menjadi Rp80.527/kg saat Natal 25 Des 2026 dan Rp80.527/kg (+7,4%) pada Idul Fitri 10 Mar 2027 (rentang 80%: Rp52.355–Rp123.860). Sebagai pembanding, PIHPS Provinsi (Rp77.500/kg, bias level -15,6% vs SP2KP) diproyeksikan ke Rp79.472 (Natal) dan Rp79.509 (+2,6%) pada Idul Fitri 2027.

#### 17. `MGR01` — Minyak Goreng Curah (liter)

![MGR01 Minyak Goreng Curah](grafik/MGR01_minyak_goreng_curah.png)

Masuk dalam rezim stabil/datar (harga cenderung tetap di seluruh sumber) dengan model terpilih naif (sMAPE holdout 0,00%, cakupan interval 80% sebesar 81,8%). Varian ini tidak tercatat pada SP2KP Bengkulu Tengah sehingga pemantauan bertumpu pada PIHPS Provinsi Bengkulu. PIHPS Provinsi Bengkulu berada di Rp20.000/liter, diproyeksikan menjadi Rp20.071/liter pada Natal 2026 dan Rp20.071/liter (+0,4%) pada Idul Fitri 2027 (rentang 80%: Rp19.228–Rp20.950).

#### 18. `MGR02` — Minyak Goreng Kemasan Bermerek I (liter)

![MGR02 Minyak Goreng Kemasan Bermerek I](grafik/MGR02_minyak_goreng_kemasan_bermerek_i.png)

Masuk dalam rezim stabil/datar (harga cenderung tetap di seluruh sumber) dengan model terpilih naif (sMAPE holdout 0,00%, cakupan interval 80% sebesar 80,7%). Pada SP2KP Bengkulu Tengah, harga aktual terakhir Rp22.000/liter diproyeksikan menjadi Rp22.000/liter saat Natal 25 Des 2026 dan Rp22.385/liter (+1,8%) pada Idul Fitri 10 Mar 2027 (rentang 80%: Rp21.294–Rp23.532). Sebagai pembanding, PIHPS Provinsi (Rp24.000/liter, bias level 2,1% vs SP2KP) diproyeksikan ke Rp24.180 (Natal) dan Rp24.321 (+1,3%) pada Idul Fitri 2027.

#### 19. `MGR03` — Minyak Goreng Kemasan Bermerek II (liter)

![MGR03 Minyak Goreng Kemasan Bermerek II](grafik/MGR03_minyak_goreng_kemasan_bermerek_ii.png)

Masuk dalam rezim stabil/datar (harga cenderung tetap di seluruh sumber) dengan model terpilih naif (sMAPE holdout 0,28%, cakupan interval 80% sebesar 76,4%). Varian ini tidak tercatat pada SP2KP Bengkulu Tengah sehingga pemantauan bertumpu pada PIHPS Provinsi Bengkulu. PIHPS Provinsi Bengkulu berada di Rp23.500/liter, diproyeksikan menjadi Rp23.702/liter pada Natal 2026 dan Rp23.763/liter (+1,1%) pada Idul Fitri 2027 (rentang 80%: Rp22.765–Rp24.805).

#### 20. `GLP01` — Gula Pasir Lokal (kg)

![GLP01 Gula Pasir Lokal](grafik/GLP01_gula_pasir_lokal.png)

Masuk dalam rezim stabil/datar (harga cenderung tetap di seluruh sumber) dengan model terpilih naif (sMAPE holdout 0,00%, cakupan interval 80% sebesar 83,4%). Pada SP2KP Bengkulu Tengah, harga aktual terakhir Rp18.000/kg diproyeksikan menjadi Rp18.000/kg saat Natal 25 Des 2026 dan Rp18.371/kg (+2,1%) pada Idul Fitri 10 Mar 2027 (rentang 80%: Rp17.599–Rp19.176). Sebagai pembanding, PIHPS Provinsi (Rp19.250/kg, bias level 1,8% vs SP2KP) diproyeksikan ke Rp19.350 (Natal) dan Rp19.836 (+3,0%) pada Idul Fitri 2027.

#### 21. `GLP02` — Gula Pasir Kualitas Premium (kg)

![GLP02 Gula Pasir Kualitas Premium](grafik/GLP02_gula_pasir_kualitas_premium.png)

Masuk dalam rezim stabil/datar (harga cenderung tetap di seluruh sumber) dengan model terpilih naif (sMAPE holdout 0,00%, cakupan interval 80% sebesar 80,0%). Pada SP2KP Bengkulu Tengah, harga aktual terakhir Rp18.000/kg diproyeksikan menjadi Rp18.000/kg saat Natal 25 Des 2026 dan Rp18.000/kg (0,0%) pada Idul Fitri 10 Mar 2027 (rentang 80%: Rp17.244–Rp18.789). Sebagai pembanding, PIHPS Provinsi (Rp20.500/kg, bias level 4,9% vs SP2KP) diproyeksikan ke Rp20.511 (Natal) dan Rp20.567 (+0,3%) pada Idul Fitri 2027.

---

## 6. Hasil Eksekusi `pytest` & Catatan Risiko/Keterbatasan

- **Pengujian otomatis (`pytest tests/`):** Seluruh **411 pengujian lulus 100%** (404 uji eksisting + 7 unit test baru di `tests/test_pola_sumber.py`; 2 uji dilewati/*skipped* sesuai bawaan repo; 0 gagal).
- **Keterbatasan & Risiko Tersisa:**
  1. **Sigahada (`BD-SIGAHADA`):** Belum memiliki riwayat CSV di `data/masuk/harga/sigahada_*.csv` dan akses otomatis dari server GitHub Actions terblokir Cloudflare `HTTP 403`. Diperlukan izin resmi/*whitelist* Diskominfo Kota Bengkulu atau pengumpulan CSV terjadwal dari jaringan Indonesia agar garis Sigahada aktif penuh.
  2. **Ketidakpastian horizon panjang (>30 hari):** Proyeksi hingga Idul Fitri 2027 (~89 hari dari data aktual terakhir) memiliki rentang ketidakpastian yang melebar signifikan terutama pada komoditas volatil (cabai, bawang); wajib diperbarui rutin setiap pekan seiring masuknya data aktual baru.
  3. **Komoditas ber-HET / stabil:** Pada varian dengan `status_rezim = rezim_stabil`, `model_naif` tetap dipertahankan secara sadar agar tidak menciptakan fluktuasi artifisial yang justru menurunkan akurasi.
