#!/usr/bin/env python3
"""
Bangun data semua GP satu musim + ringkasan untuk halaman pilihan GP (/).

Untuk tiap Grand Prix di github.com/TracingInsights/<tahun>:
  - balapan sudah ada  -> export_timing.py, replay_model.py, export_data.py
                          -> storage/app/f1/<slug>.json dan <slug>-timing.json
                          + foto pemenang -> public/f1/headshots/<tim>-<KODE>.webp
                          + nama resmi GP/sirkuit + bendera (public/f1/flags/<iso>.svg) -> meta file data
  - belum berlangsung  -> peta sirkuit dari telemetri kualifikasi (kalau sudah ada)
Lalu menulis ringkasan musim ke storage/app/f1-season/<tahun>.json.

Pemakaian (dari folder proyek):
  py tools/build_season.py                 # GP yang file-nya sudah ada dilewati
  py tools/build_season.py --force         # bangun ulang semua
  py tools/build_season.py --gp "Qatar Grand Prix" --force
"""
import argparse
import datetime as dt
import json
import os
import re
import subprocess
import sys
import unicodedata
import urllib.error
import urllib.parse
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TOOLS = os.path.join(ROOT, "tools")
RAW = "https://raw.githubusercontent.com/TracingInsights/{year}/main/{path}"
API = "https://api.github.com/repos/TracingInsights/{year}/contents/"

# nama GP dalam bahasa Indonesia (tanpa "GP")
ID_NAME = {
    "Abu Dhabi": "Abu Dhabi", "Australian": "Australia", "Austrian": "Austria", "Azerbaijan": "Azerbaijan",
    "Bahrain": "Bahrain", "Barcelona": "Barcelona", "Belgian": "Belgia", "British": "Inggris",
    "Canadian": "Kanada", "Chinese": "China", "Dutch": "Belanda", "Emilia Romagna": "Emilia Romagna",
    "Hungarian": "Hungaria", "Italian": "Italia", "Japanese": "Jepang", "Las Vegas": "Las Vegas",
    "Mexico City": "Mexico City", "Miami": "Miami", "Monaco": "Monaco", "Qatar": "Qatar",
    "Saudi Arabian": "Arab Saudi", "Singapore": "Singapura", "Spanish": "Spanyol",
    "São Paulo": "São Paulo", "United States": "Amerika Serikat",
}
BULAN = ["Januari", "Februari", "Maret", "April", "Mei", "Juni", "Juli", "Agustus",
         "September", "Oktober", "November", "Desember"]
# batas stint per GP kalau Pirelli menetapkannya (default replay_model: 35)
MAX_STINT = {"Qatar Grand Prix": 27}
# nama resmi sirkuit; session_info hanya memberi nama pendek (Meeting.Circuit.ShortName)
CIRCUIT_NAME = {
    "Melbourne": "Albert Park Circuit", "Shanghai": "Shanghai International Circuit",
    "Suzuka": "Suzuka International Racing Course", "Miami": "Miami International Autodrome",
    "Montreal": "Circuit Gilles Villeneuve", "Monte Carlo": "Circuit de Monaco",
    "Catalunya": "Circuit de Barcelona-Catalunya", "Spielberg": "Red Bull Ring",
    "Silverstone": "Silverstone Circuit", "Spa-Francorchamps": "Circuit de Spa-Francorchamps",
    "Hungaroring": "Hungaroring", "Zandvoort": "Circuit Zandvoort", "Monza": "Autodromo Nazionale Monza",
    "Madring": "Madring", "Baku": "Baku City Circuit", "Kuala Lumpur": "Sepang International Circuit",
    "Sakhir": "Bahrain International Circuit", "Jeddah": "Jeddah Corniche Circuit",
    "Imola": "Autodromo Internazionale Enzo e Dino Ferrari", "Singapore": "Marina Bay Street Circuit",
    "Austin": "Circuit of The Americas", "Mexico City": "Autódromo Hermanos Rodríguez",
    "Interlagos": "Autódromo José Carlos Pace", "Las Vegas": "Las Vegas Strip Circuit",
    "Lusail": "Lusail International Circuit", "Yas Marina Circuit": "Yas Marina Circuit",
}
# kode negara F1 (Meeting.Country.Code) -> ISO 3166-1 alpha-2, untuk berkas bendera
COUNTRY_ISO = {
    "AUS": "au", "CHN": "cn", "JPN": "jp", "USA": "us", "CAN": "ca", "MON": "mc", "ESP": "es",
    "AUT": "at", "GBR": "gb", "BEL": "be", "HUN": "hu", "NED": "nl", "ITA": "it", "AZE": "az",
    "BRN": "bh", "SGP": "sg", "MEX": "mx", "BRA": "br", "QAT": "qa", "UAE": "ae", "KSA": "sa",
    "MAL": "my", "MYS": "my", "POR": "pt", "TUR": "tr", "FRA": "fr", "GER": "de", "RSA": "za",
}
FLAG_URL = "https://flagcdn.com/{}.svg"   # bendera SVG domain publik (dari Wikimedia)


def log(*a):
    print(*a, file=sys.stderr, flush=True)


def slugify(gp, year):
    """Slug dari nama Indonesia: "British Grand Prix" -> inggris-2026, "São Paulo Grand Prix" -> sao-paulo-2026."""
    base = gp.replace(" Grand Prix", "")
    base = ID_NAME.get(base, base)
    base = unicodedata.normalize("NFKD", base).encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z0-9]+", "-", base.lower()).strip("-") + "-" + str(year)


def date_text(iso):
    d = dt.date.fromisoformat(iso[:10])
    return "{} {} {}".format(d.day, BULAN[d.month - 1], d.year)


def http_get(url):
    req = urllib.request.Request(url, headers={"User-Agent": "f1-dashboard-build"})
    with urllib.request.urlopen(req, timeout=60) as r:
        return r.read()


def fetch_json(year, path, cache):
    """Unduh (sekali) file repo ke cache lokal; None kalau tidak ada (404)."""
    if not os.path.isfile(cache):
        try:
            body = http_get(RAW.format(year=year, path=urllib.parse.quote(path)))
        except urllib.error.HTTPError as e:
            if e.code == 404:
                return None
            raise
        os.makedirs(os.path.dirname(cache), exist_ok=True)
        with open(cache, "wb") as f:
            f.write(body)
    with open(cache, encoding="utf-8") as f:
        return json.load(f)


def run(args):
    log("  $", " ".join(a if " " not in a else '"' + a + '"' for a in args[1:]))
    p = subprocess.run(args, cwd=ROOT, capture_output=True, text=True, encoding="utf-8")
    if p.returncode != 0:
        raise RuntimeError((p.stderr or p.stdout).strip().splitlines()[-1] if (p.stderr or p.stdout) else "gagal")


def track_outline(timing_path, every=2):
    """Peta sirkuit ringkas (path SVG) dari file timing."""
    with open(timing_path, encoding="utf-8") as f:
        tr = json.load(f)["track"]
    pts = tr["points"][::every]
    d = "M" + "L".join("{:.0f},{:.0f}".format(p[0], p[1]) for p in pts) + "Z"
    return {"w": round(tr["w"]), "h": round(tr["h"]), "d": d,
            "start": [round(tr["points"][0][0]), round(tr["points"][0][1])]}


_REFRESHED = set()


def headshot(year, team, code, out_dir, refresh=False):
    """Foto pemenang 240 px webp. Urutan sumber: foto resmi formula1.com musim ini (tools/f1_photos.py),
    lalu repo (images/headshots/<tim>/<KODE>.png). Diberi ?v=<mtime> untuk membuang cache browser."""
    from f1_photos import save_headshot
    name = re.sub(r"[^a-z0-9]+", "-", team.lower()).strip("-") + "-" + code
    out = os.path.join(out_dir, name + ".webp")
    if (refresh and out not in _REFRESHED) or not os.path.isfile(out):
        _REFRESHED.add(out)  # --refresh-photos: cukup sekali per jalan walau menang di banyak GP
        def repo():
            try:
                return http_get(RAW.format(year=year, path=urllib.parse.quote("images/headshots/{}/{}.png".format(team, code))))
            except urllib.error.HTTPError:
                return None
        if not save_headshot(year, team, code, out, 240, repo):
            return None
    return "/f1/headshots/{}.webp?v={}".format(name, int(os.path.getmtime(out)))


def flag(iso, out_dir):
    """Bendera negara sebagai SVG lokal (public/f1/flags/<iso>.svg); diunduh sekali."""
    if not iso:
        return None
    path = os.path.join(out_dir, iso + ".svg")
    if not os.path.isfile(path):
        try:
            body = http_get(FLAG_URL.format(iso))
        except urllib.error.URLError as e:
            log("   bendera", iso, "gagal diunduh:", e)
            return None
        head = body[:200].lstrip().lower()
        if not (head.startswith(b"<svg") or head.startswith(b"<?xml")):
            log("   bendera", iso, "bukan SVG, dilewati")
            return None
        os.makedirs(out_dir, exist_ok=True)
        with open(path, "wb") as f:
            f.write(body)
    return "/f1/flags/" + iso + ".svg"


def official(meet, flag_dir):
    """Nama resmi GP, nama resmi sirkuit, negara, dan bendera dari Meeting di session_info."""
    short = (meet.get("Circuit") or {}).get("ShortName") or meet.get("Location") or ""
    country = meet.get("Country") or {}
    return {
        "official_name": meet.get("OfficialName") or "",
        "circuit_name": CIRCUIT_NAME.get(short, short),
        "country": country.get("Name") or "",
        "flag": flag(COUNTRY_ISO.get(country.get("Code") or ""), flag_dir),
    }


def patch_meta(data_path, extra):
    """Tulis info resmi ke meta file data dashboard (tanpa menjalankan ulang model)."""
    with open(data_path, encoding="utf-8") as f:
        d = json.load(f)
    if all(d["meta"].get(k) == v for k, v in extra.items()):
        return
    d["meta"].update(extra)
    with open(data_path, "w", encoding="utf-8") as f:
        json.dump(d, f, ensure_ascii=False, separators=(",", ":"))


def summarize_race(data_path):
    with open(data_path, encoding="utf-8") as f:
        d = json.load(f)
    cols = d["columns"]
    rows = [dict(zip(cols, r)) for r in d["rows"]]
    last = max(r["lap"] for r in rows)
    fin = sorted((r for r in rows if r["lap"] == last and r["pos"]), key=lambda r: r["pos"])
    pod = []
    for r in fin[:3]:
        pod.append({"code": r["driver"], "name": r["name"], "team": r["team"], "color": r["color"]})
    return d["meta"], pod


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--year", type=int, default=2026)
    ap.add_argument("--gp", action="append", help="hanya GP ini (boleh berulang)")
    ap.add_argument("--force", action="store_true", help="bangun ulang walau file sudah ada")
    ap.add_argument("--refresh-photos", action="store_true", help="unduh ulang foto pemenang")
    a = ap.parse_args()
    py = sys.executable
    raw_root = os.path.join(ROOT, "storage", "app", "f1-raw")
    out_root = os.path.join(ROOT, "storage", "app", "f1")
    season_path = os.path.join(ROOT, "storage", "app", "f1-season", "{}.json".format(a.year))
    photo_dir = os.path.join(ROOT, "public", "f1", "headshots")
    flag_dir = os.path.join(ROOT, "public", "f1", "flags")

    listing = json.loads(http_get(API.format(year=a.year)))
    gps = sorted(x["name"] for x in listing if x["type"] == "dir" and x["name"].endswith("Grand Prix"))
    if a.gp:
        gps = [g for g in gps if g in a.gp]

    # ringkasan lama dipertahankan untuk GP yang tidak diproses ulang (--gp)
    old = {}
    if os.path.isfile(season_path):
        with open(season_path, encoding="utf-8") as f:
            old = {r["gp"]: r for r in json.load(f).get("races", [])}

    races = dict(old)
    for gp in gps:
        log("==", gp)
        slug = slugify(gp, a.year)
        short = ID_NAME.get(gp.replace(" Grand Prix", ""), gp.replace(" Grand Prix", ""))
        card = {"gp": gp, "slug": slug, "name": "GP " + short, "title": "GP {} {}".format(short, a.year)}
        try:
            info = fetch_json(a.year, gp + "/Race/session_info.json", os.path.join(raw_root, gp, "Race", "session_info.json"))
            if info is not None:
                si = info.get("session_info") or {}
                meet = si.get("Meeting") or {}
                card.update(round=meet.get("Number"), date=(si.get("StartDate") or "")[:10],
                            circuit=(meet.get("Circuit") or {}).get("ShortName") or meet.get("Location"),
                            laps=info.get("total_laps"), available=True)
                card["date_text"] = date_text(card["date"]) if card["date"] else ""
                card.update(official(meet, flag_dir))
                data_path = os.path.join(out_root, slug + ".json")
                timing_path = os.path.join(out_root, slug + "-timing.json")
                if a.force or not os.path.isfile(timing_path):
                    run([py, os.path.join(TOOLS, "export_timing.py"), gp, timing_path, "--year", str(a.year)])
                if a.force or not os.path.isfile(data_path):
                    replay = os.path.join(raw_root, gp, "replay.json")
                    cmd = [py, os.path.join(TOOLS, "replay_model.py"), os.path.join(raw_root, gp, "Race"), replay]
                    if gp in MAX_STINT:
                        cmd += ["--max-stint", str(MAX_STINT[gp])]
                    run(cmd)
                    run([py, os.path.join(TOOLS, "export_data.py"), replay, data_path,
                         "--title", card["title"], "--date", card["date_text"]])
                patch_meta(data_path, {k: card[k] for k in ("official_name", "circuit_name", "country", "flag")})
                meta, podium = summarize_race(data_path)
                card["podium"] = podium
                if podium:
                    w = dict(podium[0])
                    w["photo"] = headshot(a.year, w["team"], w["code"], photo_dir, a.refresh_photos)
                    card["winner"] = w
                card["track"] = track_outline(timing_path)
            else:
                # belum berlangsung: peta dari kualifikasi, tanggal balapan = sehari setelah kualifikasi
                card["available"] = False
                q = fetch_json(a.year, gp + "/Qualifying/session_info.json", os.path.join(raw_root, gp, "Qualifying", "session_info.json"))
                if q is not None:
                    si = q.get("session_info") or {}
                    meet = si.get("Meeting") or {}
                    qd = dt.date.fromisoformat((si.get("StartDate") or "")[:10])
                    card.update(round=meet.get("Number"), circuit=(meet.get("Circuit") or {}).get("ShortName") or meet.get("Location"))
                    card.update(official(meet, flag_dir))
                    card["date"] = (qd + dt.timedelta(days=1)).isoformat()
                    card["date_text"] = date_text(card["date"])
                    qt = os.path.join(raw_root, gp, "qualifying-timing.json")
                    if a.force or not os.path.isfile(qt):
                        run([py, os.path.join(TOOLS, "export_timing.py"), gp, qt, "--year", str(a.year), "--session", "Qualifying"])
                    card["track"] = track_outline(qt)
            log("   ok", "pemenang " + card["winner"]["code"] if card.get("winner") else "(belum berlangsung)")
        except Exception as e:  # satu GP gagal tidak menghentikan yang lain
            card["error"] = str(e)
            log("   GAGAL:", e)
        races[gp] = card

    out = sorted(races.values(), key=lambda r: (r.get("round") or 99, r.get("date") or ""))
    os.makedirs(os.path.dirname(season_path), exist_ok=True)
    with open(season_path, "w", encoding="utf-8") as f:
        json.dump({"year": a.year, "generated": dt.datetime.now().isoformat(timespec="seconds"), "races": out},
                  f, ensure_ascii=False, separators=(",", ":"))
    bad = [r["gp"] for r in out if r.get("error")]
    log("tulis {} ({} GP, {} tersedia{})".format(
        os.path.relpath(season_path, ROOT), len(out), sum(1 for r in out if r.get("available") and not r.get("error")),
        ", gagal: " + ", ".join(bad) if bad else ""))


if __name__ == "__main__":
    main()
