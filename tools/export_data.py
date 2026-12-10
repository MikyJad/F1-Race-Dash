"""Turn the model output (replay_model.py) into the compact JSON the dashboard reads.

Usage:
    python export_data.py replay.json ../storage/app/f1/qatar-2026.json --title "GP Qatar 2026" --date "29 November 2026"
"""
import argparse, json, os

ap = argparse.ArgumentParser()
ap.add_argument("replay_json")
ap.add_argument("out_json")
ap.add_argument("--title", required=True, help='e.g. "GP Qatar 2026"')
ap.add_argument("--date", default="", help='as shown on the page, e.g. "29 November 2026"')
ap.add_argument("--start-lap", type=int, default=20, help="lap shown when the page opens")
ap.add_argument("--live", action="store_true", help="race still running: page re-fetches the data")
args = ap.parse_args()

src = json.load(open(args.replay_json))
cols = ["lap", "driver", "name", "team", "color", "pos", "gap", "compound", "tyre_age", "stint",
        "stops_done", "pit_in", "track", "pace", "stops_left", "stops_min", "p_win", "p_podium"]
meta = dict(src["meta"])
note = meta.get("pit_note", "")
n = note.split("median of ")[-1].split(" ")[0] if "median of" in note else None
loss = f"{meta['pit_loss']:.1f}".replace(".", ",")
meta["pit_note_id"] = f"{loss} dtk (median {n} pit stop saat bendera hijau di balapan ini)" if n else f"{loss} dtk"
meta.update(title=args.title, date_text=args.date, start_lap=args.start_lap, live=args.live)

out = {"meta": meta, "columns": cols, "rows": [[r.get(c) for c in cols] for r in src["rows"]]}
os.makedirs(os.path.dirname(os.path.abspath(args.out_json)), exist_ok=True)
with open(args.out_json, "w", encoding="utf-8") as f:
    json.dump(out, f, ensure_ascii=False, separators=(",", ":"))
print(f"wrote {args.out_json} ({os.path.getsize(args.out_json) / 1024:.0f} KB, {len(out['rows'])} rows)")
