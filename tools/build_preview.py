"""Build preview/index.html: the same component, CSS and JS as the Laravel version,
with the data inlined, so the dashboard opens without a server.

Usage (from the project root):
    python tools/build_preview.py storage/app/f1/qatar-2026.json preview/index.html [--timing <slug>-timing.json]

Data timing (panel lap/sektor tercepat & strategi tim) ikut disisipkan; tanpa --timing
dipakai <data>-timing.json di folder yang sama kalau ada.
"""
import argparse, json, os, re

ap = argparse.ArgumentParser()
ap.add_argument("data_json")
ap.add_argument("out_html")
ap.add_argument("--timing", help="JSON hasil tools/export_timing.py (default: <data>-timing.json kalau ada)")
args = ap.parse_args()
if args.timing is None:
    guess = re.sub(r"\.json$", "-timing.json", args.data_json)
    args.timing = guess if os.path.isfile(guess) else None

root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
read = lambda *p: open(os.path.join(root, *p), encoding="utf-8").read()

blade = read("resources", "views", "components", "f1-replay.blade.php")
lines = blade.splitlines()
assert lines[0].startswith("@props") and lines[1].startswith("<div {{ $attributes"), "unexpected component layout"
markup = "\n".join(['<div class="f1r">'] + lines[2:])
assert "{{" not in markup and "@" not in markup.replace("@media", ""), "Blade syntax left in markup"

css = read("resources", "css", "f1-replay.css")
js = read("resources", "js", "f1-replay.js")
data = json.load(open(args.data_json, encoding="utf-8"))
title = data["meta"].get("title", "Replay F1")
dump = lambda o: json.dumps(o, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")
blob = dump(data)
timing_js = ""
if args.timing:
    timing_js = "<script>window.F1R_TIMING = " + dump(json.load(open(args.timing, encoding="utf-8"))) + ";</script>\n"

html = f"""<!DOCTYPE html>
<html lang="id">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{title} — Replay peluang menang</title>
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link href="https://fonts.googleapis.com/css2?family=Titillium+Web:wght@400;600;700;900&display=swap" rel="stylesheet">
<style>
{css}
</style>
</head>
<body class="f1r-page">
{markup}
<script>window.F1R_DATA = {blob};</script>
{timing_js}<script>
{js}
</script>
</body>
</html>
"""
os.makedirs(os.path.dirname(os.path.abspath(args.out_html)), exist_ok=True)
open(args.out_html, "w", encoding="utf-8").write(html)
print(f"wrote {args.out_html} ({len(html) / 1024:.0f} KB)" + (f", timing: {args.timing}" if args.timing else ""))
