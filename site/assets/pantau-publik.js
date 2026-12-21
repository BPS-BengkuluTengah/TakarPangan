// Logika tampilan halaman publik pantau-pangan.html. Fungsi murni diuji di Node; gambarGrafikPublik butuh DOM dan Chart.js.
import { selisihHarga } from "./selisih.js";

const PERIODE = [["harian", "Harian", "d-d"], ["mingguan", "Mingguan", "w-w"], ["bulanan", "Bulanan", "m-m"],
  ["triwulanan", "Triwulanan", "q-q"], ["semesteran", "Semesteran", "s-s"], ["tahunan", "Tahunan", "y-y"]];
const AMBANG_DATAR = 0.5;

const ada = (x) => x !== null && x !== undefined && !Number.isNaN(x);

/** Varian dengan kenaikan harga bulanan terbesar. Varian tanpa angka perubahan dilewati. */
export function pilihPerhatian(varian, n = 3) {
  return varian.filter((v) => ada(v.perubahan?.bulanan)).sort((a, b) => b.perubahan.bulanan - a.perubahan.bulanan).slice(0, n);
}

const rata = (arr) => (arr.length ? arr.reduce((a, b) => a + b, 0) / arr.length : null);

/** Rata-rata perubahan harga per periode: rata-rata varian tiap komoditas, lalu rata-rata antarkomoditas. */
export function hitungBanding(varian, komoditas) {
  return PERIODE.map(([kunci, nama, singkat]) => {
    const perKomoditas = komoditas.map((k) => rata(k.varian
      .map((kode) => varian.find((v) => v.kode === kode)?.perubahan?.[kunci]).filter(ada))).filter((x) => x !== null);
    const nilai = rata(perKomoditas);
    if (nilai === null) return { kunci, nama, singkat, nilai: null, arah: "datar", label: "Belum ada data" };
    const arah = nilai > AMBANG_DATAR ? "naik" : nilai < -AMBANG_DATAR ? "turun" : "datar";
    return { kunci, nama, singkat, nilai, arah, label: { naik: "Naik", turun: "Turun", datar: "Stabil" }[arah] };
  });
}

/** Selisih harga sekarang dengan sebulan lalu: { kini, lalu, tanggal, selisih, persen } atau null. */
export function selisihBulanan(v) {
  return selisihHarga({ harga_terakhir: v.harga_terakhir, harga_acuan: { bulanan: v.harga_sebulan_lalu }, perubahan: v.perubahan }, "bulanan");
}

const css = (nama, cadangan) => getComputedStyle(document.documentElement).getPropertyValue(`--${nama}`).trim() || cadangan;

/** Grafik harga teramati satu varian (tanpa garis perkiraan). `opsi`: { hari: 30|90, tipe: "garis"|"area"|"batang" }. */
export function gambarGrafikPublik(kanvas, v, { hari = 30, tipe = "garis" } = {}) {
  const tanggal = v.seri.tanggal.slice(-hari), harga = v.seri.harga.slice(-hari);
  const warna = css("biru", "#2f6db5");
  return new window.Chart(kanvas, {
    type: tipe === "batang" ? "bar" : "line",
    data: { labels: tanggal, datasets: [{ label: `${v.nama} (Rp/${v.satuan})`, data: harga, borderColor: warna, backgroundColor: tipe === "garis" ? warna : `${warna}33`,
      fill: tipe === "area", spanGaps: true, pointRadius: 0, borderWidth: 2, tension: 0.25 }] },
    options: { responsive: true, maintainAspectRatio: false, animation: false, plugins: { legend: { display: false } },
      scales: { x: { ticks: { maxTicksLimit: 6 } }, y: { ticks: { callback: (x) => Number(x).toLocaleString("id-ID") } } } },
  });
}
