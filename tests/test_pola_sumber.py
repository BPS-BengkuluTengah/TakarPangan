"""Uji unit untuk seleksi sumber berbasis pola fluktuasi (Sigahada, SP2KP, PIHPS),
keamanan jalur berkas, dan konsistensi split adaptif point-in-time (zero data leakage)."""

from __future__ import annotations

from datetime import date, timedelta
from pathlib import Path
from types import SimpleNamespace as NS

import numpy as np

from pipeline import analisis, masukan, pola_sumber

ASOF = date(2026, 12, 14)


def _buat_seri_fluktuatif(n: int = 120, awal: float = 40000.0, amp: float = 4500.0, akhir: date = ASOF) -> dict[date, float]:
    out = {}
    for i in range(n):
        t = akhir - timedelta(days=n - 1 - i)
        # Pola berfluktuasi realistis dengan tren kecil & musiman
        val = awal + amp * np.sin(i / 5.0) + 20.0 * i
        out[t] = round(float(val), 2)
    return out


def _buat_seri_datar(n: int = 120, nilai: float = 15000.0, akhir: date = ASOF) -> dict[date, float]:
    return {akhir - timedelta(days=n - 1 - i): nilai for i in range(n)}


def test_seleksi_satu_sumber_aktif_dan_skala_level_lokal():
    sp2kp_datar = _buat_seri_datar(120, 14000.0)
    pihps_aktif = _buat_seri_fluktuatif(120, 17500.0, amp=1800.0)
    seri_map = {
        "BD-SP2KP": ("1709", sp2kp_datar),
        "BD-PIHPS": ("17", pihps_aktif),
    }
    deret, meta = pola_sumber.seleksi_sumber_pola(seri_map, ASOF, target_wilayah="1709")
    assert meta["status_rezim"] == "sumber_tunggal_berfluktuasi"
    assert meta["sumber_terpilih"] == "BD-PIHPS"
    assert meta["sumber_lolos_pola"] == ["BD-PIHPS"]
    assert meta["faktor_skala_lokal"] is not None
    # Level hasil skala harus dekat dengan level lokal SP2KP (~14.000), bukan level provinsi (~17.500)
    assert 12500.0 <= float(np.median(list(deret.values()))) <= 15500.0
    assert meta["status_sigahada"]["tersedia"] is False


def test_seleksi_dua_sumber_aktif_gabungan_berbobot():
    sp2kp_aktif = _buat_seri_fluktuatif(120, 60000.0, amp=6000.0)
    pihps_aktif = _buat_seri_fluktuatif(120, 72000.0, amp=7000.0)
    sigahada_aktif = _buat_seri_fluktuatif(120, 75000.0, amp=8000.0)
    seri_map = {
        "BD-SP2KP": ("1709", sp2kp_aktif),
        "BD-PIHPS": ("17", pihps_aktif),
        "BD-SIGAHADA": ("1771", sigahada_aktif),
    }
    deret, meta = pola_sumber.seleksi_sumber_pola(seri_map, ASOF, target_wilayah="1709")
    assert meta["status_rezim"] == "multi_sumber_berfluktuasi"
    assert set(meta["sumber_lolos_pola"]) == {"BD-SP2KP", "BD-PIHPS", "BD-SIGAHADA"}
    assert meta["bobot_gabungan"] is not None
    assert abs(sum(meta["bobot_gabungan"].values()) - 1.0) < 1e-3
    assert meta["status_sigahada"]["tersedia"] is True
    assert len(deret) == 120


def test_seleksi_semua_datar_rezim_stabil():
    seri_map = {
        "BD-SP2KP": ("1709", _buat_seri_datar(120, 18000.0)),
        "BD-PIHPS": ("17", _buat_seri_datar(120, 19000.0)),
    }
    deret, meta = pola_sumber.seleksi_sumber_pola(seri_map, ASOF, target_wilayah="1709")
    assert meta["status_rezim"] == "rezim_stabil"
    assert meta["sumber_terpilih"] == "BD-SP2KP"
    assert meta["sumber_lolos_pola"] == []
    assert set(deret.values()) == {18000.0}


def test_seleksi_sumber_tidak_tersedia_graceful_fallback():
    deret, meta = pola_sumber.seleksi_sumber_pola({}, ASOF, target_wilayah="1709")
    assert deret == {}
    assert meta["status_rezim"] == "rezim_stabil"
    assert meta["sumber_terpilih"] is None
    assert meta["status_sigahada"]["tersedia"] is False


def test_point_in_time_zero_data_leakage():
    sp2kp_base = _buat_seri_datar(120, 15000.0, akhir=ASOF)
    pihps_base = _buat_seri_fluktuatif(120, 17000.0, amp=1200.0, akhir=ASOF)
    # Tambahkan lonjakan besar di masa depan (setelah ASOF)
    sp2kp_masa_depan = dict(sp2kp_base)
    for k in range(1, 40):
        sp2kp_masa_depan[ASOF + timedelta(days=k)] = 15000.0 + k * 2500.0
    d1, m1 = pola_sumber.seleksi_sumber_pola({"BD-SP2KP": ("1709", sp2kp_base), "BD-PIHPS": ("17", pihps_base)}, ASOF)
    d2, m2 = pola_sumber.seleksi_sumber_pola({"BD-SP2KP": ("1709", sp2kp_masa_depan), "BD-PIHPS": ("17", pihps_base)}, ASOF)
    assert d1 == d2
    assert m1["status_rezim"] == m2["status_rezim"]
    assert m1["sumber_terpilih"] == m2["sumber_terpilih"]
    assert m1["metrik_sumber"]["BD-SP2KP"]["skor_informatif_pola"] == m2["metrik_sumber"]["BD-SP2KP"]["skor_informatif_pola"]


def test_split_adaptif_pendek_vs_panjang():
    a = {"jumlah_origin_backtest": 12, "jarak_origin_hari": 7, "minimal_hari_riwayat": 60}
    v = analisis.VALIDASI_BAWAAN
    hold_p, org_p, _, geser_p, p_ov_p, aud_p = analisis.hitung_split_adaptif(950, 680, 30, a, v, "volatil")
    hold_l, org_l, _, geser_l, p_ov_l, aud_l = analisis.hitung_split_adaptif(1800, 1320, 30, a, v, "volatil")
    assert aud_p["kategori_seri"] == "pendek_<800"
    assert aud_l["kategori_seri"] == "panjang_>=800"
    assert hold_p < hold_l == 90
    assert p_ov_p == 60 and p_ov_l is None
    assert geser_p == hold_p and geser_l == hold_l
    assert aud_p["rasio_latih_persen"] > 60.0


def test_masukan_sigahada_dan_kanonikalisasi_jalur(tmp_path, konf):
    harga_dir = tmp_path / "data" / "masuk" / "harga"
    harga_dir.mkdir(parents=True, exist_ok=True)
    csv_sig = harga_dir / "sigahada_2026.csv"
    csv_sig.write_text(
        "tanggal,kode_pasar,kode_varian,harga,satuan\n"
        "2026-09-20,PSR92,CRW02,78000,kg\n",
        encoding="utf-8",
    )
    assert masukan.daftar_berkas_sigahada(tmp_path / "data" / "masuk") == [csv_sig]
    assert masukan._jalur_aman(csv_sig, harga_dir) is True
    assert masukan._jalur_aman(tmp_path / "luar.csv", harga_dir) is False
    hasil = masukan.baca_semua(tmp_path / "data" / "masuk", konf, akar_relatif=tmp_path)
    assert len(hasil.observasi) == 1
    assert hasil.observasi[0].kode_sumber == "BD-SIGAHADA"
    assert hasil.observasi[0].harga == 78000.0


def test_model_dinamis_musiman_dan_opsi_a(konf):
    # Buat seri berfluktuasi 300 hari yang tidak datar
    n = 300
    tgl = [date(2026, 1, 1) + timedelta(days=i) for i in range(n)]
    nilai = np.array([50000.0 + 3000.0 * np.sin(i / 4.0) + 15.0 * i for i in range(n)], dtype=float)
    seri = analisis.SeriHarian(tgl, nilai)
    p = dict(konf.pengaturan)
    p["analisis"] = {**p["analisis"], "model_pohon": False}

    # Uji model_dinamis_musiman menghasilkan kurva dinamis (tidak datar)
    pred = analisis.model_dinamis_musiman(nilai, tgl[-1], 30, {"acara": [], "_seri": seri})
    assert len(pred) == 30 and float(np.std(pred)) > 1.0

    # Opsi A aktif pada seri berfluktuasi -> memilih model non-naif dengan kurva dinamis
    hv_fluk = analisis.analisis_varian(
        seri, "volatil", [], p,
        seleksi_pola={"status_rezim": "multi_sumber_berfluktuasi"},
    )
    assert hv_fluk.model_terpilih != "naif"
    assert float(np.std([x["prediksi"] for x in hv_fluk.proyeksi])) > 0.0

    # Pada rezim_stabil dengan harga tetap -> tetap memilih naif (tidak dipaksa dinamis)
    seri_datar = analisis.SeriHarian(tgl, np.full(n, 20000.0))
    hv_stab = analisis.analisis_varian(
        seri_datar, "pokok", [], p,
        seleksi_pola={"status_rezim": "rezim_stabil"},
    )
    assert hv_stab.model_terpilih == "naif"
    assert float(np.std([x["prediksi"] for x in hv_stab.proyeksi])) == 0.0
