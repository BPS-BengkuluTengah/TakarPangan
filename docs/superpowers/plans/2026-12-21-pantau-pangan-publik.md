# Halaman Publik Pemantauan Harga Pangan Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Halaman mandiri `site/pantau-pangan.html` yang bisa dibuka siapa pun tanpa login, bergaya beranda TPID, tanpa informasi dapur.

**Architecture:** Pipeline menyusun `data/publik.json` dari daftar kolom yang diizinkan (whitelist) dan menambahkannya ke daftar berkas publik. Halaman hanya membaca `publik.json`, jadi data rahasia tidak pernah sampai ke browser. Logika tampilan murni ada di `site/assets/pantau-publik.js` supaya bisa diuji di Node.

**Tech Stack:** Python (pipeline, pytest), JavaScript ES module (node --test), Chart.js dan Leaflet yang sudah ada di `site/vendor`.

**Spec:** `docs/superpowers/specs/2026-12-21-pantau-pangan-publik-design.md`

## Global Constraints

- Tidak mengubah halaman, menu, atau aturan akses yang ada. Satu-satunya perubahan pada kode lama: `publik.json` masuk daftar berkas publik (`BERKAS_PUBLIK` di `pipeline/firestore_sinkron.py` dan `site/assets/app.js`) dan `site/robots.txt`.
- Halaman tidak memanggil `pasangKerangka` (itu mengalihkan ke login pada mode Firebase) dan tidak ada tautan dari menu mana pun.
- Halaman berisi `<meta name="robots" content="noindex">`.
- Bahasa Indonesia umum. Halaman dan modulnya tidak memuat kata: sinyal, model, kebijakan, sumber, videotron, peramalan, tindak lanjut.
- `publik.json` hanya berisi harga yang teramati (bukan proyeksi, baseline, atau pembanding model).
- Mode demo menampilkan "DATA DEMO, BUKAN ANGKA RESMI".

## Review Focus

- Mode Firebase, pengunjung belum login: halaman tetap tampil dari `publik.json` dan `meta.json` saja.
- `publik.json` gagal dimuat (404/galat): halaman menampilkan "Data belum tersedia", bukan layar kosong.
- Varian dengan harga atau perubahan `null`: tampil "–", tidak pernah "NaN" atau "undefined".
- Leaflet gagal dimuat (proyektor tanpa internet): peta diganti pesan, bagian lain tetap jalan.
- Seri harga memuat `null` (hari tanpa data): grafik menyambung tanpa error.

---

### Task 1: Berkas `publik.json` dari pipeline

**Files:**
- Create: `pipeline/publik.py`, `tests/test_publik.py`
- Modify: `pipeline/proses.py` (panggil di akhir `jalankan`, setelah tulis terakhir `meta.json`), `pipeline/firestore_sinkron.py` (`BERKAS_PUBLIK`), `site/assets/app.js` (`BERKAS_PUBLIK`)

**Interfaces:**
- Produces: `pipeline.publik.susun_publik(ringkasan: dict, master: dict, pasar: dict, seri: dict[str, dict], meta: dict) -> dict` (murni, tanpa I/O) dan `tulis_publik(keluaran: Path) -> Path` (membaca `ringkasan.json`, `master.json`, `pasar.json`, `seri/*.json`, `meta.json` dari `keluaran`, menulis `publik.json`).
- Bentuk `publik.json`:
  - `dibuat`, `tanggal_data_terakhir`, `mode_demo` (dari meta)
  - `komoditas`: `[{kode, nama, varian: [kode]}]`
  - `varian`: `[{kode, nama, komoditas, satuan, harga_terakhir, tanggal_terakhir, harga_sebulan_lalu: {harga, tanggal} | null, perubahan: {harian, mingguan, bulanan, triwulanan, semesteran, tahunan}, seri: {tanggal: [iso], harga: [int|null]}}]` (seri 90 hari terakhir dari `aktual`)
  - `pasar`: `[{kode, nama, wilayah, lat, lon, terkini: [{kode_varian, harga, tanggal}]}]`
  - `hari_raya`: `{berikutnya: {nama, tanggal, status, hari_menuju} | null, profil_top: [{nama, kenaikan_puncak_persen}]}`
  - `inflasi_bps`: disalin apa adanya dari `ringkasan.inflasi_bps`

- [ ] **Step 1: Tulis uji gagal** di `tests/test_publik.py`. Fixture modul memakai pola `keluaran_demo` di `tests/test_proses.py` (`proses.jalankan` mode demo). Uji:
  - `test_publik_json_ada_dan_berisi_varian`: `publik.json` ada, jumlah `varian` sama dengan `ringkasan.json` (21), tiap varian punya `seri.harga` sepanjang `seri.tanggal` (maks 90).
  - `test_publik_tanpa_kolom_dapur`: telusuri seluruh JSON secara rekursif; tidak ada kunci di himpunan `{"sinyal","proyeksi","proyeksi_h7","baseline","deviasi_persen","model","seleksi_pola","sumber","trust_cabai","blank_spot","ketepatan","peran","pembanding","per_pasar","anomali","catatan","n"}`.
  - `test_publik_masuk_daftar_terbuka`: `"publik.json" in firestore_sinkron.BERKAS_PUBLIK`.
  - `test_susun_publik_varian_tanpa_harga`: `susun_publik` dengan satu varian `harga_terakhir=None` dan `harga_acuan` kosong menghasilkan `harga_sebulan_lalu=None` dan tidak error.
- [ ] **Step 2: Jalankan** `python -m pytest tests/test_publik.py -q`. Harapan: gagal (modul belum ada).
- [ ] **Step 3: Implementasi** `pipeline/publik.py` sesuai bentuk di atas. `harga_sebulan_lalu` diambil dari `varian.harga_acuan.bulanan`. Hanya salin kolom yang disebut (whitelist, jangan salin objek lalu hapus kolom). Pasar tanpa `lat`/`lon` tetap ikut dengan nilai `null`.
- [ ] **Step 4: Sambungkan.** Panggil `publik.tulis_publik(keluaran)` di akhir `jalankan`. Tambahkan `"publik.json"` ke kedua `BERKAS_PUBLIK`.
- [ ] **Step 5: Jalankan** `python -m pytest tests/test_publik.py tests/test_proses.py tests/test_firestore_sinkron.py -q`. Harapan: lulus semua (uji lama tidak rusak).
- [ ] **Step 6: Commit** `git add pipeline/publik.py pipeline/proses.py pipeline/firestore_sinkron.py site/assets/app.js tests/test_publik.py && git commit -m "Susun publik.json untuk halaman pemantauan publik"`

### Task 2: Logika tampilan murni

**Files:**
- Create: `site/assets/pantau-publik.js`, `tests_js/pantau-publik.test.mjs`

**Interfaces:**
- Consumes: bentuk `publik.json` dari Task 1; `selisihHarga`, `ringkasHariIni` dari `site/assets/selisih.js` bila sesuai (varian publik membawa `harga_sebulan_lalu`, bukan `harga_acuan`: buat adaptor kecil di modul ini, jangan ubah `selisih.js`).
- Produces:
  - `pilihPerhatian(varian: Varian[], n = 3): Varian[]` mengurutkan menurun menurut `perubahan.bulanan`, mengabaikan yang `null`.
  - `hitungBanding(varian: Varian[], komoditas: Komoditas[]): {kunci, nama, singkat, nilai: number|null, arah: "naik"|"turun"|"datar", label: "Naik"|"Turun"|"Stabil"|"Belum ada data"}[]` untuk enam periode (harian..tahunan), rata-rata per komoditas lalu antarkomoditas; ambang datar ±0,5 (sama dengan beranda TPID).
  - `selisihBulanan(v: Varian): {kini, lalu, tanggal, selisih, persen} | null`.
  - `gambarGrafikPublik(kanvas: HTMLCanvasElement, v: Varian, opsi: {hari: 30|90, tipe: "garis"|"area"|"batang"}): Chart` memakai `window.Chart`, `spanGaps: true`, tanpa baseline/proyeksi.

- [ ] **Step 1: Tulis uji gagal** di `tests_js/pantau-publik.test.mjs` (pola `node:test`, lihat `tests_js/beranda.test.mjs`):
  - `pilihPerhatian` mengembalikan 3 varian dengan kenaikan bulanan terbesar dan melewati `perubahan.bulanan === null`.
  - `hitungBanding` mengembalikan 6 baris; nilai `0.3` menghasilkan `arah: "datar"`, `label: "Stabil"`; nilai `2` menghasilkan `"naik"`; semua `null` menghasilkan `label: "Belum ada data"`.
  - `selisihBulanan` mengembalikan `null` bila `harga_sebulan_lalu` atau `harga_terakhir` kosong.
- [ ] **Step 2: Jalankan** `node --test tests_js/pantau-publik.test.mjs`. Harapan: gagal.
- [ ] **Step 3: Implementasi** fungsi-fungsi di atas. `gambarGrafikPublik` boleh tidak diuji di Node (butuh DOM); jaga agar impor modul tidak menyentuh `window` saat dimuat.
- [ ] **Step 4: Jalankan** `node --test tests_js/pantau-publik.test.mjs`. Harapan: lulus.
- [ ] **Step 5: Commit** `git add site/assets/pantau-publik.js tests_js/pantau-publik.test.mjs && git commit -m "Logika tampilan halaman pemantauan publik"`

### Task 3: Halaman `pantau-pangan.html`

**Files:**
- Create: `site/pantau-pangan.html`, `tests_js/pantau-halaman.test.mjs`
- Modify: `site/robots.txt` (tambah `Disallow: /pantau-pangan.html`), `docs/PANDUAN_OPERASIONAL.md` (satu paragraf pendek: alamat halaman, isinya, dan bahwa halaman tidak ada di menu)

**Interfaces:**
- Consumes: `muatJSON`, `esc`, `rp`, `persen`, `tgl`, `angka`, `muatLeaflet`, `saatTemaBerubah` dari `site/assets/app.js`; `ikon`, `gambarKomoditas`, `bulanTahun`, `htmlSelisih` dari `site/assets/dashboard.js`; fungsi Task 2. Hanya `muatJSON("publik.json")` yang boleh dipanggil.
- Produces: halaman dengan bagian berurutan: judul, kalimat ringkas hari ini, kartu harga utama (4 sampai 6 varian, prioritas komoditas cabai, beras, bawang, minyak goreng, gula, telur bila ada), peta pasar (titik seragam, tanpa warna kondisi), grafik pergerakan harga (pilih varian, 30/90 hari, garis/area/batang), Komoditas yang Perlu Dicermati (3 kartu, hanya harga dan selisih), Perbandingan Perubahan Harga, Inflasi Resmi BPS (`inflasi-bps.js`, `panelInflasi`/`gambarTrenInflasi`, tanpa tombol rincian), Situasi Menjelang Hari Raya (tanpa catatan "pemantauan intensif"), kaki halaman dengan tanggal data atau banner demo.

- [ ] **Step 1: Tulis uji gagal** `tests_js/pantau-halaman.test.mjs` yang membaca `site/pantau-pangan.html` dan `site/assets/pantau-publik.js` sebagai teks:
  - tidak cocok dengan `/sinyal|model|kebijakan|sumber|videotron|peramalan|tindak lanjut|pasangKerangka/i`
  - memuat `<meta name="robots" content="noindex">`
  - semua panggilan `muatJSON(` hanya dengan argumen `"publik.json"`
  - `site/robots.txt` memuat `Disallow: /pantau-pangan.html`
- [ ] **Step 2: Jalankan** `node --test tests_js/pantau-halaman.test.mjs`. Harapan: gagal.
- [ ] **Step 3: Implementasi halaman.** Mulai dari kerangka `site/index.html` (blok `#beranda-tpid`, kelas `dash-*` dari `dasbor.css`), buang bagian dapur sesuai Global Constraints, tulis kepala halaman sendiri (logo `assets/logo-bps.png`, judul, periode data) tanpa menu. Skrip modul memuat `publik.json` dalam satu `try/catch`: galat menampilkan "Data belum tersedia" di tiap panel. Tiap panel dirender oleh fungsi terpisah yang gagal sendiri-sendiri (peta gagal tidak mematikan grafik). Judul panel dan teks memakai bahasa umum (mis. "Komoditas yang Perlu Dicermati", bukan "Komoditas Prioritas").
- [ ] **Step 4: Jalankan** `node --test tests_js/pantau-halaman.test.mjs` dan `npm test`. Harapan: lulus.
- [ ] **Step 5: Verifikasi di browser** (Playwright bawaan, `chromium.launch()`): hasilkan data demo ke folder sementara (lihat flag demo di `pipeline/__main__.py`), sajikan `site/` dengan `python -m http.server`, lalu cek tiga kondisi dengan tangkapan layar (`deviceScaleFactor: 1`) dan baca konsol:
  1. Normal: semua panel terisi, konsol tanpa galat, tidak ada teks "NaN"/"undefined".
  2. Mode Firebase: ubah `meta.json` menjadi `"login": "firebase"` dan hapus semua berkas data selain `meta.json`, `master.json`, `publik.json`. Halaman harus tetap tampil penuh.
  3. `publik.json` dihapus: semua panel menampilkan "Data belum tersedia".
  Periksa juga lebar 390px (ponsel) dan 1280px (proyektor): tidak ada panel terpotong.
- [ ] **Step 6: Commit** `git add site/pantau-pangan.html site/robots.txt docs/PANDUAN_OPERASIONAL.md tests_js/pantau-halaman.test.mjs && git commit -m "Halaman publik pemantauan harga pangan"`
