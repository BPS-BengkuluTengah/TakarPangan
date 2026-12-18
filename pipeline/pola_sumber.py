"""Pra-analisis pola fluktuasi & seleksi sumber dinamis lintas sumber (Sigahada, SP2KP, PIHPS).

Seluruh perhitungan bersifat point-in-time (hanya memakai observasi dengan tanggal <= asof) agar bebas
dari kebocoran data (zero data leakage). Bila data Sigahada (BD-SIGAHADA) tidak tersedia atau terblokir
Cloudflare, modul tetap berjalan mulus memakai SP2KP (BD-SP2KP) dan PIHPS (BD-PIHPS) dengan mencatat
status ketidaksediaan Sigahada secara eksplisit.
"""

from __future__ import annotations

from collections import defaultdict
from datetime import date, timedelta
from statistics import median

import numpy as np

SUMBER_POLA = ("BD-SP2KP", "BD-PIHPS", "BD-SIGAHADA")
JENDELA_POLA = (30, 60, 90)
AMBANG_SKOR_POLA = 15.0
MIN_PERUBAHAN_UNIK = 3


def hitung_metrik_jendela(harga_per_tanggal: dict[date, float], asof: date, jendela: int) -> dict:
    """Hitung metrik dinamika seri pada `jendela` observasi terakhir dengan tanggal <= asof."""
    urut = sorted((t, float(v)) for t, v in harga_per_tanggal.items() if t <= asof and v is not None and v > 0)
    if not urut:
        return {
            "jendela": jendela, "n_obs": 0, "rasio_hari_datar": None, "jumlah_perubahan_unik": 0,
            "volatilitas_rolling": None, "koefisien_variasi": None, "status_beku": True,
            "skor_informatif_pola": 0.0,
        }
    potong = urut[-jendela:]
    vals = np.array([v for _, v in potong], dtype=float)
    n = len(vals)
    if n < 2:
        return {
            "jendela": jendela, "n_obs": n, "rasio_hari_datar": 1.0, "jumlah_perubahan_unik": 0,
            "volatilitas_rolling": 0.0, "koefisien_variasi": 0.0, "status_beku": True,
            "skor_informatif_pola": 0.0,
        }
    diffs = np.diff(vals)
    datar = np.abs(diffs) < 1e-9
    rasio_datar = float(np.mean(datar))
    jumlah_ubah = int(np.sum(~datar))
    log_ret = np.diff(np.log(np.maximum(vals, 1.0)))
    vol = float(np.std(log_ret) * 100.0)
    rata = float(np.mean(vals))
    cv = float(np.std(vals) / rata * 100.0) if rata > 0 else 0.0
    status_beku = bool(rasio_datar >= 0.95 or jumlah_ubah < 2)

    # Skor gabungan (0..100): proporsi hari berubah (45%), jumlah perubahan unik (25%),
    # volatilitas log-return (15%), dan koefisien variasi (15%).
    komp_aktif = (1.0 - rasio_datar) * 45.0
    komp_ubah = min(jumlah_ubah / max(min(jendela * 0.25, 18.0), 1.0), 1.0) * 25.0
    komp_vol = min(vol / 3.0, 1.0) * 15.0
    komp_cv = min(cv / 5.0, 1.0) * 15.0
    skor = round(min(100.0, komp_aktif + komp_ubah + komp_vol + komp_cv), 2)
    return {
        "jendela": jendela,
        "n_obs": n,
        "tanggal_awal": potong[0][0].isoformat(),
        "tanggal_akhir": potong[-1][0].isoformat(),
        "rasio_hari_datar": round(rasio_datar, 4),
        "jumlah_perubahan_unik": jumlah_ubah,
        "volatilitas_rolling": round(vol, 3),
        "koefisien_variasi": round(cv, 3),
        "status_beku": status_beku,
        "skor_informatif_pola": skor,
    }


def analisis_pola_sumber(harga_per_tanggal: dict[date, float], asof: date,
                         jendela_list: tuple[int, ...] = JENDELA_POLA,
                         maks_umur_hari: int = 14) -> dict:
    """Evaluasi pola fluktuasi satu sumber pada multi-jendela (30, 60, 90 obs) secara point-in-time."""
    urut = sorted((t, float(v)) for t, v in harga_per_tanggal.items() if t <= asof and v is not None and v > 0)
    if not urut:
        return {
            "tersedia": False, "n_obs_total": 0, "umur_hari": None,
            "per_jendela": {}, "rasio_hari_datar": None, "jumlah_perubahan_unik": 0,
            "volatilitas_rolling": None, "koefisien_variasi": None,
            "status_beku": True, "skor_informatif_pola": 0.0, "lolos_pola": False,
        }
    umur = (asof - urut[-1][0]).days
    per_j = {str(j): hitung_metrik_jendela(harga_per_tanggal, asof, j) for j in jendela_list}
    # Ringkasan memakai bobot terkini: 50% jendela 90, 35% jendela 60, 15% jendela 30.
    j90 = per_j.get("90") or next(iter(per_j.values()))
    j60 = per_j.get("60") or j90
    j30 = per_j.get("30") or j60
    skor_gab = round(
        0.50 * j90["skor_informatif_pola"]
        + 0.35 * j60["skor_informatif_pola"]
        + 0.15 * j30["skor_informatif_pola"],
        2,
    )
    segar = umur <= maks_umur_hari
    # Status beku: bila jendela 60 DAN 90 sama-sama beku, atau data sudah kadaluarsa.
    beku = bool((j60["status_beku"] and j90["status_beku"]) or not segar)
    lolos = bool(
        segar
        and not beku
        and skor_gab >= AMBANG_SKOR_POLA
        and j90["jumlah_perubahan_unik"] >= MIN_PERUBAHAN_UNIK
    )
    return {
        "tersedia": True,
        "n_obs_total": len(urut),
        "tanggal_awal": urut[0][0].isoformat(),
        "tanggal_akhir": urut[-1][0].isoformat(),
        "umur_hari": umur,
        "segar": segar,
        "per_jendela": per_j,
        "rasio_hari_datar": j90["rasio_hari_datar"],
        "jumlah_perubahan_unik": j90["jumlah_perubahan_unik"],
        "volatilitas_rolling": j90["volatilitas_rolling"],
        "koefisien_variasi": j90["koefisien_variasi"],
        "status_beku": beku,
        "skor_informatif_pola": skor_gab,
        "lolos_pola": lolos,
    }


def bandingkan_dua_sumber(seri_a: dict[date, float], seri_b: dict[date, float], asof: date) -> dict:
    """Metrik keselarasan lintas sumber (overlap, bias level %, korelasi Δharga) secara point-in-time."""
    tgl = sorted(t for t in (set(seri_a) & set(seri_b)) if t <= asof and seri_a[t] > 0 and seri_b[t] > 0)
    if not tgl:
        return {"overlap_hari": 0, "bias_level_persen": None, "korelasi_delta_harga": None}
    va = np.array([seri_a[t] for t in tgl], dtype=float)
    vb = np.array([seri_b[t] for t in tgl], dtype=float)
    bias = round(float(np.median((vb / va - 1.0) * 100.0)), 2)
    kor = None
    if len(tgl) >= 5:
        da = np.diff(va)
        db = np.diff(vb)
        if float(np.std(da)) > 1e-9 and float(np.std(db)) > 1e-9:
            kor = round(float(np.corrcoef(da, db)[0, 1]), 3)
    return {
        "overlap_hari": len(tgl),
        "bias_level_persen": bias,
        "korelasi_delta_harga": kor,
    }


def kumpulkan_seri_per_sumber(observasi: list, kode_varian: str, target_wilayah: str,
                              cadangan_wilayah: str | None, asof: date,
                              sumber_kandidat: tuple[str, ...] = SUMBER_POLA) -> dict[str, tuple[str, dict[date, float]]]:
    """Kumpulkan deret median harian (tanggal <= asof) per kode_sumber dengan preferensi wilayah target."""
    grup: dict[tuple[str, str], dict[date, list[float]]] = defaultdict(lambda: defaultdict(list))
    for o in observasi:
        if (o.kode_varian == kode_varian and o.kode_sumber in sumber_kandidat
                and o.status in ("lolos", "divalidasi") and o.tanggal <= asof):
            grup[(o.kode_sumber, o.kode_wilayah)][o.tanggal].append(float(o.harga))

    hasil: dict[str, tuple[str, dict[date, float]]] = {}
    for ks in sumber_kandidat:
        wil_tersedia = [w for (s, w) in grup if s == ks]
        if not wil_tersedia:
            continue
        # Pilih wilayah target bila ada, lalu cadangan, lalu wilayah dengan observasi terbanyak (mis. 1771 untuk Sigahada)
        if target_wilayah in wil_tersedia:
            w_pilih = target_wilayah
        elif cadangan_wilayah and cadangan_wilayah in wil_tersedia:
            w_pilih = cadangan_wilayah
        else:
            w_pilih = max(wil_tersedia, key=lambda w: len(grup[(ks, w)]))
        hasil[ks] = (w_pilih, {t: float(median(v)) for t, v in grup[(ks, w_pilih)].items()})
    return hasil


def _skala_ke_level_lokal(seri_sumber: dict[date, float], seri_lokal: dict[date, float] | None,
                          asof: date, jendela_overlap: int = 90) -> tuple[dict[date, float], float]:
    """Skalakan seri dari wilayah lain ke level harga lokal memakai rasio median overlap (point-in-time)."""
    if not seri_lokal:
        return {t: v for t, v in seri_sumber.items() if t <= asof}, 1.0
    tgl_sama = sorted(t for t in (set(seri_sumber) & set(seri_lokal)) if t <= asof and seri_sumber[t] > 0 and seri_lokal[t] > 0)
    if len(tgl_sama) < 5:
        return {t: v for t, v in seri_sumber.items() if t <= asof}, 1.0
    potong = tgl_sama[-jendela_overlap:]
    rasio = float(np.median([seri_lokal[t] / seri_sumber[t] for t in potong]))
    return {t: round(v * rasio, 2) for t, v in seri_sumber.items() if t <= asof}, round(rasio, 4)


def _gabung_berbobot_indeks(sumber_aktif: list[str], seri_per_sumber: dict[str, dict[date, float]],
                            skor_per_sumber: dict[str, float], seri_lokal: dict[date, float] | None,
                            asof: date) -> tuple[dict[date, float], dict[str, float]]:
    """Gabungkan 2+ sumber yang aktif berfluktuasi via rata-rata berbobot yang telah disejajarkan ke level lokal."""
    bobot_mentah = {s: max(skor_per_sumber.get(s, 1.0), 1.0) for s in sumber_aktif}
    total_b = sum(bobot_mentah.values())
    bobot = {s: round(b / total_b, 4) for s, b in bobot_mentah.items()}

    terskala: dict[str, dict[date, float]] = {}
    for s in sumber_aktif:
        if seri_lokal is not None and seri_per_sumber[s] is seri_lokal:
            terskala[s] = {t: v for t, v in seri_per_sumber[s].items() if t <= asof}
        else:
            terskala[s], _ = _skala_ke_level_lokal(seri_per_sumber[s], seri_lokal, asof)

    semua_tgl = sorted({t for s in sumber_aktif for t in terskala[s] if t <= asof})
    gabungan: dict[date, float] = {}
    for t in semua_tgl:
        hadir = [(s, terskala[s][t]) for s in sumber_aktif if t in terskala[s]]
        if hadir:
            w_sum = sum(bobot[s] for s, _ in hadir)
            gabungan[t] = round(sum(bobot[s] * v for s, v in hadir) / w_sum, 2)
    return gabungan, bobot


def seleksi_sumber_pola(seri_per_sumber: dict[str, tuple[str, dict[date, float]]], asof: date,
                       target_wilayah: str = "1709",
                       prioritas_resmi: tuple[str, ...] = SUMBER_POLA,
                       maks_umur_hari: int = 14,
                       minimal_hari: int = 60) -> tuple[dict[date, float], dict]:
    """Seleksi sumber dinamis berbasis pola fluktuasi (point-in-time).

    Mengembalikan (deret_terpilih, metadata_audit_pola).
    """
    metrik_sumber: dict[str, dict] = {}
    harga_only: dict[str, dict[date, float]] = {}
    wilayah_map: dict[str, str] = {}

    for ks in prioritas_resmi:
        if ks in seri_per_sumber:
            wil, data = seri_per_sumber[ks]
            data_asof = {t: v for t, v in data.items() if t <= asof}
            wilayah_map[ks] = wil
            harga_only[ks] = data_asof
            m = analisis_pola_sumber(data_asof, asof, maks_umur_hari=maks_umur_hari)
            m["kode_wilayah"] = wil
            m["cukup_riwayat"] = m["n_obs_total"] >= minimal_hari
            m["lolos_pola"] = bool(m["lolos_pola"] and m["cukup_riwayat"])
            metrik_sumber[ks] = m
        else:
            metrik_sumber[ks] = {
                "tersedia": False, "kode_wilayah": None, "n_obs_total": 0, "cukup_riwayat": False,
                "umur_hari": None, "rasio_hari_datar": None, "jumlah_perubahan_unik": 0,
                "volatilitas_rolling": None, "koefisien_variasi": None,
                "status_beku": True, "skor_informatif_pola": 0.0, "lolos_pola": False,
            }

    # Perbandingan lintas sumber (pairwise)
    lintas: dict[str, dict] = {}
    hadir_keys = [k for k in prioritas_resmi if k in harga_only and harga_only[k]]
    for i, a in enumerate(hadir_keys):
        for b in hadir_keys[i + 1:]:
            lintas[f"{a}_vs_{b}"] = bandingkan_dua_sumber(harga_only[a], harga_only[b], asof)

    sigahada_ada = metrik_sumber.get("BD-SIGAHADA", {}).get("tersedia", False)
    status_sigahada = {
        "tersedia": sigahada_ada,
        "alasan": (
            "Data Sigahada tersedia dari berkas terstandar."
            if sigahada_ada
            else "Data Sigahada belum tersedia (berkas data/masuk/harga/sigahada_*.csv tidak ada / akses otomatis terblokir Cloudflare); analisis dijalankan memakai SP2KP & PIHPS."
        ),
    }

    # Seri jangkar lokal (wilayah target, biasanya SP2KP 1709) untuk penyesuaian level tanpa bias antar-wilayah
    seri_lokal = None
    for ks in prioritas_resmi:
        if ks in harga_only and wilayah_map.get(ks) == target_wilayah and len(harga_only[ks]) >= 15:
            seri_lokal = harga_only[ks]
            break

    lolos = [ks for ks in prioritas_resmi if metrik_sumber[ks]["lolos_pola"]]
    layak_riwayat = [ks for ks in prioritas_resmi if metrik_sumber[ks]["tersedia"] and metrik_sumber[ks]["cukup_riwayat"] and metrik_sumber[ks].get("segar")]
    if not layak_riwayat:
        layak_riwayat = [ks for ks in prioritas_resmi if metrik_sumber[ks]["tersedia"] and len(harga_only[ks]) > 0]

    bobot_gabungan: dict[str, float] = {}
    faktor_skala_lokal: float | None = None

    if len(lolos) >= 2:
        # 2+ sumber lolos ambang fluktuasi: gabung berbobot dengan penyesuaian level lokal
        skor_map = {ks: metrik_sumber[ks]["skor_informatif_pola"] for ks in lolos}
        deret_pilih, bobot_gabungan = _gabung_berbobot_indeks(lolos, harga_only, skor_map, seri_lokal, asof)
        sumber_utama = lolos[0]
        wil_terpilih = target_wilayah if seri_lokal is not None else wilayah_map[sumber_utama]
        status_rezim = "multi_sumber_berfluktuasi"
        alasan = (
            f"{len(lolos)} sumber lolos pola fluktuasi ({', '.join(lolos)}); "
            f"digabung berbobot berbasis skor informatif pola dan disejajarkan ke level harga lokal."
        )
    elif len(lolos) == 1:
        sumber_utama = lolos[0]
        if seri_lokal is not None and wilayah_map.get(sumber_utama) != target_wilayah:
            deret_pilih, faktor_skala_lokal = _skala_ke_level_lokal(harga_only[sumber_utama], seri_lokal, asof)
            wil_terpilih = target_wilayah
            alasan = (
                f"Hanya {sumber_utama} yang lolos pola fluktuasi (skor {metrik_sumber[sumber_utama]['skor_informatif_pola']}); "
                f"sumber lain datar/beku, sehingga dipakai {sumber_utama} yang disejajarkan ke level lokal (rasio {faktor_skala_lokal})."
            )
        else:
            deret_pilih = dict(harga_only[sumber_utama])
            wil_terpilih = wilayah_map[sumber_utama]
            alasan = (
                f"Hanya {sumber_utama} yang lolos pola fluktuasi (skor {metrik_sumber[sumber_utama]['skor_informatif_pola']}); "
                f"dipakai langsung sebagai sumber pemodelan."
            )
        status_rezim = "sumber_tunggal_berfluktuasi"
    else:
        # Seluruh sumber datar/stabil: tandai rezim_stabil dan pakai prioritas resmi tanpa memaksakan fluktuasi
        status_rezim = "rezim_stabil"
        if layak_riwayat:
            sumber_utama = layak_riwayat[0]
            deret_pilih = dict(harga_only[sumber_utama])
            wil_terpilih = wilayah_map[sumber_utama]
            alasan = (
                f"Seluruh sumber tersedia berpola datar/stabil (rezim_stabil); "
                f"tetap memakai urutan prioritas resmi ({sumber_utama}) tanpa memaksakan fluktuasi artifisial."
            )
        else:
            sumber_utama = None
            deret_pilih = {}
            wil_terpilih = None
            alasan = "Tidak ada sumber harga tersedia hingga tanggal penilaian."

    meta = {
        "tanggal_penilaian": asof.isoformat(),
        "status_rezim": status_rezim,
        "sumber_kandidat": list(prioritas_resmi),
        "sumber_lolos_pola": lolos,
        "sumber_terpilih": sumber_utama,
        "kode_wilayah_terpilih": wil_terpilih,
        "bobot_gabungan": bobot_gabungan or None,
        "faktor_skala_lokal": faktor_skala_lokal,
        "alasan": alasan,
        "metrik_sumber": metrik_sumber,
        "perbandingan_lintas_sumber": lintas,
        "status_sigahada": status_sigahada,
    }
    return deret_pilih, meta
