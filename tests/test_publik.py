"""Uji berkas publik.json: hanya kolom yang diizinkan, tanpa kolom dapur."""

import json

import pytest

from pipeline import firestore_sinkron, proses, publik

KUNCI_DAPUR = {"sinyal", "proyeksi", "proyeksi_h7", "baseline", "deviasi_persen", "model", "seleksi_pola", "sumber",
               "trust_cabai", "blank_spot", "ketepatan", "peran", "pembanding", "per_pasar", "anomali", "catatan", "n"}


@pytest.fixture(scope="module")
def keluaran_demo(tmp_path_factory):
    from pipeline import konfigurasi
    from tests.conftest import HARI_INI, salin_config

    akar = tmp_path_factory.mktemp("repo")
    salin_config(akar / "config")
    (akar / "data/masuk/harga").mkdir(parents=True)
    konf = konfigurasi.muat(akar, hari_ini=HARI_INI)
    keluaran = akar / "site/data"
    proses.jalankan(konf, keluaran, sinkron_github=False)
    return keluaran


def _kunci(obj):
    if isinstance(obj, dict):
        for k, v in obj.items():
            yield k
            yield from _kunci(v)
    elif isinstance(obj, list):
        for v in obj:
            yield from _kunci(v)


def test_publik_json_ada_dan_berisi_varian(keluaran_demo):
    p = json.loads((keluaran_demo / "publik.json").read_text(encoding="utf-8"))
    r = json.loads((keluaran_demo / "ringkasan.json").read_text(encoding="utf-8"))
    assert len(p["varian"]) == len(r["varian"]) == 21
    for v in p["varian"]:
        assert len(v["seri"]["harga"]) == len(v["seri"]["tanggal"]) <= 90
    assert p["tanggal_data_terakhir"] and "mode_demo" in p


def test_publik_tanpa_kolom_dapur(keluaran_demo):
    p = json.loads((keluaran_demo / "publik.json").read_text(encoding="utf-8"))
    assert KUNCI_DAPUR.isdisjoint(set(_kunci(p)))


def test_publik_masuk_daftar_terbuka():
    assert "publik.json" in firestore_sinkron.BERKAS_PUBLIK


def test_susun_publik_varian_tanpa_harga():
    ringkasan = {"varian": [{"kode": "X01", "nama": "X", "komoditas": "Xs", "kode_komoditas": "X", "satuan": "kg",
                             "harga_terakhir": None, "tanggal_terakhir": None, "harga_acuan": {}, "perubahan": {}}],
                 "hari_raya": {"berikutnya": None, "profil_top": []}, "inflasi_bps": None}
    master = {"komoditas": [{"kode": "X", "nama": "Xs", "varian": ["X01"]}], "varian": [{"kode": "X01", "nama": "X"}]}
    hasil = publik.susun_publik(ringkasan, master, {"pasar": []}, {}, {"dibuat": "t", "tanggal_data_terakhir": "2026-01-01", "mode_demo": False})
    assert hasil["varian"][0]["harga_sebulan_lalu"] is None
    assert hasil["varian"][0]["seri"] == {"tanggal": [], "harga": []}
