# Halaman publik Pemantauan Harga Pangan

## Maksud
Halaman mandiri untuk dipresentasikan ke Pemda dan boleh dilihat masyarakat umum tanpa login. Tampilannya mengikuti
beranda TPID (`site/index.html`, `#beranda-tpid`), tetapi isinya dibuat umum dan tanpa informasi dapur.

## Tujuan
- Satu berkas baru `site/pantau-pangan.html`, tanpa login, tanpa tautan dari menu, dengan `noindex`.
- Angka selalu terkini: membaca satu berkas data khusus `data/publik.json` yang disusun pipeline dari daftar kolom
  yang diizinkan (bukan menyaring di browser). Alasan: pada mode Firebase, berkas data lain hanya bisa dibaca setelah login,
  dan berkas lain memuat kolom model/sinyal/sumber.
- Rapi di laptop, proyektor, dan ponsel.

## Bukan tujuan
- Tidak mengubah halaman lama, menu, atau aturan akses.
- Bukan mode videotron atau slide. Tidak ada kontrol admin.
- Tidak mengubah akses berkas data lain. `publik.json` satu-satunya berkas data yang ditambahkan ke daftar terbuka.

## Isi
Ditampilkan: harga utama, peta pasar, grafik pergerakan harga (30/90 hari), perbandingan perubahan harga,
komoditas yang perlu dicermati (harga dan kenaikan saja), inflasi resmi BPS, situasi menjelang hari raya.

Dibuang: Mutu Model Peramalan, Tindak Lanjut Sinyal Harga, catatan model, kata "sinyal"/"model"/"sumber data",
tombol Mode Videotron, nama pengguna atau akun.

## Batasan
- Bagian yang datanya kosong atau gagal dimuat menampilkan "Data belum tersedia", bukan galat.
- Uji otomatis memastikan halaman tidak memuat bagian atau kata rahasia di atas.

## Pendekatan
A) isi tetap, B) semua langsung dari data, C) gabungan. Pemilik memilih tampilan seperti beranda TPID dengan data
hidup (setara B). Penjelasan singkat ditulis tetap seperlunya. Cara membuat (satu berkas HTML + JS kecil memakai ulang
aset yang ada) adalah keputusan pembangun.

## Diserahkan ke pembangun
Daftar kartu harga utama, judul dan teks umum, serta pemakaian ulang fungsi grafik/peta yang sudah ada.
Bila angka proyeksi ingin ditampilkan, itu perlu persetujuan terpisah (default: tidak ditampilkan).
