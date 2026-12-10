"""Foto resmi pembalap untuk musim yang diminta, dari formula1.com.

Foto di repo TracingInsights (images/headshots) dan URL di drivers.json adalah foto lama (misalnya
Hadjar masih berseragam Racing Bulls). formula1.com menerbitkan foto per musim:
  https://media.formula1.com/image/upload/c_lfill,w_720/q_auto/v1/common/f1/<tahun>/<tim>/<id>/<tahun><tim><id>right.webp
Fotonya seluruh badan (720 x ±2069, latar transparan), jadi dipotong ke kepala dan bahu.

  <tim> = nama tim huruf kecil tanpa spasi (redbullracing), dengan pengecualian di TEAM_SLUGS
  <id>  = kode foto F1 (maxver01), diambil dari URL lama di drivers.json mentah

Hanya library standar + Pillow (wajib untuk memotong).
"""
import glob
import io
import json
import os
import re
import urllib.error
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
URL = ("https://media.formula1.com/image/upload/c_lfill,w_720/q_auto/v1/common/f1/"
       "{year}/{team}/{drv}/{year}{team}{drv}right.webp")
# nama tim di data -> kandidat slug formula1.com (dicoba berurutan; slug otomatis ikut dicoba terakhir)
TEAM_SLUGS = {
    "Haas F1 Team": ["haas", "haasf1team"],
    "Kick Sauber": ["kicksauber", "sauber"],
    "RB": ["racingbulls", "rb"],
}


def _get(url):
    req = urllib.request.Request(url, headers={"User-Agent": "f1-dashboard-build"})
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            return r.read()
    except urllib.error.HTTPError:
        return None


def team_slugs(team):
    auto = re.sub(r"[^a-z0-9]", "", team.lower())
    out = list(TEAM_SLUGS.get(team, []))
    return out + ([auto] if auto not in out else [])


def driver_id(code):
    """Kode foto F1 (maxver01) dari drivers.json mentah mana pun; cadangan: 3 huruf depan + 3 huruf belakang + 01."""
    fallback = None
    for path in sorted(glob.glob(os.path.join(ROOT, "storage", "app", "f1-raw", "*", "*", "drivers.json"))):
        try:
            with open(path, encoding="utf-8") as f:
                drivers = json.load(f).get("drivers", [])
        except (OSError, ValueError):
            continue
        for x in drivers:
            if x.get("driver") != code:
                continue
            m = re.search(r"/drivers/[A-Z]/([A-Z0-9]+)_", x.get("url") or "")
            if m:
                return m.group(1).lower()
            fn, ln = (x.get("fn") or ""), (x.get("ln") or "")
            if len(fn) >= 3 and len(ln) >= 3:
                fallback = re.sub(r"[^a-z]", "", (fn[:3] + ln[:3]).lower()) + "01"
    return fallback


def crop_head(im):
    """Potong foto seluruh badan menjadi persegi kepala-bahu, berpusat di kepala (dari kanal alfa)."""
    w, h = im.size
    if h < w * 1.3:  # sudah berupa foto kepala
        return im
    alpha = im.getchannel("A").point(lambda v: 255 if v > 40 else 0)
    box = alpha.getbbox()
    if not box:
        return im
    top = box[1]
    s = int(w * 0.8)
    head = alpha.crop((0, top, w, min(h, top + int(s * 0.35)))).getbbox()
    cx = (head[0] + head[2]) / 2 if head else w / 2
    x0 = int(min(max(0, cx - s / 2), w - s))
    y0 = max(0, top - int(s * 0.06))
    return im.crop((x0, y0, x0 + s, y0 + s))


def official(year, team, code, crop=True):
    """(gambar PIL RGBA, url) dari formula1.com, atau (None, None) kalau tidak ada.
    crop=True: persegi kepala-bahu; crop=False: seluruh badan (dipangkas ke area tidak transparan)."""
    drv = driver_id(code)
    if not drv:
        return None, None
    from PIL import Image
    for slug in team_slugs(team):
        url = URL.format(year=year, team=slug, drv=drv)
        body = _get(url)
        if body:
            im = Image.open(io.BytesIO(body)).convert("RGBA")
            if crop:
                return crop_head(im), url
            box = im.getchannel("A").point(lambda v: 255 if v > 10 else 0).getbbox()
            return (im.crop(box) if box else im), url
    return None, None


def save_headshot(year, team, code, out_path, size, fallback_body=None):
    """Simpan foto (webp, size x size) ke out_path. Urutan: foto resmi musim ini, lalu fallback_body()
    (misalnya foto repo TracingInsights). Kembalikan sumber ('f1.com'/'repo') atau None."""
    from PIL import Image
    im, _ = official(year, team, code)
    src = "f1.com"
    if im is None and fallback_body is not None:
        body = fallback_body()
        if body:
            im, src = Image.open(io.BytesIO(body)).convert("RGBA"), "repo"
    if im is None:
        return None
    im.thumbnail((size, size), Image.LANCZOS)
    os.makedirs(os.path.dirname(out_path), exist_ok=True)
    im.save(out_path, "WEBP", quality=88)
    return src


def save_full(year, team, code, out_path, height=1000):
    """Simpan foto seluruh badan (webp, tinggi maks `height`) ke out_path. Hanya dari formula1.com
    (foto repo hanya kepala). Kembalikan True kalau berhasil."""
    from PIL import Image
    im, _ = official(year, team, code, crop=False)
    if im is None:
        return False
    im.thumbnail((height, height), Image.LANCZOS)
    os.makedirs(os.path.dirname(out_path), exist_ok=True)
    im.save(out_path, "WEBP", quality=88)
    return True
