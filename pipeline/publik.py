"""Berkas publik.json: ringkasan harga untuk halaman umum (pantau-pangan.html).

Disusun dari daftar kolom yang diizinkan (whitelist). Kolom dapur seperti sinyal, model, proyeksi, dan sumber tidak pernah
disalin, jadi berkas ini aman terbuka bagi siapa pun, termasuk pada mode Firebase.
"""

from __future__ import annotations

import json
from pathlib import Path

HARI_SERI = 90
PERIODE = ("harian", "mingguan", "bulanan", "triwulanan", "semesteran", "tahunan")


def _sebulan_lalu(v: dict) -> dict | None:
    a = (v.get("harga_acuan") or {}).get("bulanan")
    if not a or a.get("harga") is None:
        return None
    return {"harga": a["harga"], "tanggal": a.get("tanggal")}


def _seri(s: dict | None) -> dict:
    if not s:
        return {"tanggal": [], "harga": []}
    return {"tanggal": list(s.get("tanggal", []))[-HARI_SERI:], "harga": list(s.get("aktual", []))[-HARI_SERI:]}


def susun_publik(ringkasan: dict, master: dict, pasar: dict, seri: dict[str, dict], meta: dict) -> dict:
    """Menyusun isi publik.json. Murni: tidak membaca atau menulis berkas."""
    varian = []
    for v in ringkasan.get("varian", []):
        perubahan = v.get("perubahan") or {}
        varian.append({
            "kode": v["kode"], "nama": v["nama"], "komoditas": v.get("komoditas"), "satuan": v.get("satuan"),
            "harga_terakhir": v.get("harga_terakhir"), "tanggal_terakhir": v.get("tanggal_terakhir"),
            "harga_sebulan_lalu": _sebulan_lalu(v),
            "perubahan": {k: perubahan.get(k) for k in PERIODE},
            "seri": _seri(seri.get(v["kode"])),
        })
    hr = ringkasan.get("hari_raya") or {}
    b = hr.get("berikutnya")
    return {
        "dibuat": meta.get("dibuat"), "tanggal_data_terakhir": meta.get("tanggal_data_terakhir"), "mode_demo": bool(meta.get("mode_demo")),
        "komoditas": [{"kode": k["kode"], "nama": k["nama"], "varian": list(k["varian"])} for k in master.get("komoditas", [])],
        "varian": varian,
        "pasar": [{
            "kode": p["kode"], "nama": p["nama"], "wilayah": p.get("wilayah"), "lat": p.get("lat"), "lon": p.get("lon"),
            "terkini": [{"kode_varian": t["kode_varian"], "harga": t["harga"], "tanggal": t["tanggal"]} for t in p.get("terkini", [])],
        } for p in pasar.get("pasar", [])],
        "hari_raya": {
            "berikutnya": {k: b.get(k) for k in ("nama", "tanggal", "status", "hari_menuju")} if b else None,
            "profil_top": [{"nama": p["nama"], "kenaikan_puncak_persen": p["kenaikan_puncak_persen"]} for p in hr.get("profil_top", [])],
        },
        "inflasi_bps": ringkasan.get("inflasi_bps"),
    }


def tulis_publik(keluaran: Path) -> Path:
    """Membaca berkas hasil pipeline di `keluaran` lalu menulis publik.json di folder yang sama."""
    def baca(nama: str) -> dict:
        return json.loads((keluaran / nama).read_text(encoding="utf-8"))

    seri = {p.stem: json.loads(p.read_text(encoding="utf-8")) for p in (keluaran / "seri").glob("*.json")}
    isi = susun_publik(baca("ringkasan.json"), baca("master.json"), baca("pasar.json"), seri, baca("meta.json"))
    tujuan = keluaran / "publik.json"
    tujuan.write_text(json.dumps(isi, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    return tujuan
