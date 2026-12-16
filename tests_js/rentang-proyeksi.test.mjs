import test from 'node:test';
import assert from 'node:assert/strict';
import { selRentang, hargaHariIni } from '../site/assets/rentang-proyeksi.js';
test('setiap horizon menampilkan prediksi dan kedua batas, termasuk rentang nol', () => {
  for (const p of [{prediksi:12000,bawah:11000,atas:14000},{prediksi:12000,bawah:12000,atas:12000}]) {
    assert.match(selRentang(p), /12\.000/);
    assert.match(selRentang(p), /sampai/);
  }
  assert.match(selRentang(null), /Belum tersedia/);
  assert.match(selRentang({prediksi:NaN,bawah:0,atas:1}), /Belum tersedia/);
});
test('hari ini memakai tanggal kalender dan tidak menyebut observasi sebagai prediksi', () => {
  const v = {tanggal_aktual:'2026-11-11',harga_aktual:12000};
  assert.equal(hargaHariIni(v,'2026-11-11','2026-11-11',()=>null).tercatat,true);
  const p = {prediksi:12500,bawah:11000,atas:14000};
  assert.deepEqual(hargaHariIni(v,'2026-11-12','2026-11-11',(_,h)=> h===1?p:null),p);
  assert.equal(hargaHariIni(v,'2026-12-31','2026-11-11',()=>null),null);
});
test('varian yang belum dicatat hari ini memakai harga terakhir, bukan kosong', () => {
  // Data terbaru semua varian 16 Des (asal proyeksi), varian ini terakhir dicatat 15 Des: proyeksi baru mulai 17 Des.
  const v = {tanggal_aktual:'2026-12-15',harga_aktual:33000};
  const kini = hargaHariIni(v,'2026-12-16','2026-12-16',()=>null);
  assert.deepEqual(kini,{prediksi:33000,bawah:33000,atas:33000,terakhir:true,tanggal:'2026-12-15'});
  // proyeksi tetap diutamakan bila hari ini sudah masuk jangkauannya
  const p = {prediksi:34000,bawah:32000,atas:36000};
  assert.deepEqual(hargaHariIni(v,'2026-12-17','2026-12-16',(_,h)=> h===1?p:null),p);
  // harga terakhir yang terlalu lama tidak dipakai sebagai harga hari ini
  assert.equal(hargaHariIni({tanggal_aktual:'2026-12-01',harga_aktual:33000},'2026-12-16','2026-12-16',()=>null),null);
  assert.equal(hargaHariIni({tanggal_aktual:null,harga_aktual:null},'2026-12-16','2026-12-16',()=>null),null);
});
