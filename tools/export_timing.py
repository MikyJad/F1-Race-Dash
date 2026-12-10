#!/usr/bin/env python3
"""
Ekspor data timing (waktu lap, sektor, pit, peta sirkuit) untuk panel
"Lap & sektor tercepat" dan "Analisis strategi tim" di dashboard.

Hanya memakai library standar Python.

Pemakaian:
  py tools/export_timing.py "Qatar Grand Prix" storage/app/f1/qatar-2026-timing.json
  py tools/export_timing.py "Qatar Grand Prix" out.json --src "D:/data/Qatar Grand Prix/Race"

Tanpa --src, file mentah diunduh dari github.com/TracingInsights/<tahun> ke
storage/app/f1-raw/<Grand Prix>/Race (yang sudah ada tidak diunduh ulang).
Peta sirkuit diambil dari telemetri (x, y) lap tercepat balapan.
"""
import argparse
import json
import math
import os
import sys
import urllib.parse
import urllib.request

RAW = "https://raw.githubusercontent.com/TracingInsights/{year}/main/{gp}/{session}/{path}"


def num(v):
    """'None' / None / NaN -> None, selain itu float."""
    if v is None or v == "None" or v == "":
        return None
    try:
        f = float(v)
    except (TypeError, ValueError):
        return None
    return None if math.isnan(f) else f


def fetch(src, gp, year, path, download, session="Race"):
    local = os.path.join(src, *path.split("/"))
    if not os.path.isfile(local):
        if not download:
            raise FileNotFoundError(local)
        url = RAW.format(year=year, gp=urllib.parse.quote(gp), session=urllib.parse.quote(session), path=urllib.parse.quote(path))
        os.makedirs(os.path.dirname(local), exist_ok=True)
        print("unduh", path, file=sys.stderr)
        with urllib.request.urlopen(url, timeout=60) as r, open(local, "wb") as f:
            f.write(r.read())
    with open(local, encoding="utf-8") as f:
        return json.load(f)


def interp(xs, ys, x):
    """Interpolasi linear; xs naik monoton."""
    if x <= xs[0]:
        return ys[0]
    for i in range(1, len(xs)):
        if xs[i] >= x:
            a = (x - xs[i - 1]) / ((xs[i] - xs[i - 1]) or 1)
            return ys[i - 1] + a * (ys[i] - ys[i - 1])
    return ys[-1]


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("gp", help='nama folder Grand Prix di repo TracingInsights, mis. "Qatar Grand Prix"')
    ap.add_argument("out", help="file JSON keluaran")
    ap.add_argument("--year", default="2026")
    ap.add_argument("--session", default="Race", help='sesi, mis. "Qualifying" (untuk peta sirkuit sebelum balapan)')
    ap.add_argument("--src", help="folder <Grand Prix>/<sesi> lokal (default: storage/app/f1-raw/<gp>/<sesi>)")
    ap.add_argument("--no-download", action="store_true", help="jangan unduh file yang belum ada")
    ap.add_argument("--step", type=float, default=12.0, help="jarak antar titik peta sirkuit, meter (default 12)")
    ap.add_argument("--max-jump", type=float, default=150.0,
                    help="lompatan posisi terbesar yang diterima di lap referensi peta, meter (default 150)")
    a = ap.parse_args()

    src = a.src or os.path.join("storage", "app", "f1-raw", a.gp, a.session)
    get = lambda p: fetch(src, a.gp, a.year, p, not a.no_download, a.session)

    drivers = get("drivers.json")["drivers"]
    corners = get("corners.json")
    session = get("session_info.json")

    # ---------- waktu lap per pembalap ----------
    cols = ["lap", "driver", "time", "s1", "s2", "s3", "pos", "compound", "life", "stint",
            "pit_in", "pit_out", "pit_lane", "status", "ses_t", "deleted", "pb"]
    rows = []
    cands = []  # (time, driver, lap, s1, s2) untuk semua lap valid
    drv_meta = []
    for d in drivers:
        code = d["driver"]
        try:
            lt = get(code + "/laptimes.json")
        except Exception as e:  # pembalap tanpa data (mis. tidak start)
            print("lewati", code, e, file=sys.stderr)
            continue
        if not lt.get("lap"):
            continue
        drv_meta.append({
            "code": code,
            "name": (d.get("fn", "") + " " + d.get("ln", "")).strip(),
            "team": d.get("team", ""),
            "color": "#" + (d.get("tc") or "888888").lstrip("#"),
            "number": str(d.get("dn", "")),
        })
        n = len(lt["lap"])
        col = lambda k: lt.get(k) or [None] * n
        pin, pout = col("pin"), col("pout")
        prev_life, prev_stint = None, None
        for i in range(n):
            # lap buatan FastF1 untuk mobil yang berhenti (tanpa posisi): bukan lap sungguhan
            if col("ff1G")[i] and num(col("pos")[i]) is None:
                continue
            t = num(col("time")[i])
            stint = int(num(col("stint")[i]) or 0)
            life = num(col("life")[i])
            if life is None:  # umur ban hilang di sumber: perkiraan dari lap sebelumnya di stint yang sama
                life = prev_life + 1 if prev_life is not None and prev_stint == stint else 1
            prev_life, prev_stint = int(life), stint
            compound = col("compound")[i]
            if compound in (None, "None", ""):
                compound = "UNKNOWN"
            pit_lane = None
            if num(pout[i]) is not None and i > 0 and num(pin[i - 1]) is not None:
                pit_lane = round(num(pout[i]) - num(pin[i - 1]), 3)
            deleted = bool(col("del")[i])
            row = [
                int(lt["lap"][i]), code, t,
                num(col("s1")[i]), num(col("s2")[i]), num(col("s3")[i]),
                int(num(col("pos")[i])) if num(col("pos")[i]) is not None else None,
                compound, int(life), stint,
                num(pin[i]) is not None, num(pout[i]) is not None, pit_lane,
                str(col("status")[i] or ""), num(col("sesT")[i]), deleted, bool(col("pb")[i]),
            ]
            rows.append(row)
            s1, s2 = num(col("s1")[i]), num(col("s2")[i])
            if t and s1 and s2 and not deleted and not col("ff1G")[i]:
                cands.append((t, code, int(lt["lap"][i]), s1, s2))

    if not cands:
        sys.exit("tidak ada lap valid")

    # ---------- peta sirkuit dari telemetri lap tercepat ----------
    # Telemetri sebagian lap tidak punya posisi (x, y = "None"), dan di sebagian lap posisinya jarang
    # diperbarui: macet beberapa detik lalu melompat ratusan meter (Hungaria 2026, LEC L58: 347 m), sehingga
    # peta jadi garis lurus bersudut tajam. Pakai lap tercepat yang posisinya lengkap dan rapat.
    def max_jump(t_):
        """Lompatan posisi terbesar antar-sampel, meter (x/y dalam desimeter)."""
        pts = [(num(x), num(y)) for x, y in zip(t_.get("x", []), t_.get("y", []))]
        pts = [p for p in pts if p[0] is not None and p[1] is not None]
        return max((math.hypot(b[0] - a[0], b[1] - a[1]) / 10.0 for a, b in zip(pts, pts[1:])), default=0.0)

    best = tel = None
    for cand in sorted(cands)[:15]:
        try:
            t_ = get("{}/{}_tel.json".format(cand[1], cand[2]))
        except Exception:
            continue
        t_ = t_.get("tel", t_)
        ok = sum(1 for x, y in zip(t_.get("x", []), t_.get("y", [])) if num(x) is not None and num(y) is not None)
        if ok < 0.95 * len(t_.get("time", [])) or ok <= 50:
            print("telemetri {} L{} tanpa posisi, coba lap lain".format(cand[1], cand[2]), file=sys.stderr)
            continue
        jump = max_jump(t_)
        if jump > a.max_jump:
            print("telemetri {} L{} posisinya jarang (lompatan {:.0f} m), coba lap lain".format(cand[1], cand[2], jump), file=sys.stderr)
            continue
        best, tel = cand, t_
        break
    if tel is None:
        # Cadangan terakhir: outline sirkuit MultiViewer di corners.json (TrackX/TrackY dalam desimeter,
        # TrackTime = waktu sesi lap acuan). Waktunya diskalakan ke lap tercepat balapan.
        X, Y = corners.get("TrackX") or [], corners.get("TrackY") or []
        if len(X) < 50 or len(X) != len(Y):
            sys.exit("tidak ada telemetri dengan posisi, dan corners.json tanpa TrackX/TrackY")
        best = sorted(cands)[0]
        dist = [0.0]
        for i in range(1, len(X)):
            dist.append(dist[-1] + math.hypot(X[i] - X[i - 1], Y[i] - Y[i - 1]) / 10.0)
        T0 = corners.get("TrackTime") or []
        tt0 = [v - T0[0] for v in T0] if len(T0) == len(X) else [d / dist[-1] * best[0] for d in dist]
        k = best[0] / (tt0[-1] or best[0])
        tel = {"x": X, "y": Y, "distance": dist, "time": [v * k for v in tt0]}
        print("peta dari outline MultiViewer (corners.json): tidak ada telemetri dengan posisi yang lengkap dan rapat", file=sys.stderr)
    rot = math.radians(float(corners.get("Rotation") or 0))
    cr, sr = math.cos(rot), math.sin(rot)
    rotxy = lambda x, y: (x * cr - y * sr, x * sr + y * cr)

    td, tt = tel["distance"], tel["time"]
    pts = []
    next_d = -1.0
    for i in range(len(td)):
        if num(tel["x"][i]) is None or num(tel["y"][i]) is None or num(td[i]) is None:
            continue
        if td[i] >= next_d or i == len(td) - 1:
            x, y = rotxy(tel["x"][i], tel["y"][i])
            pts.append([x, y, td[i], tt[i]])
            next_d = td[i] + a.step

    cx = [rotxy(x, y) for x, y in zip(corners["X"], corners["Y"])]
    allx = [p[0] for p in pts] + [c[0] for c in cx]
    ally = [p[1] for p in pts] + [c[1] for c in cx]
    minx, maxx, miny, maxy = min(allx), max(allx), min(ally), max(ally)
    span = max(maxx - minx, maxy - miny) or 1
    k = 1000.0 / span
    # SVG: y ke bawah, jadi dibalik
    nx = lambda x: round((x - minx) * k, 1)
    ny = lambda y: round((maxy - y) * k, 1)

    lap_len = td[-1]
    sector_d = [interp(tt, td, best[3]), interp(tt, td, best[3] + best[4])]

    corner_out = []
    for i, num_c in enumerate(corners["CornerNumber"]):
        x, y = cx[i]
        ang = math.radians(float(corners["Angle"][i]) if corners.get("Angle") else 0) + rot
        # titik label digeser ~3,5% lebar peta ke arah sudut tikungan (seperti contoh FastF1)
        off = 0.035 * span
        lx, ly = x + off * math.cos(ang), y + off * math.sin(ang)
        label = (corners.get("CornerLabel") or [None] * len(cx))[i] or str(num_c)
        corner_out.append({"n": label, "x": nx(x), "y": ny(y), "lx": nx(lx), "ly": ny(ly)})

    track = {
        "w": round((maxx - minx) * k, 1),
        "h": round((maxy - miny) * k, 1),
        "points": [[nx(p[0]), ny(p[1]), round(p[2], 1), round(p[3], 3)] for p in pts],
        "length": round(lap_len, 1),
        "sectors": [round(s, 1) for s in sector_d],
        "corners": corner_out,
        "ref": {"driver": best[1], "lap": best[2], "time": best[0]},
    }

    info = session.get("session_info") or {}
    meeting = info.get("Meeting") or {}
    out = {
        "meta": {
            "race": meeting.get("Name") or a.gp,
            "circuit": (meeting.get("Circuit") or {}).get("ShortName") or meeting.get("Location"),
            "total_laps": session.get("total_laps"),
            "source": "TracingInsights/{} ({}, {})".format(a.year, a.gp, a.session),
        },
        "drivers": drv_meta,
        "track": track,
        "columns": cols,
        "rows": sorted(rows, key=lambda r: (r[0], r[6] if r[6] is not None else 99)),
    }
    os.makedirs(os.path.dirname(os.path.abspath(a.out)), exist_ok=True)
    with open(a.out, "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, separators=(",", ":"))
    print("tulis {} ({} lap, {} titik peta, lap tercepat {} L{} {:.3f})".format(
        a.out, len(rows), len(pts), best[1], best[2], best[0]), file=sys.stderr)


if __name__ == "__main__":
    main()
