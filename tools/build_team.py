#!/usr/bin/env python3
"""
Data halaman profil tim (scrollytelling): pembalap, team principal, mobil, dan statistik musim.

  py tools/build_team.py "Red Bull Racing" [--year 2026]

Sumber:
  storage/app/f1-season/<tahun>.json + storage/app/f1/<slug>.json   hasil tiap balapan (posisi per lap)
  storage/app/f1/<slug>-timing.json                                   nomor pembalap
  storage/app/f1-teams/info.json                                      principal, mobil, model 3D (diisi manual)
  github.com/TracingInsights/<tahun>/images/headshots/<tim>/<KODE>.png  foto pembalap -> public/f1/people/
Keluaran: storage/app/f1-teams/<tahun>/<slug-tim>.json
"""
import argparse
import io
import json
import os
import re
import sys
import urllib.error
import urllib.parse

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from build_season import RAW, http_get  # noqa: E402
from f1_photos import save_full, save_headshot  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
POINTS = [25, 18, 15, 12, 10, 8, 6, 4, 2, 1]   # GP utama sejak 2025 (tanpa poin lap tercepat)


def slugify(s):
    return re.sub(r"[^a-z0-9]+", "-", s.lower()).strip("-")


def photo(year, team, code, size=480, refresh=False):
    """Foto pembalap 480 px (webp) di public/f1/people/. Urutan sumber: foto resmi formula1.com musim ini
    (tools/f1_photos.py), lalu foto repo TracingInsights. Diunduh sekali; --refresh-photos mengunduh ulang.
    Path diberi ?v=<mtime> supaya browser tidak memakai foto lama dari cache."""
    out_dir = os.path.join(ROOT, "public", "f1", "people")
    name = slugify(team) + "-" + code
    out = os.path.join(out_dir, name + ".webp")
    if refresh or not os.path.isfile(out):
        def repo():
            try:
                return http_get(RAW.format(year=year, path=urllib.parse.quote("images/headshots/{}/{}.png".format(team, code))))
            except urllib.error.URLError:
                return None
        src = save_headshot(year, team, code, out, size, repo)
        print("  foto", code, src or "gagal", file=sys.stderr)
        if not src:
            return None
    return "/f1/people/{}.webp?v={}".format(name, int(os.path.getmtime(out)))


def photo_full(year, team, code, refresh=False):
    """Foto seluruh badan (tinggi 1000 px, webp) di public/f1/people/<tim>-<KODE>-full.webp; hanya dari formula1.com."""
    name = slugify(team) + "-" + code + "-full"
    out = os.path.join(ROOT, "public", "f1", "people", name + ".webp")
    if refresh or not os.path.isfile(out):
        ok = save_full(year, team, code, out)
        print("  foto badan", code, "f1.com" if ok else "tidak ada", file=sys.stderr)
        if not ok:
            return None
    return "/f1/people/{}.webp?v={}".format(name, int(os.path.getmtime(out)))


COMMONS_API = ("https://commons.wikimedia.org/w/api.php?action=query&format=json&prop=imageinfo"
               "&iiprop=url|extmetadata&iiurlwidth=1200&titles=")


def commons_photo(team, who, spec, refresh=False):
    """Foto dari Wikimedia Commons untuk orang tanpa foto resmi (team principal).
    spec = {"file": "File:....jpg", "focus": [cx, cy, sisi]} (focus: pusat wajah sebagai fraksi lebar/tinggi
    dan sisi potret persegi sebagai fraksi lebar). Hasil: <tim>-<who>.webp (persegi 480 px, untuk deret
    potret) dan <tim>-<who>-card.webp (foto utuh, tinggi 900 px, untuk panel), plus kredit lisensi.
    Metadata disimpan di storage/app/f1-raw/commons/ supaya build berikutnya tidak perlu internet."""
    from PIL import Image
    title = spec.get("file") or ""
    if not title.startswith("File:"):
        return None
    base = slugify(team) + "-" + who
    out_dir = os.path.join(ROOT, "public", "f1", "people")
    sq, card = os.path.join(out_dir, base + ".webp"), os.path.join(out_dir, base + "-card.webp")
    meta_path = os.path.join(ROOT, "storage", "app", "f1-raw", "commons", slugify(title) + ".json")
    if refresh or not (os.path.isfile(sq) and os.path.isfile(card) and os.path.isfile(meta_path)):
        info = json.loads(http_get(COMMONS_API + urllib.parse.quote(title)))
        page = next(iter(info["query"]["pages"].values()))
        if "imageinfo" not in page:
            print("  commons: tidak ditemukan", title, file=sys.stderr)
            return None
        ii = page["imageinfo"][0]
        m = ii.get("extmetadata") or {}
        text = lambda k: re.sub(r"\s+", " ", re.sub(r"<[^>]+>", "", (m.get(k) or {}).get("value", ""))).strip()
        meta = {"file": title, "author": text("Artist"), "license": text("LicenseShortName"),
                "license_url": text("LicenseUrl"), "source": ii.get("descriptionurl")}
        im = Image.open(io.BytesIO(http_get(ii["thumburl"]))).convert("RGB")
        w, h = im.size
        cx, cy, side = (spec.get("focus") or [0.5, 0.3, 0.75])[:3]
        sz = int(min(w, h, side * w))
        x0 = int(min(max(0, cx * w - sz / 2), w - sz))
        y0 = int(min(max(0, cy * h - sz / 2), h - sz))
        os.makedirs(out_dir, exist_ok=True)
        im.crop((x0, y0, x0 + sz, y0 + sz)).resize((480, 480), Image.LANCZOS).save(sq, "WEBP", quality=88)
        c = im.copy()
        c.thumbnail((900, 900), Image.LANCZOS)
        c.save(card, "WEBP", quality=86)
        os.makedirs(os.path.dirname(meta_path), exist_ok=True)
        with open(meta_path, "w", encoding="utf-8") as f:
            json.dump(meta, f, ensure_ascii=False, indent=1)
        print("  foto", who, "commons:", meta["author"], meta["license"], file=sys.stderr)
    with open(meta_path, encoding="utf-8") as f:
        meta = json.load(f)
    v = int(os.path.getmtime(sq))
    return {"photo": "/f1/people/{}.webp?v={}".format(base, v), "photo_card": "/f1/people/{}-card.webp?v={}".format(base, v),
            "credit": {k: meta.get(k) for k in ("author", "license", "license_url", "source")}}


def entered(gp, team):
    """{kode: nama} pembalap yang terdaftar untuk tim di balapan ini, dari cache drivers.json mentah."""
    path = os.path.join(ROOT, "storage", "app", "f1-raw", gp, "Race", "drivers.json")
    if not os.path.isfile(path):
        return {}
    with open(path, encoding="utf-8") as f:
        d = json.load(f)
    return {x["driver"]: "{} {}".format(x.get("fn", ""), x.get("ln", "")).strip() or x["driver"]
            for x in d.get("drivers", []) if x.get("team") == team}


def race_result(rows, code, total):
    """(posisi finish atau None kalau tidak diklasifikasi, lap memimpin). Aturan FIA: klasifikasi = >= 90% jarak."""
    mine = sorted((r for r in rows if r["driver"] == code), key=lambda r: r["lap"])
    if not mine:
        return None
    last = mine[-1]
    classified = last["lap"] >= int(0.9 * total)
    return {"pos": last["pos"] if classified else None, "led": sum(1 for r in mine if r["pos"] == 1),
            "laps": last["lap"]}


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("team")
    ap.add_argument("--year", default="2026")
    ap.add_argument("--refresh-photos", action="store_true", help="unduh ulang foto pembalap")
    a = ap.parse_args()

    with open(os.path.join(ROOT, "storage", "app", "f1-season", a.year + ".json"), encoding="utf-8") as f:
        season = json.load(f)
    with open(os.path.join(ROOT, "storage", "app", "f1-teams", "info.json"), encoding="utf-8") as f:
        info = (json.load(f).get(a.year) or {}).get(a.team) or {}

    races, drivers, color, numbers = [], {}, None, {}
    for card in season["races"]:
        path = os.path.join(ROOT, "storage", "app", "f1", card["slug"] + ".json")
        if not os.path.isfile(path):
            continue
        with open(path, encoding="utf-8") as f:
            d = json.load(f)
        cols = d["columns"]
        rows = [dict(zip(cols, r)) for r in d["rows"]]
        total = d["meta"].get("total_laps") or max(r["lap"] for r in rows)
        mine = {r["driver"]: r for r in rows if r["team"] == a.team}
        if not mine:
            continue
        tpath = os.path.join(ROOT, "storage", "app", "f1", card["slug"] + "-timing.json")
        if os.path.isfile(tpath):
            with open(tpath, encoding="utf-8") as f:
                for x in json.load(f).get("drivers") or []:
                    if x.get("team") == a.team and x.get("number"):
                        numbers[x["code"]] = str(x["number"])
        res = {}
        for code, r in mine.items():
            color = r["color"] or color
            drivers.setdefault(code, {"code": code, "name": r["name"], "results": []})
            res[code] = race_result(rows, code, total)
        # DNS: terdaftar untuk tim ini (drivers.json mentah) tetapi tidak menyelesaikan satu lap pun, jadi tidak
        # ada di data balapan. Data timing tidak membedakan "tidak start" dari "berhenti sebelum lap 1 selesai".
        for code, name in entered(card["gp"], a.team).items():
            if code not in res:
                drivers.setdefault(code, {"code": code, "name": name, "results": []})
                res[code] = {"dns": True, "pos": None, "led": 0, "laps": 0}
        races.append({"slug": card["slug"], "name": card["name"], "round": card.get("round"), "res": res})

    if not races:
        sys.exit("tidak ada balapan untuk tim " + a.team)

    # statistik per pembalap
    for code, dr in drivers.items():
        pos = []
        for rc in races:
            r = rc["res"].get(code)
            dns = bool(r) and bool(r.get("dns"))
            ran = bool(r) and not dns
            dr["results"].append({"slug": rc["slug"], "name": rc["name"], "round": rc["round"],
                                  "pos": r["pos"] if ran else None, "dnf": ran and r["pos"] is None,
                                  "dns": dns, "ran": ran})
            if ran:
                pos.append(r)
        fin = [r["pos"] for r in pos if r["pos"]]
        dr.update(
            number=numbers.get(code),
            starts=len(pos), wins=fin.count(1), podiums=sum(1 for p in fin if p <= 3),
            points=sum(POINTS[p - 1] for p in fin if p <= 10), top10=sum(1 for p in fin if p <= 10),
            best=min(fin) if fin else None, dnf=sum(1 for r in pos if r["pos"] is None),
            avg=round(sum(fin) / len(fin), 1) if fin else None, led=sum(r["led"] for r in pos),
            dns=sum(1 for x in dr["results"] if x["dns"]),
            photo=photo(a.year, a.team, code, refresh=a.refresh_photos),
            photo_full=photo_full(a.year, a.team, code, refresh=a.refresh_photos),
        )
    # pembalap utama dulu (paling banyak start). Yang turun di < 30% balapan = pengganti, tanpa profil sendiri.
    order = sorted(drivers.values(), key=lambda d: (-d["starts"], d["code"]))
    main_ = [d for d in order if d["starts"] >= 0.3 * len(races)] or order[:2]
    others = [{"code": d["code"], "name": d["name"], "starts": d["starts"], "best": d["best"],
               "rounds": [r["round"] for r in d["results"] if r["ran"]],
               "dns_rounds": [r["round"] for r in d["results"] if r["dns"]]} for d in order if d not in main_]

    # duel rekan setim: balapan yang sama-sama diklasifikasi
    if len(order) >= 2:
        x, y = order[0]["code"], order[1]["code"]
        both = [rc["res"] for rc in races if rc["res"].get(x) and rc["res"].get(y)
                and rc["res"][x]["pos"] and rc["res"][y]["pos"]]
        ax = sum(1 for r in both if r[x]["pos"] < r[y]["pos"])
        order[0]["h2h"] = {"vs": order[1]["name"], "ahead": ax, "of": len(both)}
        order[1]["h2h"] = {"vs": order[0]["name"], "ahead": len(both) - ax, "of": len(both)}

    team = {
        "races": len(races),
        "wins": sum(d["wins"] for d in order), "podiums": sum(d["podiums"] for d in order),
        "points": sum(d["points"] for d in order), "led": sum(d["led"] for d in order),
        "one_two": sum(1 for rc in races if sorted(r["pos"] for r in rc["res"].values() if r and r["pos"])[:2] == [1, 2]),
        "best": min((d["best"] for d in order if d["best"]), default=None),
    }
    principal = dict(info.get("principal") or {}) or None
    if principal and isinstance(principal.get("photo_commons"), dict):
        got = commons_photo(a.team, "principal", principal["photo_commons"], a.refresh_photos)
        if got:
            principal.update(got)
    if principal:
        principal.pop("photo_commons", None)
    out = {
        "year": int(a.year), "team": a.team, "slug": slugify(a.team), "color": color or "#888888",
        "car": info.get("car"), "power_unit": info.get("power_unit"), "base": info.get("base"),
        "principal": principal, "model": info.get("model"),
        "drivers": main_, "others": others, "stats": team,
        "note": "Statistik dari {} balapan utama yang datanya tersedia (tanpa sprint).".format(len(races)),
    }
    path = os.path.join(ROOT, "storage", "app", "f1-teams", a.year, slugify(a.team) + ".json")
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, indent=1)
    print("tulis", path, "|", ", ".join("{} {} start {} menang {} podium".format(d["code"], d["starts"], d["wins"], d["podiums"]) for d in order), file=sys.stderr)


if __name__ == "__main__":
    main()
