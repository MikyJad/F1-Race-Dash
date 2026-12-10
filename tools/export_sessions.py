#!/usr/bin/env python3
"""
Analisis sesi akhir pekan: latihan bebas (FP1-FP3) dan kualifikasi.

Hanya memakai library standar Python. File mentah diunduh (sekali) dari github.com/TracingInsights/<tahun>
ke storage/app/f1-raw/<Grand Prix>/<sesi>, sama seperti export_timing.py.

Pemakaian:
  py tools/export_sessions.py "Qatar Grand Prix" storage/app/f1/qatar-2026-sesi.json

Isi analisis:
  FP  : jenis tiap run (long run / simulasi kualifikasi / run pendek), pace tiap run, performa per jenis
        simulasi dan per compound, perbandingan dengan sesi sebelumnya, prediksi kualifikasi dan balapan.
  Kual: hasil Q1-Q3, kualitas one shot (lap terbaik vs lap ideal), sektor, analisis per tikungan dari
        telemetri lap terbaik tiap mobil (kelebihan/kelemahan relatif), prediksi pemenang balapan.
Semua angka sebuah sesi hanya memakai data sampai sesi itu.
"""
import argparse
import json
import math
import os
import random
import statistics
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from export_timing import fetch, num, interp  # noqa: E402

SESSIONS = [  # kunci URL, folder sumber, label pendek, nama lengkap
    ("fp1", "Practice 1", "FP1", "Latihan bebas 1"),
    ("fp2", "Practice 2", "FP2", "Latihan bebas 2"),
    ("fp3", "Practice 3", "FP3", "Latihan bebas 3"),
    ("kualifikasi", "Qualifying", "Kualifikasi", "Kualifikasi"),
]
DRY = ("SOFT", "MEDIUM", "HARD")
PUSH = 1.10          # lap <= 110% lap tercepat sesi = lap dengan usaha penuh (bukan cool-down)
FUEL = -0.06         # dtk/lap, pengaruh bahan bakar yang terbakar (dipakai untuk memperkirakan degradasi)
# selisih pace antar compound kalau datanya kurang (detik, relatif ke Medium)
PRIOR_ONESHOT = {"SOFT": -0.45, "MEDIUM": 0.0, "HARD": 0.45}
PRIOR_LONGRUN = {"SOFT": -0.25, "MEDIUM": 0.0, "HARD": 0.30}
BULAN = ["Jan", "Feb", "Mar", "Apr", "Mei", "Jun", "Jul", "Agu", "Sep", "Okt", "Nov", "Des"]


def log(*a):
    print(*a, file=sys.stderr, flush=True)


def green(r):
    """Lap di bawah bendera hijau sepanjang lap."""
    return bool(r["status"]) and set(r["status"]) <= {"1"}


def valid(r):
    return r["time"] is not None and not r["pin"] and not r["pout"] and not r["deleted"] and green(r)


def median(xs):
    return statistics.median(xs) if xs else None


def slope(xs, ys):
    """Kemiringan regresi linear y terhadap x."""
    n = len(xs)
    if n < 3:
        return None
    mx, my = sum(xs) / n, sum(ys) / n
    sxx = sum((x - mx) ** 2 for x in xs)
    return sum((x - mx) * (y - my) for x, y in zip(xs, ys)) / sxx if sxx else None


def r3(v):
    return None if v is None else round(v, 3)


# ---------------------------------------------------------------- data mentah
def load_session(get):
    """Lap tiap pembalap dalam satu sesi + info pembalap + info sesi."""
    drivers = get("drivers.json")["drivers"]
    info = get("session_info.json")
    laps, who = {}, {}
    for d in drivers:
        code = d["driver"]
        try:
            lt = get(code + "/laptimes.json")
        except Exception as e:  # pembalap tanpa data
            log("  lewati", code, e)
            continue
        n = len(lt.get("lap") or [])
        if not n:
            continue
        col = lambda k: lt.get(k) or [None] * n
        rows = []
        for i in range(n):
            if col("ff1G")[i] and num(col("time")[i]) is None:
                continue
            comp = col("compound")[i]
            rows.append({
                "lap": int(lt["lap"][i]), "time": num(col("time")[i]),
                "s1": num(col("s1")[i]), "s2": num(col("s2")[i]), "s3": num(col("s3")[i]),
                "compound": comp if comp not in (None, "None", "") else "UNKNOWN",
                "life": num(col("life")[i]), "stint": int(num(col("stint")[i]) or 0),
                "pin": num(col("pin")[i]) is not None, "pout": num(col("pout")[i]) is not None,
                "status": str(col("status")[i] or ""), "deleted": bool(col("del")[i]),
                "fresh": col("fresh")[i] in (True, "True", "true", 1),
                "vst": num(col("vst")[i]), "ttemp": num(col("wTT")[i]), "atemp": num(col("wAT")[i]),
                "qs": col("qs")[i] if col("qs")[i] not in (None, "None", "") else None,
            })
        laps[code] = rows
        who[code] = {"code": code, "name": (d.get("fn", "") + " " + d.get("ln", "")).strip() or code,
                     "team": d.get("team", ""), "color": "#" + (d.get("tc") or "888888").lstrip("#")}
    si = info.get("session_info") or {}
    return laps, who, si


def local_time(si):
    """'27 Nov, 20:00' dan jam mulai (waktu setempat; StartDate sudah waktu lokal)."""
    s = si.get("StartDate") or ""
    try:
        y, m, d = int(s[0:4]), int(s[5:7]), int(s[8:10])
        hh, mm = int(s[11:13]), int(s[14:16])
    except ValueError:
        return "", None
    return "{} {}, {:02d}:{:02d}".format(d, BULAN[m - 1], hh, mm), hh + mm / 60


# ---------------------------------------------------------------- run / stint
def runs_of(rows, best_session):
    """Bagi lap seorang pembalap menjadi run (per stint) dan tentukan jenisnya."""
    out = []
    dbest = min((r["time"] for r in rows if valid(r)), default=None)
    by = {}
    for r in rows:
        by.setdefault(r["stint"], []).append(r)
    for stint, rs in sorted(by.items()):
        body = [r for r in rs if not r["pin"] and not r["pout"] and r["time"] is not None]
        push = [r for r in body if valid(r) and r["time"] <= PUSH * best_session]
        if not push:
            continue
        comp = push[0]["compound"]
        life0 = int(rs[0]["life"] or 1)
        best = min(r["time"] for r in push)
        kind = "short"
        used = push
        if len(push) >= 6 and len(push) >= 0.6 * len(body):
            med = median([r["time"] for r in push])
            used = [r for r in push if abs(r["time"] - med) <= 1.5]   # buang lap terganggu lalu lintas / lap push terpisah
            if len(used) >= 6:
                kind = "long"
        if kind != "long" and len(push) <= 3 and dbest and (best <= 1.008 * dbest or (comp == "SOFT" and rs[0]["fresh"] and best <= 1.015 * dbest)):
            kind = "quali"   # one shot: sedikit lap cepat, mendekati lap terbaik pembalap
        run = {"stint": stint, "kind": kind, "compound": comp, "fresh": bool(rs[0]["fresh"]),
               "life0": life0, "laps": len(used), "from": push[0]["lap"], "to": push[-1]["lap"],
               "best": r3(best)}
        if kind == "long":
            ts = [r["time"] for r in used]
            run.update(median=r3(median(ts)), times=[r3(t) for t in ts],
                       ages=[int(r["life"] or 0) for r in used])
            sl = slope([r["life"] or 0 for r in used], ts)
            run["trend"] = r3(sl)
            run["deg"] = r3(sl - FUEL) if sl is not None else None
        else:
            b = min(push, key=lambda r: r["time"])
            run.update(s1=r3(b["s1"]), s2=r3(b["s2"]), s3=r3(b["s3"]), vst=b["vst"], lap=b["lap"])
        out.append(run)
    return out


def compound_offsets(values, prior):
    """Selisih pace antar compound (relatif ke Medium) dari median lapangan; prior kalau datanya < 3."""
    med = {c: median(v) for c, v in values.items() if len(v) >= 3}
    off = {}
    if "MEDIUM" in med:
        for c in DRY:
            off[c] = med[c] - med["MEDIUM"] if c in med else prior[c]
    else:
        off = dict(prior)
    off["MEDIUM"] = 0.0
    return off


# ---------------------------------------------------------------- analisis FP
def analyse_practice(laps, who):
    best_session = min((r["time"] for rows in laps.values() for r in rows if valid(r)), default=None)
    if best_session is None:
        return None
    runs = {c: runs_of(rows, best_session) for c, rows in laps.items()}

    # klasemen sesi: lap terbaik tiap pembalap
    cls = []
    for c, rows in laps.items():
        v = [r for r in rows if valid(r)]
        if not v:
            continue
        b = min(v, key=lambda r: r["time"])
        cls.append(dict(who[c], best=r3(b["time"]), compound=b["compound"], best_lap=b["lap"],
                        laps=sum(1 for r in rows if r["time"] is not None)))
    cls.sort(key=lambda x: x["best"])
    for i, x in enumerate(cls):
        x["pos"], x["gap"] = i + 1, r3(x["best"] - cls[0]["best"])

    # one shot per compound (dari run simulasi kualifikasi atau lap terbaik run pendek)
    os_vals = {c: [] for c in DRY}
    oneshot = {}
    for c, rs in runs.items():
        for run in rs:
            if run["kind"] in ("quali", "short") and run["compound"] in DRY:
                cur = oneshot.setdefault(c, {}).get(run["compound"])
                if cur is None or run["best"] < cur["best"]:
                    oneshot[c][run["compound"]] = run
    for c, by in oneshot.items():
        for comp, run in by.items():
            os_vals[comp].append(run["best"])
    # selisih Soft-Medium dari pembalap yang mencatat keduanya; sisanya prior
    pairs = {comp: [by[comp]["best"] - by["MEDIUM"]["best"] for by in oneshot.values() if comp in by and "MEDIUM" in by]
             for comp in ("SOFT", "HARD")}
    os_off = {"MEDIUM": 0.0}
    for comp in ("SOFT", "HARD"):
        os_off[comp] = median(pairs[comp]) if len(pairs[comp]) >= 3 else PRIOR_ONESHOT[comp]

    oneshot_by_comp = {}
    for comp in DRY:
        rows = [dict(who[c], best=by[comp]["best"], s1=by[comp]["s1"], s2=by[comp]["s2"], s3=by[comp]["s3"],
                     vst=by[comp]["vst"], fresh=by[comp]["fresh"], life0=by[comp]["life0"])
                for c, by in oneshot.items() if comp in by]
        rows.sort(key=lambda x: x["best"])
        for x in rows:
            x["gap"] = r3(x["best"] - rows[0]["best"])
        if rows:
            oneshot_by_comp[comp] = rows

    # long run per compound
    lr_vals = {c: [] for c in DRY}
    longest = {}
    for c, rs in runs.items():
        for run in rs:
            if run["kind"] != "long" or run["compound"] not in DRY:
                continue
            lr_vals[run["compound"]].append(run["median"])
            cur = longest.get(c)
            if cur is None or run["laps"] > cur["laps"] or (run["laps"] == cur["laps"] and run["median"] < cur["median"]):
                longest[c] = run
    lr_off = compound_offsets(lr_vals, PRIOR_LONGRUN)
    longrun_by_comp = {}
    for comp in DRY:
        rows = [dict(who[c], median=run["median"], laps=run["laps"], deg=run["deg"], life0=run["life0"],
                     fresh=run["fresh"])
                for c, rs in runs.items() for run in rs if run["kind"] == "long" and run["compound"] == comp]
        rows.sort(key=lambda x: x["median"])
        for x in rows:
            x["gap"] = r3(x["median"] - rows[0]["median"])
        if rows:
            longrun_by_comp[comp] = rows

    # pace ternormalisasi (detik, setara Medium) per pembalap, lalu per tim
    os_norm = {c: min(by[comp]["best"] - os_off[comp] for comp in by) for c, by in oneshot.items()}
    lr_norm = {c: run["median"] - lr_off[run["compound"]] for c, run in longest.items()}
    teams = {}
    for c in laps:
        t = who[c]["team"]
        teams.setdefault(t, {"team": t, "color": who[c]["color"], "drivers": []})["drivers"].append(c)
    team_rows = []
    for t, d in teams.items():
        o = [os_norm[c] for c in d["drivers"] if c in os_norm]
        lr = [lr_norm[c] for c in d["drivers"] if c in lr_norm]
        team_rows.append({"team": t, "color": d["color"], "drivers": d["drivers"],
                          "oneshot": min(o) if o else None, "longrun": statistics.mean(lr) if lr else None})
    for k in ("oneshot", "longrun"):
        have = sorted((x for x in team_rows if x[k] is not None), key=lambda x: x[k])
        for i, x in enumerate(have):
            x[k + "_rank"], x[k + "_gap"] = i + 1, r3(x[k] - have[0][k])
    team_rows.sort(key=lambda x: (x.get("oneshot_rank") or 99))

    # daftar run untuk tabel + grafik long run
    run_rows = []
    for c, rs in runs.items():
        for run in rs:
            run_rows.append(dict(who[c], **{k: v for k, v in run.items() if k not in ("times", "ages")}))
    run_rows.sort(key=lambda x: (x["code"], x["from"]))
    temps = [r["ttemp"] for rows in laps.values() for r in rows if r["ttemp"]]
    airs = [r["atemp"] for rows in laps.values() for r in rows if r["atemp"]]
    return {
        "best": r3(best_session),
        "classification": cls,
        "runs": run_rows,
        "longruns": {c: dict(who[c], **run) for c, run in longest.items()},
        "oneshot_by_compound": oneshot_by_comp,
        "longrun_by_compound": longrun_by_comp,
        "offsets": {"oneshot": {k: r3(v) for k, v in os_off.items()}, "longrun": {k: r3(v) for k, v in lr_off.items()}},
        "teams": team_rows,
        "driver_pace": {c: {"oneshot": r3(os_norm.get(c)), "longrun": r3(lr_norm.get(c))} for c in laps},
        "track_temp": [round(min(temps), 1), round(max(temps), 1)] if temps else None,
        "air_temp": round(statistics.mean(airs), 1) if airs else None,
        "counts": {k: sum(1 for x in run_rows if x["kind"] == k) for k in ("long", "quali", "short")},
    }


def longrun_chart(longruns, w=760, h=300, pad=(46, 14, 40, 30)):
    """Grafik waktu lap tiap long run (sumbu x = lap ke-n dalam run). Koordinat dihitung di sini."""
    runs = sorted(longruns.values(), key=lambda r: r["median"])
    if not runs:
        return None
    allt = [t for r in runs for t in r["times"]]
    lo, hi = min(allt), max(allt)
    lo, hi = math.floor(lo * 2) / 2, math.ceil(hi * 2) / 2
    if hi - lo < 1:
        hi = lo + 1
    n = max(len(r["times"]) for r in runs)
    L, T, R, B = pad
    X = lambda i: L + (w - L - R) * (i / max(1, n - 1))
    Y = lambda t: T + (h - T - B) * (t - lo) / (hi - lo)
    seen, lines = set(), []
    for i, r in enumerate(runs):
        lines.append({"code": r["code"], "team": r["team"], "color": r["color"], "dash": r["team"] in seen,
                      "top": i < 6, "compound": r["compound"],
                      "points": " ".join("{:.1f},{:.1f}".format(X(j), Y(t)) for j, t in enumerate(r["times"])),
                      "end": [round(X(len(r["times"]) - 1), 1), round(Y(r["times"][-1]), 1)]})
        lines[-1]["label_y"] = lines[-1]["end"][1]
        seen.add(r["team"])
    # label di ujung garis: geser supaya tidak bertumpuk (jarak minimal 12 px, urut dari atas)
    labs = sorted((ln for ln in lines if ln["top"]), key=lambda ln: ln["end"][1])
    for k in range(1, len(labs)):
        if labs[k]["end"][1] - labs[k - 1]["label_y"] < 12:
            labs[k]["label_y"] = labs[k - 1]["label_y"] + 12
        else:
            labs[k]["label_y"] = labs[k]["end"][1]
    step = 0.5 if hi - lo <= 4 else 1.0
    yt, v = [], lo
    while v <= hi + 1e-9:
        yt.append({"y": round(Y(v), 1), "t": round(v, 2)})
        v += step
    xt = [{"x": round(X(j), 1), "n": j + 1} for j in range(0, n, max(1, n // 8))]
    return {"w": w, "h": h, "left": L, "right": w - R, "top": T, "bottom": h - B, "yticks": yt, "xticks": xt,
            "lines": lines[::-1]}   # yang tercepat digambar terakhir (di atas)


# ---------------------------------------------------------------- kualifikasi
def quali_results(laps, who):
    """Klasifikasi Q1-Q3 dari lap valid tiap segmen (tanpa penalti grid)."""
    seg_best = {}
    for c, rows in laps.items():
        for r in rows:
            if valid(r) and r["qs"] in ("Q1", "Q2", "Q3"):
                cur = seg_best.setdefault(c, {}).get(r["qs"])
                if cur is None or r["time"] < cur["time"]:
                    seg_best[c][r["qs"]] = r
    reached = {c: max((int(q[1]) for q in by), default=1) for c, by in seg_best.items()}
    for c, rows in laps.items():   # ikut segmen tapi tanpa lap valid
        for r in rows:
            if r["qs"] in ("Q1", "Q2", "Q3"):
                reached[c] = max(reached.get(c, 1), int(r["qs"][1]))
    order = sorted(reached, key=lambda c: (-reached[c], (seg_best.get(c, {}).get("Q" + str(reached[c])) or {}).get("time") or 999))
    res = []
    for i, c in enumerate(order):
        by = seg_best.get(c, {})
        best = min((r for r in by.values()), key=lambda r: r["time"], default=None)
        res.append(dict(who[c], pos=i + 1, q1=r3(by.get("Q1", {}).get("time")), q2=r3(by.get("Q2", {}).get("time")),
                        q3=r3(by.get("Q3", {}).get("time")), best=r3(best["time"]) if best else None,
                        best_lap=best["lap"] if best else None, out="Q" + str(reached[c]) if reached[c] < 3 else None,
                        s1=r3(best["s1"]) if best else None, s2=r3(best["s2"]) if best else None,
                        s3=r3(best["s3"]) if best else None, vst=best["vst"] if best else None,
                        compound=best["compound"] if best else None))
    pole = res[0]["best"] if res and res[0]["best"] else None
    for x in res:
        x["gap"] = r3(x["best"] - pole) if x["best"] and pole else None
    # lap ideal = gabungan sektor terbaik pembalap itu di seluruh kualifikasi
    for x in res:
        rows = [r for r in laps[x["code"]] if not r["pin"] and not r["pout"] and not r["deleted"] and green(r)]
        bs = [min((r[k] for r in rows if r[k]), default=None) for k in ("s1", "s2", "s3")]
        x["ideal"] = r3(sum(bs)) if all(bs) else None
        x["left"] = r3(x["best"] - x["ideal"]) if x["best"] and x["ideal"] else None
        x["bs"] = [r3(v) for v in bs]
    # batas lolos tiap segmen
    cut = {}
    for q, n in (("Q1", 15), ("Q2", 10)):
        times = sorted(x[q.lower()] for x in res if x[q.lower()])
        if len(times) > n:
            cut[q] = {"in": r3(times[n - 1]), "out": r3(times[n])}
    return res, cut


def corner_groups(corners, gap=100):
    """Kelompok tikungan (indeks) yang berjarak < gap meter: chicane/kompleks dihitung satu segmen."""
    cd = list(corners["Distance"])
    groups = [[0]]
    for i in range(1, len(cd)):
        if cd[i] - cd[groups[-1][-1]] < gap:
            groups[-1].append(i)
        else:
            groups.append([i])
    return groups


def corner_analysis(res, laps, get, corners, groups=None):
    """Waktu per tikungan dari telemetri lap terbaik tiap mobil, lalu kelebihan/kelemahan per tim.

    `res` = daftar pembalap urut lap terbaik, tiap item punya code, name, team, color, best_lap.
    """
    tel, xy = {}, {}
    for x in res:
        if not x["best_lap"]:
            continue
        try:
            t = get("{}/{}_tel.json".format(x["code"], x["best_lap"]))
        except Exception as e:
            log("  telemetri", x["code"], "gagal:", e)
            continue
        t = t.get("tel", t)
        d, tm, sp = t.get("distance") or [], t.get("time") or [], t.get("speed") or []
        pts = [(num(a), num(b), num(c)) for a, b, c in zip(d, tm, sp)]
        pts = [p for p in pts if None not in p]
        pts.sort()
        if len(pts) < 100:
            continue
        tel[x["code"]] = pts
        xs, ys = t.get("x") or [], t.get("y") or []
        xy[x["code"]] = sorted((num(a), num(b), num(c)) for a, b, c in zip(d, xs, ys) if None not in (num(a), num(b), num(c)))
    if len(tel) < 5:
        return None
    pole = next(x["code"] for x in res if x["code"] in tel)
    Lref = tel[pole][-1][0]
    labels = ["T" + str(l or n) for l, n in zip(corners.get("CornerLabel") or corners["CornerNumber"], corners["CornerNumber"])]
    cd = list(corners["Distance"])
    nc = len(cd)
    # Segmen: tiap tikungan = zona pengereman sampai keluar tikungan (maks. 250 m sebelum dan 200 m sesudah
    # titik tikungan, dibatasi titik tengah antar tikungan). Sisa di antaranya = lintasan lurus. Lurus
    # start/finish (sesudah tikungan terakhir + sebelum tikungan pertama) dihitung satu segmen.
    # Tikungan yang berjarak < 100 m (chicane, kompleks seperti T6-T7 Abu Dhabi) digabung jadi satu segmen:
    # batas di antaranya akan jatuh di titik paling lambat, sehingga beda garis balap beberapa meter saja
    # sudah memindahkan banyak waktu dari satu segmen ke segmen lain.
    # Pengelompokan diambil dari satu sesi acuan (kualifikasi) supaya sama di semua sesi GP ini;
    # jarak di corners.json sedikit berbeda antar sesi.
    if not groups or sum(len(g) for g in groups) != nc:
        groups = corner_groups(corners)
    glabel = [labels[g[0]] if len(g) == 1 else labels[g[0]] + "–" + labels[g[-1]][1:] for g in groups]
    ng = len(groups)
    segs, pos = [], 0.0
    for gi, g in enumerate(groups):
        c0, c1 = cd[g[0]], cd[g[-1]]
        lo = max(c0 - 250, (cd[groups[gi - 1][-1]] + c0) / 2 if gi else 0.0)
        hi = min(c1 + 200, (c1 + cd[groups[gi + 1][0]]) / 2 if gi < ng - 1 else Lref)
        if lo - pos > 150:
            segs.append({"label": None, "kind": "lurus", "ranges": [(pos, lo)], "after": gi - 1, "before": gi})
        else:
            lo = pos
        segs.append({"label": glabel[gi], "kind": None, "ranges": [(lo, hi)], "corners": g})
        pos = hi
    if Lref - pos > 150:
        if segs[0]["kind"] == "lurus" and segs[0]["after"] == -1:
            segs[0]["ranges"].insert(0, (pos, Lref))
            segs[0]["after"] = ng - 1
        else:
            segs.append({"label": None, "kind": "lurus", "ranges": [(pos, Lref)], "after": ng - 1, "before": 0})
    else:
        segs[-1]["ranges"][-1] = (segs[-1]["ranges"][-1][0], Lref)
    for s in segs:
        if s["kind"] == "lurus":
            s["label"] = "Lurus utama" if s["before"] == 0 else "Lurus {}–{}".format(labels[groups[s["after"]][-1]], labels[groups[s["before"]][0]])

    # Garis acuan = posisi x,y lap pole. Jarak tiap mobil diselaraskan dengan memproyeksikan posisinya ke garis
    # itu: jarak mentah telemetri tiap mobil bisa bergeser puluhan meter di tengah lap, dan di tikungan lambat
    # pergeseran 20 m saja sudah bernilai lebih dari 1 dtk.
    good = lambda c: len(xy.get(c, [])) >= 0.9 * len(tel.get(c, [])) > 100
    ref_pts = None
    if good(pole):
        kr = Lref / xy[pole][-1][0]
        ref_pts = [(d * kr, x, y) for d, x, y in xy[pole]]

    def project(c):
        """[(jarak acuan, waktu, kecepatan)] dari proyeksi posisi; None kalau posisinya tidak lengkap."""
        if ref_pts is None or not good(c):
            return None
        pos = {}
        for d, x, y in xy[c]:
            pos[d] = (x, y)
        n, j, last, out = len(ref_pts), 0, 0.0, []
        kc = Lref / tel[c][-1][0]
        prev_d = None
        for d, t, sp in tel[c]:
            if d not in pos:
                continue
            x, y = pos[d]
            # perkiraan dari jarak mentah; kandidat dibatasi +-40 m supaya tidak melompat ke bagian lintasan lain
            # yang berdekatan (chicane, hairpin)
            expect = last + (d - prev_d) * kc if prev_d is not None else d * kc
            prev_d = d
            lo, hi = max(0, j - 5), min(n, j + 60)
            cand = [i for i in range(lo, hi) if abs(ref_pts[i][0] - expect) <= 40] or list(range(lo, hi))
            j = min(cand, key=lambda i: (ref_pts[i][1] - x) ** 2 + (ref_pts[i][2] - y) ** 2)
            best = ref_pts[j][0]
            for a_, b_ in ((j, j + 1), (j - 1, j)):
                if 0 <= a_ and b_ < n:
                    ax, ay, bx, by = ref_pts[a_][1], ref_pts[a_][2], ref_pts[b_][1], ref_pts[b_][2]
                    L2 = (bx - ax) ** 2 + (by - ay) ** 2
                    u = ((x - ax) * (bx - ax) + (y - ay) * (by - ay)) / L2 if L2 else 0
                    if 0 <= u <= 1:
                        best = ref_pts[a_][0] + u * (ref_pts[b_][0] - ref_pts[a_][0])
                        break
            last = max(last, best)
            out.append((last, t, sp))
        return out if len(out) > 100 else None

    def profile(c):
        pts = project(c)
        if pts is None:   # cadangan: jarak mentah diskalakan ke panjang lap acuan
            k = Lref / tel[c][-1][0]
            pts = [(p[0] * k, p[1], p[2]) for p in tel[c]]
        ds = [p[0] for p in pts]
        ts = [p[1] for p in pts]
        # waktu di garis start/finish: ekstrapolasi dari awal/akhir data (lap telemetri = satu lap penuh)
        seg = [sum(interp(ds, ts, b) - interp(ds, ts, a) for a, b in s["ranges"]) for s in segs]
        apex = [min((p[2] for p in pts if abs(p[0] - cd[i]) <= 50), default=None) for i in range(nc)]
        return seg, apex, max(p[2] for p in pts)

    prof = {c: profile(c) for c in tel}
    ref_seg, ref_apex, _ = prof[pole]
    ckind = ["lambat" if v is not None and v < 140 else "cepat" if v is not None and v >= 220 else "sedang" for v in ref_apex]
    for s in segs:
        if s["kind"] is None:
            v = min((ref_apex[i] for i in s["corners"] if ref_apex[i] is not None), default=None)
            s["kind"] = "lambat" if v is not None and v < 140 else "cepat" if v is not None and v >= 220 else "sedang"
    corner_list = [{"label": labels[i], "dist": round(cd[i]), "apex": round(ref_apex[i]) if ref_apex[i] else None,
                    "kind": ckind[i]} for i in range(nc)]
    seg_list = [{"label": s["label"], "kind": s["kind"], "len": round(sum(b - a for a, b in s["ranges"])),
                 "ref": r3(ref_seg[j]),
                 "apex": min((round(ref_apex[i]) for i in s.get("corners", []) if ref_apex[i] is not None), default=None)}
                for j, s in enumerate(segs)]

    # per tim: mobil yang lebih cepat di kualifikasi
    team_car = {}
    for x in res:
        if x["code"] in prof and x["team"] not in team_car:
            team_car[x["team"]] = x
    teams = []
    for t, x in team_car.items():
        seg, apex, vmax = prof[x["code"]]
        teams.append({"team": t, "color": x["color"], "code": x["code"], "seg": seg, "apex": apex, "vmax": vmax,
                      "lap": sum(seg)})
    teams.sort(key=lambda z: z["lap"])
    nseg = len(segs)
    fastest = [min(z["seg"][i] for z in teams) for i in range(nseg)]
    share = [s / sum(ref_seg) for s in ref_seg]
    best_lap = teams[0]["lap"]
    for z in teams:
        z["delta"] = [r3(z["seg"][i] - fastest[i]) for i in range(nseg)]
        # residu: rugi/untung di segmen ini dibanding yang "wajar" kalau ketertinggalan totalnya tersebar
        # merata menurut panjang waktu segmen. Negatif = kelebihan, positif = kelemahan.
        tot = sum(z["seg"][j] - fastest[j] for j in range(nseg))
        z["resid"] = [r3((z["seg"][i] - fastest[i]) - tot * share[i]) for i in range(nseg)]
        z["profile"] = {k: (r3(sum(z["resid"][i] for i in range(nseg) if segs[i]["kind"] == k))
                            if any(s["kind"] == k for s in segs) else None)
                        for k in ("lurus", "lambat", "sedang", "cepat")}
        order = sorted(range(nseg), key=lambda i: z["resid"][i])
        z["strengths"] = [{"label": segs[i]["label"], "kind": segs[i]["kind"], "resid": z["resid"][i], "delta": z["delta"][i]}
                          for i in order[:2] if z["resid"][i] < -0.015]
        z["weaknesses"] = [{"label": segs[i]["label"], "kind": segs[i]["kind"], "resid": z["resid"][i], "delta": z["delta"][i]}
                           for i in order[::-1][:2] if z["resid"][i] > 0.015]
        z["gap"] = r3(z["lap"] - best_lap)
        z["vmax"] = round(z["vmax"])
        z["apex"] = [round(v) if v else None for v in z["apex"]]
        del z["seg"]
    vr = sorted(teams, key=lambda z: -z["vmax"])
    for i, z in enumerate(vr):
        z["vmax_rank"] = i + 1
    drivers = [{"code": x["code"], "name": x["name"], "team": x["team"], "color": x["color"],
                "compound": x.get("compound"), "seg": [r3(v) for v in prof[x["code"]][0]],
                "lap": r3(sum(prof[x["code"]][0]))} for x in res if x["code"] in prof]
    return {"corners": corner_list, "segments": seg_list, "teams": teams, "ref": pole, "drivers": drivers,
            "length": round(Lref),
            "map": track_map(xy, tel, pole, Lref, segs, corners)}


def track_map(xy, tel, pole, Lref, segs, corners, size=1000.0):
    """Geometri SVG: satu path per segmen dari posisi lap acuan (pole), diputar sesuai corners.json."""
    ref = next((c for c in [pole] + list(xy) if len(xy.get(c, [])) > 0.9 * len(tel.get(c, [])) > 100), None)
    if ref is None:
        return None
    rot = math.radians(float(corners.get("Rotation") or 0))
    cr, sr = math.cos(rot), math.sin(rot)
    k = Lref / xy[ref][-1][0]
    pts = []
    for d, x, y in xy[ref]:
        if not pts or d * k - pts[-1][0] >= 8:
            pts.append((d * k, x * cr - y * sr, x * sr + y * cr))
    cx = [(x * cr - y * sr, x * sr + y * cr) for x, y in zip(corners["X"], corners["Y"])]
    allx, ally = [p[1] for p in pts], [p[2] for p in pts]
    minx, maxx, miny, maxy = min(allx), max(allx), min(ally), max(ally)
    span = max(maxx - minx, maxy - miny) or 1
    sc = size / span
    nx = lambda v: round((v - minx) * sc, 1)
    ny = lambda v: round((maxy - v) * sc, 1)

    def path(a, b):
        sel = [p for p in pts if a <= p[0] <= b]
        # sambungkan ke titik tetangga supaya tidak ada celah antar segmen
        before = [p for p in pts if p[0] < a][-1:]
        after = [p for p in pts if p[0] > b][:1]
        sel = before + sel + after
        return "M" + " L".join("{} {}".format(nx(p[1]), ny(p[2])) for p in sel) if len(sel) > 1 else ""

    seg_d = [" ".join(path(a, b) for a, b in sg["ranges"]) for sg in segs]
    labels = corners.get("CornerLabel") or [None] * len(cx)
    corner_out = []
    for i, n in enumerate(corners["CornerNumber"]):
        x, y = cx[i]
        ang = math.radians(float(corners["Angle"][i]) if corners.get("Angle") else 0) + rot
        off = 0.045 * span
        corner_out.append({"n": "T" + str(labels[i] or n), "x": nx(x), "y": ny(y),
                           "lx": nx(x + off * math.cos(ang)), "ly": ny(y + off * math.sin(ang))})
    return {"w": round((maxx - minx) * sc, 1), "h": round((maxy - miny) * sc, 1), "segs": seg_d,
            "corners": corner_out, "start": [nx(pts[0][1]), ny(pts[0][2])], "ref": ref}


def team_sectors(res):
    """Sektor terbaik tiap tim (dari kedua mobil, seluruh kualifikasi) dan selisihnya ke tim tercepat di sektor itu."""
    teams = {}
    for x in res:
        t = teams.setdefault(x["team"], {"team": x["team"], "color": x["color"], "bs": [None] * 3, "ideal": None})
        for i, v in enumerate(x["bs"]):
            if v is not None and (t["bs"][i] is None or v < t["bs"][i]):
                t["bs"][i] = v
    rows = [t for t in teams.values() if all(t["bs"])]
    best = [min(t["bs"][i] for t in rows) for i in range(3)]
    for t in rows:
        t["gaps"] = [r3(t["bs"][i] - best[i]) for i in range(3)]
        t["ideal"] = r3(sum(t["bs"]))
        t["rank"] = [1 + sum(1 for u in rows if u["bs"][i] < t["bs"][i]) for i in range(3)]
    rows.sort(key=lambda t: t["ideal"])
    for t in rows:
        t["ideal_gap"] = r3(t["ideal"] - rows[0]["ideal"])
    return rows


# ---------------------------------------------------------------- prediksi
def simulate(entrants, quali_gap, race_pace, grid=None, sig_q=0.15, sig_p=0.20, laps=57, sims=20000, seed=2026):
    """Monte Carlo sederhana. quali_gap/race_pace: detik relatif (lebih kecil = lebih cepat).

    Kualifikasi: urutan = gap + noise. Balapan: start dari grid (0,35 dtk per posisi), pace per lap dengan
    ketidakpastian yang sama sepanjang balapan (bahan bakar FP tidak diketahui), noise lap, biaya menyalip
    0,5 dtk per mobil yang dilewati, dan safety car (50%) yang merapatkan jarak.
    """
    rnd = random.Random(seed)
    n = len(entrants)
    win, pod, pole = [0] * n, [0] * n, [0] * n
    for _ in range(sims):
        if grid is None:
            q = [quali_gap[i] + rnd.gauss(0, sig_q) for i in range(n)]
            order = sorted(range(n), key=lambda i: q[i])
            pole[order[0]] += 1
        else:
            order = grid
        gpos = {i: k for k, i in enumerate(order)}
        pace = [race_pace[i] + rnd.gauss(0, sig_p) for i in range(n)]
        if rnd.random() < 0.5:   # safety car di lap acak: jarak sebelum itu hampir hilang
            k = rnd.randint(5, laps - 5)
            pre = [gpos[i] * 0.35 + pace[i] * k for i in range(n)]
            o2 = sorted(range(n), key=lambda i: pre[i])
            base = {i: j * 0.8 for j, i in enumerate(o2)}
            tot = [base[i] + pace[i] * (laps - k) + rnd.gauss(0, 0.4 * math.sqrt(laps)) for i in range(n)]
            start = {i: j for j, i in enumerate(o2)}
        else:
            tot = [gpos[i] * 0.35 + pace[i] * laps + rnd.gauss(0, 0.4 * math.sqrt(laps)) for i in range(n)]
            start = gpos
        passes = [sum(1 for j in range(n) if start[j] < start[i] and tot[i] < tot[j]) for i in range(n)]
        tot = [tot[i] + 0.5 * passes[i] for i in range(n)]
        fin = sorted(range(n), key=lambda i: tot[i])
        win[fin[0]] += 1
        for i in fin[:3]:
            pod[i] += 1
    out = []
    for i, e in enumerate(entrants):
        out.append(dict(e, p_win=round(win[i] / sims, 4), p_podium=round(pod[i] / sims, 4),
                        p_pole=round(pole[i] / sims, 4) if grid is None else None))
    return out


def weighted(values):
    """Rata-rata berbobot dari [(nilai, bobot)], abaikan None."""
    v = [(x, w) for x, w in values if x is not None]
    return sum(x * w for x, w in v) / sum(w for _, w in v) if v else None


# ---------------------------------------------------------------- teks ringkasan
def fmt_lap(t):
    if t is None:
        return "—"
    m = int(t // 60)
    s = t - 60 * m
    return "{}:{:06.3f}".format(m, s).replace(".", ",") if m else "{:.3f}".format(s).replace(".", ",")


def fmt_s(v, d=3):
    return ("{:." + str(d) + "f}").format(v).replace(".", ",")


CN = {"SOFT": "Soft", "MEDIUM": "Medium", "HARD": "Hard", "INTERMEDIATE": "Intermediate", "WET": "Wet", "UNKNOWN": "?"}


def pct(p):
    return "<1%" if 0 < p < 0.005 else "{}%".format(round(p * 100))


def last(name):
    return name.split()[-1] if name else name


def practice_summary(p, prev, race_like, daypart):
    out = []
    c0 = p["classification"][0]
    c1 = p["classification"][1] if len(p["classification"]) > 1 else None
    out.append("{} tercepat dengan {} memakai ban {}{}.".format(
        last(c0["name"]), fmt_lap(c0["best"]), CN.get(c0["compound"], c0["compound"]),
        ", unggul {} dtk atas {}".format(fmt_s(c1["gap"]), last(c1["name"])) if c1 else ""))
    lr = sorted(p["longruns"].values(), key=lambda r: r["median"] - p["offsets"]["longrun"].get(r["compound"], 0))
    if lr:
        b = lr[0]
        out.append("Long run terbaik (setelah disetarakan antar-compound) milik {}: {} lap dengan {} {}, rata-rata {}{}.".format(
            last(b["name"]), b["laps"], CN.get(b["compound"]), "baru" if b["fresh"] else "bekas", fmt_lap(b["median"]),
            "" if b["deg"] is None else
            ", degradasi sekitar {} dtk per lap".format(fmt_s(b["deg"], 2)) if b["deg"] >= 0.01 else
            ", tanpa penurunan pace yang terlihat (lintasan yang makin cepat menutupi keausan ban)"))
    else:
        out.append("Tidak ada pembalap yang melakukan long run di sesi ini (minimal 6 lap berturut-turut dengan usaha penuh).")
    k = p["counts"]
    out.append("Tercatat {} long run, {} simulasi kualifikasi, dan {} run pendek.".format(k["long"], k["quali"], k["short"]))
    if p["track_temp"]:
        out.append("Suhu lintasan {}–{} °C. {}".format(
            fmt_s(p["track_temp"][0], 1), fmt_s(p["track_temp"][1], 1),
            "Sesi digelar {} hari pada jam yang mirip dengan kualifikasi dan balapan, jadi kondisinya paling representatif.".format(daypart)
            if race_like else
            "Sesi digelar {} hari, lebih awal dari jam kualifikasi dan balapan, jadi kondisi lintasannya berbeda (biasanya lebih panas).".format(daypart)))
    if prev:
        ch = [x for x in prev if x["oneshot_now"] is not None and x["oneshot_prev"] is not None]
        if ch:
            up = min(ch, key=lambda x: x["oneshot_now"] - x["oneshot_prev"])
            dn = max(ch, key=lambda x: x["oneshot_now"] - x["oneshot_prev"])
            parts = []
            if up["oneshot_now"] - up["oneshot_prev"] < -0.05:
                parts.append("{} paling banyak memangkas jarak di one shot ({} → {} dtk dari yang tercepat)".format(
                    up["team"], fmt_s(up["oneshot_prev"]), fmt_s(up["oneshot_now"])))
            if dn["oneshot_now"] - dn["oneshot_prev"] > 0.05:
                parts.append("{} paling menjauh ({} → {} dtk)".format(
                    dn["team"], fmt_s(dn["oneshot_prev"]), fmt_s(dn["oneshot_now"])))
            if parts:
                out.append("Dibanding sesi sebelumnya, " + "; ".join(parts) + ".")
    return out


def quali_summary(res, cut, ca, pred_q):
    out = []
    p, s = res[0], res[1]
    out.append("{} meraih pole dengan {}, {} dtk lebih cepat dari {}.".format(
        last(p["name"]), fmt_lap(p["best"]), fmt_s(s["gap"]), last(s["name"])))
    lefts = [x for x in res if x["left"] is not None and x["pos"] <= 10]
    if lefts:
        w = max(lefts, key=lambda x: x["left"])
        b = min(lefts, key=lambda x: x["left"])
        out.append("Di antara 10 besar, lap terbaik {} paling mendekati lap idealnya (selisih {} dtk). {} paling banyak menyisakan waktu: {} dtk dari gabungan sektor terbaiknya.".format(
            last(b["name"]), fmt_s(b["left"]), last(w["name"]), fmt_s(w["left"])))
    if ca:
        KN = {"lurus": "lintasan lurus", "lambat": "tikungan lambat", "sedang": "tikungan kecepatan sedang",
              "cepat": "tikungan cepat"}
        t0, t1 = ca["teams"][0], ca["teams"][1] if len(ca["teams"]) > 1 else None
        if t1:
            gains = sorted(zip(ca["segments"], t1["delta"], t0["delta"]), key=lambda g: g[2] - g[1])
            big = [g for g in gains if g[1] - g[2] > 0.02][:3]
            if big:
                out.append("{} unggul {} dtk atas {} di lap terbaik masing-masing; selisih terbesar ada di {}.".format(
                    t0["team"], fmt_s(t1["gap"]), t1["team"],
                    ", ".join("{} ({} dtk)".format(g[0]["label"], fmt_s(g[1] - g[2])) for g in big)))
        for k in ("lurus", "lambat", "cepat"):
            have = [z for z in ca["teams"][:6] if z["profile"].get(k) is not None]
            if have:
                z = min(have, key=lambda z: z["profile"][k])
                if z["profile"][k] < -0.02:
                    out.append("Di antara enam tim terdepan, {} paling kuat di {} dibanding kecepatan rata-ratanya ({} dtk lebih baik dari yang wajar).".format(
                        z["team"], KN[k], fmt_s(-z["profile"][k])))
        v = min(ca["teams"], key=lambda z: z["vmax_rank"])
        out.append("Kecepatan puncak tertinggi di lap terbaik: {} ({} km/jam).".format(v["team"], v["vmax"]))
    if pred_q:
        pp = {x["code"]: i + 1 for i, x in enumerate(sorted(pred_q, key=lambda x: -x["p_pole"]))}
        sur = [(x, pp.get(x["code"], 99) - x["pos"]) for x in res[:10] if x["code"] in pp]
        if sur:
            x, d = max(sur, key=lambda t: t[1])
            if d >= 3:
                out.append("Kejutan terbesar dibanding prediksi setelah FP: {} start P{}, padahal diperkirakan sekitar P{}.".format(
                    last(x["name"]), x["pos"], pp[x["code"]]))
    return out


# ---------------------------------------------------------------- utama
def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("gp")
    ap.add_argument("out")
    ap.add_argument("--year", default="2026")
    ap.add_argument("--race-data", help="file data replay (storage/app/f1/<slug>.json) untuk hasil sebenarnya")
    ap.add_argument("--sims", type=int, default=20000)
    a = ap.parse_args()
    raw = os.path.join("storage", "app", "f1-raw", a.gp)

    sessions, order = {}, []
    groups = None   # kelompok tikungan dari corners.json kualifikasi (kalau ada), dipakai semua sesi
    for key, folder, short, full in SESSIONS[::-1]:
        try:
            groups = corner_groups(fetch(os.path.join(raw, folder), a.gp, a.year, "corners.json", True, folder))
            break
        except Exception:
            continue
    entrants, who_all = None, {}
    for key, folder, short, full in SESSIONS:
        src = os.path.join(raw, folder)
        get = lambda p, src=src, folder=folder: fetch(src, a.gp, a.year, p, True, folder)
        try:
            laps, who, si = load_session(get)
        except Exception as e:
            log("lewati", folder, e)
            continue
        if not laps:
            continue
        log("==", folder, len(laps), "pembalap")
        who_all.update(who)
        when, hour = local_time(si)
        daypart = None if hour is None else "pagi" if hour < 11 else "siang" if hour < 15 else "sore" if hour < 18 else "malam"
        s = {"key": key, "label": short, "name": full, "when": when, "hour": hour, "daypart": daypart}
        if key == "kualifikasi":
            res, cut = quali_results(laps, who)
            corners = get("corners.json")
            s.update(results=res, cut=cut, corners=corner_analysis(res, laps, get, corners, groups), sectors=team_sectors(res))
            temps = [r["ttemp"] for rows in laps.values() for r in rows if r["ttemp"]]
            s["track_temp"] = [round(min(temps), 1), round(max(temps), 1)] if temps else None
            entrants = [c for c in (x["code"] for x in res)]
        else:
            p = analyse_practice(laps, who)
            if not p:
                continue
            s.update(p)
            s["chart"] = longrun_chart(p["longruns"])
            # peta per segmen dari lap tercepat tiap pembalap di sesi ini
            s["corners"] = corner_analysis(p["classification"], laps, get, get("corners.json"), groups)
        sessions[key] = s
        order.append(key)

    if not sessions:
        sys.exit("tidak ada sesi")

    # Sesi yang "mirip balapan" = mulai dalam 1,5 jam dari jam kualifikasi (balapan biasanya digelar di jam yang
    # hampir sama). Tanpa kualifikasi: sesi yang mulai pukul 19.00 atau lebih.
    qh = sessions.get("kualifikasi", {}).get("hour")
    for s in sessions.values():
        h = s["hour"]
        s["race_like"] = h is not None and (abs(h - qh) <= 1.5 if qh is not None else h >= 19)

    # peserta balapan: dari kualifikasi, atau sesi terakhir yang ada (rookie FP1 bukan peserta)
    if entrants is None:
        entrants = [x["code"] for x in sessions[[k for k in order if k != "kualifikasi"][-1]]["classification"]]
    ent_meta = [{k: who_all[c][k] for k in ("code", "name", "team", "color")} for c in entrants]

    # perbandingan dengan sesi FP sebelumnya
    fps = [k for k in order if k != "kualifikasi"]
    for i, k in enumerate(fps):
        if i == 0:
            sessions[k]["compare"] = None
            continue
        prev = {t["team"]: t for t in sessions[fps[i - 1]]["teams"]}
        rows = []
        for t in sessions[k]["teams"]:
            q = prev.get(t["team"], {})
            rows.append({"team": t["team"], "color": t["color"],
                         "oneshot_prev": q.get("oneshot_gap"), "oneshot_now": t.get("oneshot_gap"),
                         "oneshot_rank_prev": q.get("oneshot_rank"), "oneshot_rank_now": t.get("oneshot_rank"),
                         "longrun_prev": q.get("longrun_gap"), "longrun_now": t.get("longrun_gap"),
                         "longrun_rank_prev": q.get("longrun_rank"), "longrun_rank_now": t.get("longrun_rank")})
        sessions[k]["compare"] = {"prev": fps[i - 1], "prev_label": sessions[fps[i - 1]]["label"], "rows": rows}

    # bobot sesi untuk prediksi: sesi malam (mirip balapan) x2, sesi yang lebih akhir x1,25 per langkah
    def weight(k):
        return (2.0 if sessions[k]["race_like"] else 1.0) * (1.25 ** fps.index(k))

    def team_of(c):
        return who_all[c]["team"]

    def session_gaps(k, field):
        """{peserta: (detik dari yang tercepat di sesi k, pakai angka rekan setim?)}; kosong kalau tidak ada data."""
        dp = sessions[k]["driver_pace"]
        vals = {c: v[field] for c, v in dp.items() if v[field] is not None}
        if not vals:
            return {}
        b = min(vals.values())
        team_v = {}
        for c, v in vals.items():
            team_v.setdefault(team_of(c), []).append(v - b)
        out = {}
        for c in entrants:
            if c in vals:
                out[c] = (vals[c] - b, False)
            elif team_of(c) in team_v:
                out[c] = (min(team_v[team_of(c)]), True)
        return out

    def pace_upto(upto, field):
        """Pace (detik relatif ke yang tercepat) per peserta dari sesi FP s.d. `upto`, berbobot."""
        per = {}
        for k in fps[:fps.index(upto) + 1]:
            for c, (g, _) in session_gaps(k, field).items():
                per.setdefault(c, []).append((g, weight(k)))
        return {c: weighted(per.get(c, [])) for c in entrants}

    # jumlah lap balapan: dari data balapan kalau ada, kalau tidak dari jarak balapan 305 km
    lens = [sessions[k]["corners"]["length"] for k in order if (sessions[k].get("corners") or {}).get("length")]
    race_laps = round(305000 / lens[-1]) if lens else 57
    rd = a.race_data
    actual = None
    if rd and os.path.isfile(rd):
        with open(rd, encoding="utf-8") as f:
            d = json.load(f)
        cols = d["columns"]
        rows = [dict(zip(cols, r)) for r in d["rows"]]
        race_laps = d["meta"].get("total_laps") or race_laps
        lastlap = max(r["lap"] for r in rows)
        fin = sorted((r for r in rows if r["lap"] == lastlap and r["pos"]), key=lambda r: r["pos"])
        actual = {"winner": fin[0]["driver"] if fin else None, "podium": [r["driver"] for r in fin[:3]]}
    if "kualifikasi" in sessions:
        actual = actual or {}
        actual["pole"] = sessions["kualifikasi"]["results"][0]["code"]
        actual["grid"] = [x["code"] for x in sessions["kualifikasi"]["results"]]

    def fill(d, fallback):
        vals = [v for v in d.values() if v is not None]
        worst = max(vals) if vals else 0.0
        return [d[c] if d.get(c) is not None else (fallback.get(c) if fallback and fallback.get(c) is not None else worst + 0.3)
                for c in entrants]

    def rel(v, best="terbaik"):
        return best if v is None or abs(v) < 0.0005 else "{} dtk di belakang yang terbaik".format(fmt_s(v))

    def mates(rows, used):
        """Kalimat untuk pembalap yang angkanya dipinjam dari rekan setim (tidak turun di sesi itu)."""
        out = []
        for r_ in rows:
            ses = [sessions[k2]["label"] for idx, k2 in enumerate(used) if r_["s"][idx] and r_["s"][idx]["mate"]]
            if ses:
                out.append("{} ({})".format(last(r_["name"]), ", ".join(ses)))
        return ("Angka " + "; ".join(out) + " memakai catatan rekan setim karena pembalap itu tidak turun (digantikan rookie) atau tidak punya run yang sesuai.") if out else None

    def rowmeta(c):
        return {k2: who_all[c][k2] for k2 in ("code", "name", "team", "color")}

    def why_practice(used, sim, q, lr, rp, sig_q, sig_p):
        """Bahan panel "Kenapa model menjagokan ...": angka yang dipakai model + kalimat penjelasan."""
        P = {x["code"]: x for x in sim}
        gq = {k2: session_gaps(k2, "oneshot") for k2 in used}
        gl = {k2: session_gaps(k2, "longrun") for k2 in used}
        qmin = min(v for v in q.values() if v is not None)
        lmin = min((v for v in lr.values() if v is not None), default=None)
        rmin = min(rp.values())

        def cells(g, c):
            return [{"v": r3(g[k2][c][0]), "mate": g[k2][c][1]} if c in g[k2] else None for k2 in used]

        pole = sorted(sim, key=lambda x: -x["p_pole"])[:6]
        race = sorted(sim, key=lambda x: -x["p_win"])[:6]
        pole_rows = [dict(rowmeta(x["code"]), s=cells(gq, x["code"]),
                          avg=r3(q[x["code"]] - qmin) if q.get(x["code"]) is not None else None,
                          p=x["p_pole"]) for x in pole]
        race_rows = [dict(rowmeta(x["code"]), s=cells(gl, x["code"]),
                          lr=r3(lr[x["code"]] - lmin) if lr.get(x["code"]) is not None else None,
                          os=r3(q[x["code"]] - qmin) if q.get(x["code"]) is not None else None,
                          pace=r3(rp[x["code"]] - rmin), p=x["p_win"], p_pole=x["p_pole"]) for x in race]
        weights = [{"label": sessions[k2]["label"], "w": round(weight(k2), 2), "race_like": sessions[k2]["race_like"]}
                   for k2 in used]

        # --- kalimat: pole
        pt = []
        f, r = pole_rows[0], pole_rows[1]
        nf, nr = last(f["name"]), last(r["name"])
        d = (r["avg"] or 0) - (f["avg"] or 0)
        if d >= 0.005:
            pt.append("{} dijagokan meraih pole ({}) karena rata-rata berbobot one shot-nya (disetarakan ke ban Medium) {} dtk lebih cepat dari {} ({}).".format(
                nf, pct(f["p"]), fmt_s(d), nr, pct(r["p"])))
        else:
            pt.append("{} ({}) dan {} ({}) praktis sama cepat di one shot berbobot; urutan di antara mereka hanya ditentukan variasi acak dalam simulasi.".format(
                nf, pct(f["p"]), nr, pct(r["p"])))
        per = []
        for idx, k2 in enumerate(used):
            a_, b_ = f["s"][idx], r["s"][idx]
            if a_ and b_:
                dd = b_["v"] - a_["v"]
                per.append("{} {}".format(sessions[k2]["label"], "sama" if abs(dd) < 0.0005 else
                                          ("unggul " if dd > 0 else "kalah ") + fmt_s(abs(dd)) + " dtk"))
        if per:
            pt.append("Per sesi, {} dibanding {}: {}.".format(nf, nr, "; ".join(per)))
        m = mates(pole_rows[:3], used)
        if m:
            pt.append(m)
        pt.append("Selisih itu dikecilkan 15% lalu diberi ketidakpastian ±{} dtk per pembalap, karena muatan bahan bakar dan mode mesin di latihan bebas tidak diketahui. {}".format(
            fmt_s(sig_q, 2),
            "Itu sebabnya {} masih punya peluang {} dan {} {}.".format(nr, pct(r["p"]), last(pole_rows[2]["name"]), pct(pole_rows[2]["p"]))
            if f["p"] >= 0.5 else "Tidak ada yang di atas 50%: selisih di depan masih terlalu tipis untuk yakin."))

        # --- kalimat: balapan
        rt = []
        f, r = race_rows[0], race_rows[1]
        nf, nr = last(f["name"]), last(r["name"])
        d = r["pace"] - f["pace"]
        if abs(d) < 0.005:
            rt.append("{} ({}) dan {} ({}) diperkirakan sama cepat di balapan; selisih peluangnya datang dari posisi start dan variasi acak simulasi.".format(
                nf, pct(f["p"]), nr, pct(r["p"])))
        elif d >= 0.005:
            rt.append("{} dijagokan menang ({}) karena perkiraan pace balapannya paling cepat: {} dtk per lap lebih cepat dari {}, atau sekitar {} dtk dalam {} lap.".format(
                nf, pct(f["p"]), fmt_s(d), nr, fmt_s(d * race_laps, 1), race_laps))
        else:
            rt.append("{} dijagokan menang ({}) walau pace balapannya {} dtk per lap lebih lambat dari {}: ia lebih sering start di depan (peluang pole {}).".format(
                nf, pct(f["p"]), fmt_s(abs(d)), nr, pct(f["p_pole"])))
        if f["lr"] is not None:
            rt.append("Pace balapan {} adalah gabungan long run berbobot ({}) dan one shot berbobot ({}), masing-masing separuh, lalu selisihnya dikecilkan 40% karena muatan bahan bakar di long run tidak diketahui.".format(
                nf, rel(f["lr"]), rel(f["os"])))
        else:
            rt.append("{} belum punya data long run, jadi pace balapannya diperkirakan dari one shot saja.".format(nf))
        best_lr = min((c for c in entrants if lr.get(c) is not None), key=lambda c: lr[c], default=None)
        if best_lr and best_lr != f["code"] and lr[f["code"]] is not None and lr[f["code"]] - lr[best_lr] >= 0.005:
            rt.append("Long run berbobot terbaik sebenarnya milik {}, tapi one shot-nya {} dtk lebih lambat dari {}.".format(
                last(who_all[best_lr]["name"]), fmt_s((q[best_lr] or 0) - (q[f["code"]] or 0)), nf))
        if f["code"] != pole_rows[0]["code"] and pole_rows[0]["p"] - f["p_pole"] >= 0.05:
            rt.append("{} bukan favorit pole, tapi pace balapannya cukup untuk menutup selisih posisi start di banyak simulasi.".format(nf))
        rt.append("Posisi start ikut disimulasikan: tiap simulasi diawali kualifikasi acak, tiap posisi grid bernilai sekitar 0,35 dtk, menyalip memakan 0,5 dtk per mobil, dan safety car (peluang 50%) merapatkan jarak. Ketidakpastian pace ±{} dtk per lap.".format(fmt_s(sig_p, 2)))
        return {"weights": weights, "pole_rows": pole_rows, "race_rows": race_rows, "pole_text": pt, "race_text": rt,
                "sessions": [sessions[k2]["label"] for k2 in used], "laps": race_laps}

    def why_quali(sim, lr, rp, before, before_label):
        res = {x["code"]: x for x in sessions["kualifikasi"]["results"]}
        grid = {c: i + 1 for i, c in enumerate(entrants)}
        lmin = min((v for v in lr.values() if v is not None), default=None)
        rmin = min(rp.values())
        rows = [dict(rowmeta(x["code"]), grid=grid[x["code"]], q=res[x["code"]]["gap"],
                     lr=r3(lr[x["code"]] - lmin) if lr.get(x["code"]) is not None else None,
                     pace=r3(rp[x["code"]] - rmin), p=x["p_win"], p_podium=x["p_podium"],
                     before=(before or {}).get(x["code"]))
                for x in sorted(sim, key=lambda x: -x["p_win"])[:6]]
        t = []
        f, r = rows[0], rows[1]
        nf, nr = last(f["name"]), last(r["name"])
        d = r["pace"] - f["pace"]
        cmp_ = ("{} dtk per lap lebih cepat dari {} (start P{})".format(fmt_s(d), nr, r["grid"]) if d >= 0.005 else
                "{} dtk per lap lebih lambat dari {} (start P{})".format(fmt_s(abs(d)), nr, r["grid"]) if d <= -0.005 else
                "setara dengan {} (start P{})".format(nr, r["grid"]))
        t.append("{} dijagokan menang ({}): start P{}, dan perkiraan pace balapannya {}.".format(nf, pct(f["p"]), f["grid"], cmp_))
        if f["lr"] is not None:
            t.append("Pace balapan {} = separuh selisih kualifikasi ({}) + separuh long run berbobot dari latihan bebas ({}, selisihnya dikali 0,6).".format(
                nf, "pole" if not f["q"] else fmt_s(f["q"]) + " dtk dari pole", rel(f["lr"])))
        else:
            t.append("{} tidak punya data long run, jadi pace balapannya diambil dari selisih kualifikasinya saja ({}).".format(
                nf, "pole" if not f["q"] else fmt_s(f["q"]) + " dtk dari pole"))
        if f["grid"] == 1:
            t.append("Start dari pole sangat berharga: tiap posisi grid bernilai sekitar 0,35 dtk, dan mobil di belakang harus mengeluarkan 0,5 dtk untuk tiap mobil yang disalip. Lawan harus jelas lebih cepat untuk bisa merebut kemenangan.")
        else:
            t.append("Meski start P{}, pace-nya cukup untuk melewati {} mobil di depannya di sebagian besar simulasi.".format(f["grid"], f["grid"] - 1))
        fastest = min(rows, key=lambda x: x["pace"])
        if fastest["code"] != f["code"]:
            t.append("Pace balapan terbaik justru milik {} ({} dtk per lap lebih cepat dari {}), tapi ia start P{}, jadi harus menyalip dulu.".format(
                last(fastest["name"]), fmt_s(f["pace"] - fastest["pace"]), nf, fastest["grid"]))
        if f["before"] is not None:
            ch = f["p"] - f["before"]
            if abs(ch) >= 0.03:
                t.append("Sebelum kualifikasi peluangnya {}; {} {} poin karena posisi start sebenarnya {} dari perkiraan.".format(
                    pct(f["before"]), "naik" if ch > 0 else "turun", round(abs(ch) * 100),
                    "lebih baik" if ch > 0 else "lebih buruk"))
        t.append("Ketidakpastian ±0,22 dtk per lap per pembalap dan peluang safety car 50% membuat {} tetap punya peluang {}.".format(nr, pct(r["p"])))
        return {"rows": rows, "text": t, "before_label": before_label, "laps": race_laps}

    # Kalibrasi prediksi. Selisih di FP dikecilkan (SHRINK) karena muatan bahan bakar dan mode mesin tiap tim
    # tidak diketahui; ketidakpastian makin kecil seiring bertambahnya sesi.
    SHRINK_Q, SHRINK_R = 0.85, 0.6
    sims_fp = {}
    for i, k in enumerate(fps):
        q = pace_upto(k, "oneshot")
        lr = pace_upto(k, "longrun")
        qg = [SHRINK_Q * v for v in fill(q, None)]
        # pace balapan: rata-rata long run dan one shot (tanpa long run: one shot saja)
        rp = [SHRINK_R * (0.5 * l + 0.5 * o if l is not None else o)
              for l, o in zip([lr.get(c) for c in entrants], fill(q, None))]
        j = min(i, 2)
        sim = simulate(ent_meta, qg, rp, sig_q=(0.35, 0.28, 0.22)[j], sig_p=(0.32, 0.28, 0.25)[j],
                       laps=race_laps, sims=a.sims)
        sims_fp[k] = sim
        sessions[k]["prediction"] = {
            "quali": sorted(sim, key=lambda x: -x["p_pole"])[:6],
            "race": sorted(sim, key=lambda x: -x["p_win"])[:6],
            "basis": [sessions[j2]["label"] for j2 in fps[:i + 1]],
        }
        sessions[k]["prediction"]["why"] = why_practice(
            fps[:i + 1], sim, q, lr, dict(zip(entrants, rp)), (0.35, 0.28, 0.22)[j], (0.32, 0.28, 0.25)[j])
        sessions[k]["summary"] = practice_summary(sessions[k], sessions[k]["compare"]["rows"] if sessions[k]["compare"] else None,
                                                  sessions[k]["race_like"], sessions[k]["daypart"])

    if "kualifikasi" in sessions:
        qs = sessions["kualifikasi"]
        lr = pace_upto(fps[-1], "longrun") if fps else {}
        res = {x["code"]: x for x in qs["results"]}
        worst = max((x["gap"] for x in qs["results"] if x["gap"] is not None), default=1.0)
        # pace balapan: separuh kecepatan murni dari kualifikasi (akurat, tapi tanpa bahan bakar), separuh
        # long run FP (sudah dikecilkan); tanpa long run: kualifikasi saja
        rp = []
        for c in entrants:
            g = res[c]["gap"] if res[c]["gap"] is not None else worst + 0.3
            rp.append(0.5 * g + 0.5 * SHRINK_R * lr[c] if lr.get(c) is not None else g)
        grid = list(range(len(entrants)))   # entrants sudah urut hasil kualifikasi
        sim = simulate(ent_meta, [0] * len(entrants), rp, grid=grid, sig_p=0.22, laps=race_laps, sims=a.sims)
        qs["prediction"] = {"race": sorted(sim, key=lambda x: -x["p_win"])[:6],
                            "basis": [sessions[j]["label"] for j in fps] + ["Kualifikasi"]}
        before = sims_fp.get(fps[-1]) if fps else None
        qs["summary"] = quali_summary(qs["results"], qs["cut"], qs["corners"], before)
        qs["prediction"]["why"] = why_quali(sim, lr, dict(zip(entrants, rp)),
                                            {x["code"]: x["p_win"] for x in before} if before else None,
                                            sessions[fps[-1]]["label"] if fps else None)
        qs["pred_before"] = {"label": sessions[fps[-1]]["label"],
                             "pole": {x["code"]: x["p_pole"] for x in before},
                             "win": {x["code"]: x["p_win"] for x in before}} if before else None

    out = {"meta": {"gp": a.gp, "year": int(a.year), "race_laps": race_laps},
           "order": order, "sessions": sessions, "actual": actual}
    os.makedirs(os.path.dirname(os.path.abspath(a.out)), exist_ok=True)
    with open(a.out, "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, separators=(",", ":"))
    log("tulis {} ({} sesi, {:.0f} KB)".format(a.out, len(order), os.path.getsize(a.out) / 1024))


if __name__ == "__main__":
    main()
