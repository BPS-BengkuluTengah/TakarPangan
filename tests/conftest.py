import copy
import json
import shutil
from datetime import date
from pathlib import Path

import pytest

from pipeline import konfigurasi

AKAR = Path(__file__).resolve().parent.parent
HARI_INI = date(2026, 9, 29)

# Semua isian yang bisa diubah admin dari situs (config/skema_pengaturan.json) dipatok ke nilai uji yang tetap.
# config/pengaturan.json ikut berubah setiap admin menyimpan pengaturan dari situs; tanpa patokan ini, satu
# perubahan pengaturan yang sah (misalnya hari pencatatan menjadi tujuh hari) membuat uji gagal dan
# menghentikan pembaruan dashboard. Uji di tests_js/pengaturan-inti.test.mjs memastikan berkas ini mencakup seluruh skema.
NILAI_UJI_PATH = Path(__file__).resolve().parent / "pengaturan_uji.json"


def _timpa(dasar: dict, timpaan: dict) -> dict:
    for kunci, nilai in timpaan.items():
        if isinstance(nilai, dict) and isinstance(dasar.get(kunci), dict):
            _timpa(dasar[kunci], nilai)
        else:
            dasar[kunci] = copy.deepcopy(nilai)
    return dasar


def patok_nilai_uji(d: dict) -> dict:
    """Timpa isian pengaturan yang bisa diubah admin dengan nilai uji tetap (mengubah dan mengembalikan d)."""
    return _timpa(d, json.loads(NILAI_UJI_PATH.read_text(encoding="utf-8")))


def pengaturan_uji() -> dict:
    """config/pengaturan.json dengan isian yang bisa diubah admin dipatok ke nilai uji."""
    return patok_nilai_uji(json.loads((AKAR / "config/pengaturan.json").read_text(encoding="utf-8")))


def salin_config(tujuan: Path) -> None:
    """Salin config/ ke folder uji dengan skenario Kabupaten Bengkulu Tengah (pasar PSR01 dan seterusnya)."""
    shutil.copytree(AKAR / "config", tujuan)
    p = tujuan / "pengaturan.json"
    d = patok_nilai_uji(json.loads(p.read_text(encoding="utf-8")))
    d["wilayah_target"] = "1709"
    # Model pohon (Gradient Boosting, Random Forest) diuji tersendiri di test_analisis.py; uji alur lengkap memakai Ridge saja
    # supaya cepat (hasil pemilihan model tetap diuji dengan aturan yang sama).
    d["analisis"]["model_pohon"] = False
    d["mode_demo"] = "otomatis"  # uji alur lengkap tanpa berkas harga memakai data contoh
    # Pengaturan yang bisa diubah admin dari situs dipatok ke nilai uji, supaya uji tidak ikut berubah saat admin mengubahnya.
    d["ai"]["harian_jumlah"] = 2
    # Provider order is user-configurable; pin the intended default so tests of fallback behavior stay deterministic.
    d["ai"]["urutan_otomatis"] = ["gemini", "groq", "cerebras", "openrouter", "mistral"]
    d["notifikasi"].update({"keparahan_minimal": "sedang", "jenis": ["anomali_harga", "proyeksi_naik", "risiko_hari_raya", "data_terlambat"]})
    d["tindak_lanjut"]["keparahan_minimal_issue"] = "tinggi"
    p.write_text(json.dumps(d, ensure_ascii=False, indent=2), encoding="utf-8")


@pytest.fixture
def akar_sementara(tmp_path: Path) -> Path:
    """Salinan config/ di folder sementara dengan folder data kosong."""
    salin_config(tmp_path / "config")
    for sub in ("masuk/harga", "masuk/konteks", "validasi", "tindak_lanjut", "sumber"):
        (tmp_path / "data" / sub).mkdir(parents=True)
    return tmp_path


@pytest.fixture
def konf(akar_sementara: Path):
    return konfigurasi.muat(akar_sementara, hari_ini=HARI_INI)


def tulis_csv(path: Path, teks: str) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(teks.strip() + "\n", encoding="utf-8")
    return path
