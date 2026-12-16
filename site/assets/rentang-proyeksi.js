const angka = x => Math.round(x).toLocaleString('id-ID');
export function selRentang(p) {
  if (!p || ![p.prediksi, p.bawah, p.atas].every(Number.isFinite)) return '<span class="menunggu">Belum tersedia</span>';
  return `<strong>${angka(p.prediksi)}</strong><div class="dsb-interval">${angka(p.bawah)} sampai ${angka(p.atas)}</div>`;
}

// Harga terakhir dipakai sebagai harga hari ini paling lama sekian hari (sama dengan anggapan model: harga bertahan).
export const UMUR_MAKS_HARGA_TERAKHIR = 7;
const hariAntara = (dari, ke) => Math.round((Date.parse(ke + 'T00:00:00Z') - Date.parse(dari + 'T00:00:00Z')) / 86400000);

export function hargaHariIni(v, tanggal, asal, proyeksi) {
  if (v.tanggal_aktual === tanggal && Number.isFinite(v.harga_aktual))
    return { prediksi: v.harga_aktual, bawah: v.harga_aktual, atas: v.harga_aktual, tercatat: true };
  const h = hariAntara(asal, tanggal);
  const p = h > 0 ? proyeksi(v, h) : null;
  if (p) return p;
  // Hari ini belum ada harga tercatat dan belum masuk jangkauan proyeksi (proyeksi berangkat dari tanggal data terbaru
  // semua varian, jadi varian yang belum dicatat hari ini tidak punya angka untuk hari ini): pakai harga terakhir.
  const umur = v.tanggal_aktual ? hariAntara(v.tanggal_aktual, tanggal) : NaN;
  if (Number.isFinite(v.harga_aktual) && umur > 0 && umur <= UMUR_MAKS_HARGA_TERAKHIR)
    return { prediksi: v.harga_aktual, bawah: v.harga_aktual, atas: v.harga_aktual, terakhir: true, tanggal: v.tanggal_aktual };
  return null;
}
