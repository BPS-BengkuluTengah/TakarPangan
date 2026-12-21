import assert from "node:assert/strict";
import test from "node:test";
import { hitungBanding, pilihPerhatian, selisihBulanan } from "../site/assets/pantau-publik.js";

const v = (kode, bulanan, extra = {}) => ({ kode, nama: kode, harga_terakhir: 100, harga_sebulan_lalu: { harga: 90, tanggal: "2026-11-01" },
  perubahan: { harian: 0, mingguan: 0, bulanan, triwulanan: 0, semesteran: 0, tahunan: 0 }, ...extra });

test("pilihPerhatian: tiga kenaikan bulanan terbesar, melewati yang kosong", () => {
  const hasil = pilihPerhatian([v("A", 1), v("B", null), v("C", 9), v("D", 5), v("E", 3)]);
  assert.deepEqual(hasil.map((x) => x.kode), ["C", "D", "E"]);
});

test("hitungBanding: enam periode, ambang datar 0,5", () => {
  const komoditas = [{ kode: "K", nama: "K", varian: ["A", "B"] }];
  const naik = hitungBanding([v("A", 2), v("B", 2)], komoditas);
  assert.equal(naik.length, 6);
  const bulanan = naik.find((x) => x.kunci === "bulanan");
  assert.equal(bulanan.arah, "naik");
  assert.equal(bulanan.label, "Naik");
  const datar = hitungBanding([v("A", 0.3), v("B", 0.3)], komoditas).find((x) => x.kunci === "bulanan");
  assert.equal(datar.arah, "datar");
  assert.equal(datar.label, "Stabil");
  const turun = hitungBanding([v("A", -3), v("B", -3)], komoditas).find((x) => x.kunci === "bulanan");
  assert.equal(turun.label, "Turun");
});

test("hitungBanding: semua kosong menjadi Belum ada data", () => {
  const kosong = { harian: null, mingguan: null, bulanan: null, triwulanan: null, semesteran: null, tahunan: null };
  const hasil = hitungBanding([{ kode: "A", perubahan: kosong }], [{ kode: "K", nama: "K", varian: ["A"] }]);
  assert.ok(hasil.every((x) => x.nilai === null && x.label === "Belum ada data"));
});

test("selisihBulanan: null bila harga pembanding atau harga sekarang kosong", () => {
  assert.equal(selisihBulanan(v("A", 1, { harga_sebulan_lalu: null })), null);
  assert.equal(selisihBulanan(v("A", 1, { harga_terakhir: null })), null);
  const s = selisihBulanan(v("A", 11.1));
  assert.equal(s.selisih, 10);
  assert.equal(s.lalu, 90);
});
