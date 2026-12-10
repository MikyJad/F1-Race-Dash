"""Replay an F1 race lap by lap and estimate each driver's win probability.

Usage:
    python replay_model.py "<race folder>/Race" replay.json [--max-stint 27] [--pit-loss 27] [--sims 20000]
    Remaining stops = the count (>= the rules' minimum) that gives the fastest projected race.

<race folder> is one Grand Prix from https://github.com/TracingInsights/2026
(timing data made with FastF1). The folder needs */laptimes.json, drivers.json
and session_info.json.

For the prediction at lap L only data up to lap L is used, except the pit-loss
constant, which (when not given) is measured from the race's own green-flag stops.
"""
import argparse, glob, json, math, os, statistics, sys
import numpy as np

ap = argparse.ArgumentParser()
ap.add_argument("race_dir")
ap.add_argument("out_file")
ap.add_argument("--max-stint", type=int, default=None,
                help="hard stint limit on one set (laps), only when Pirelli imposes one (Qatar 2026: 27)")
ap.add_argument("--pit-loss", type=float, default=None, help="seconds lost per stop; default: measured")
ap.add_argument("--p-sc", type=float, default=0.015, help="chance per lap of a safety car")
ap.add_argument("--sims", type=int, default=20000)
ap.add_argument("--seed", type=int, default=2026)
args = ap.parse_args()

SIG_PACE = 0.12   # s/lap, uncertainty of each driver's true pace (correlated over laps)
SIG_LAP = 0.40    # s, lap-to-lap noise
SIG_STOP = 1.5    # s, pit-stop execution noise
OVERTAKE = 0.5    # s lost per car passed on track (one that has no more stops left than you)
EXTRA_STOP = 4.0  # s an optional extra stop must save: teams do not pit for marginal gains (pit-stop
                  # risk, traffic). Australia 2026: Russell, hards 16-28 laps old, gained ~0.5 s.
DEG_PRIOR = {"SOFT": 0.09, "MEDIUM": 0.06, "HARD": 0.04}
rng = np.random.default_rng(args.seed)

def num(x):
    return x if isinstance(x, (int, float)) and not isinstance(x, bool) else None

info = json.load(open(os.path.join(args.race_dir, "session_info.json")))
TOTAL_LAPS = int(info["total_laps"])
drivers_meta = {d["driver"]: d for d in json.load(open(os.path.join(args.race_dir, "drivers.json")))["drivers"]}
D = {}
for f in glob.glob(os.path.join(args.race_dir, "*", "laptimes.json")):
    d = json.load(open(f))
    code = os.path.basename(os.path.dirname(f))
    gen = d.get("ff1G") or [False] * len(d["lap"])
    laps, prev = {}, None
    for i, l in enumerate(d["lap"]):
        r = {k: d[k][i] for k in ("time", "compound", "stint", "life", "pos", "status", "sesT", "pin", "pout")}
        # lap buatan FastF1 untuk mobil yang berhenti (tanpa posisi) atau tanpa waktu sesi: bukan lap sungguhan
        if (num(r["pos"]) is None and gen[i]) or num(r["sesT"]) is None:
            continue
        if r["compound"] in (None, "None", ""):
            r["compound"] = "UNKNOWN"          # data ban hilang di sumber
        if num(r["life"]) is None:             # umur ban hilang: perkiraan dari lap sebelumnya di stint yang sama
            r["life"] = prev["life"] + 1 if prev and prev["stint"] == r["stint"] else 1
        laps[l] = prev = r
    D[code] = laps

def green(r, lap):
    return (lap > 1 and r["status"] == "1" and r["pin"] == "None" and r["pout"] == "None"
            and num(r["time"]) is not None)

# Fastest green lap of the race up to each lap. Laps slower than 107% of it are not "clean": some slow
# periods (e.g. around a red flag) are logged with status "1" and would otherwise poison the pace fit.
BEST_UPTO, _best = {}, float("inf")
for _L in range(1, max((max(v) for v in D.values() if v), default=0) + 1):
    for _laps in D.values():
        _r = _laps.get(_L)
        if _r and green(_r, _L):
            _best = min(_best, _r["time"])
    BEST_UPTO[_L] = _best

# Sanity bound from the whole race (only used to reject laps, never to predict): a lap slower than 125%
# of the race's fastest green lap is not racing pace (e.g. Zandvoort 2026 lap 4: 145 s logged as green,
# twice a normal lap). Wet laps stay inside it (Bahrain 2026: 113 s vs best 98 s).
RACE_BEST = min((r["time"] for laps in D.values() for l, r in laps.items() if green(r, l)), default=float("inf"))

def clean(r, lap):
    return (green(r, lap) and r["time"] <= 1.07 * BEST_UPTO.get(lap, float("inf"))
            and r["time"] <= 1.25 * RACE_BEST)

def measure_pit_loss():
    """Median of (in-lap + out-lap - 2 x nearby clean lap) over green-flag stops."""
    losses = []
    for laps in D.values():
        for l, r in laps.items():
            nxt = laps.get(l + 1)
            if r["pin"] == "None" or not nxt or r["status"] != "1" or nxt["status"] != "1":
                continue
            if num(r["time"]) is None or num(nxt["time"]) is None:
                continue
            ref = [laps[j]["time"] for j in range(l - 6, l + 9) if j in laps and j not in (l, l + 1) and clean(laps[j], j)]
            if len(ref) >= 3:
                losses.append(r["time"] + nxt["time"] - 2 * statistics.median(ref))
    losses = [x for x in losses if 10 < x < 45]
    return (statistics.median(losses), len(losses)) if losses else (22.0, 0)

if args.pit_loss is None:
    PIT_LOSS, n_stops = measure_pit_loss()
    pit_note = f"{PIT_LOSS:.1f} s (median of {n_stops} green-flag stops in this race)"
else:
    PIT_LOSS = args.pit_loss
    pit_note = f"{PIT_LOSS:.1f} s (given)"
OUTLAP_SHARE = PIT_LOSS * 0.8   # most of the loss lands on the out-lap
MAX_STINT = args.max_stint

FUEL_PRIOR = -0.06   # s/lap, typical fuel-burn gain
LAM_FUEL = 300.0     # prior weight, in units of sum of squared laps
LAM_DEG = 300.0      # prior weight per compound, in units of sum of squared tyre ages


def fit_model(upto):
    """time = driver_base + fuel*lap + deg[compound]*age, on clean laps <= upto.

    Before the first stops, lap and tyre age rise together, so fuel and degradation cannot be
    told apart: plain least squares then returns huge offsetting values (e.g. fuel -28 s/lap,
    degradation +28) and, once degradation is clipped, absurd base paces. Ridge rows pull fuel
    and each degradation toward their priors; with enough data (after stops) the data dominate.
    """
    rows = [(c, l, r) for c, laps in D.items() for l, r in laps.items() if l <= upto and clean(r, l)]
    if len(rows) < 60:
        return None
    comps = sorted({r["compound"] for _, _, r in rows})
    drvs = sorted({c for c, _, _ in rows})
    nf = len(drvs)                              # fuel column; compounds follow
    X = np.zeros((len(rows), nf + 1 + len(comps)))
    y = np.zeros(len(rows))
    for i, (c, l, r) in enumerate(rows):
        X[i, drvs.index(c)] = 1
        X[i, nf] = l
        X[i, nf + 1 + comps.index(r["compound"])] = r["life"]
        y[i] = r["time"]
    P = np.zeros((1 + len(comps), X.shape[1]))
    py_ = np.zeros(1 + len(comps))
    P[0, nf], py_[0] = math.sqrt(LAM_FUEL), math.sqrt(LAM_FUEL) * FUEL_PRIOR
    for j, comp in enumerate(comps):
        P[1 + j, nf + 1 + j] = math.sqrt(LAM_DEG)
        py_[1 + j] = math.sqrt(LAM_DEG) * DEG_PRIOR.get(comp, 0.06)
    solve = lambda Xs, ys: np.linalg.lstsq(np.vstack([Xs, P]), np.concatenate([ys, py_]), rcond=None)[0]
    beta = solve(X, y)
    keep = np.abs(y - X @ beta) < 2.0          # drop outliers once
    beta = solve(X[keep], y[keep])
    fuel = float(np.clip(beta[nf], -0.2, 0.05))
    deg = {}
    for j, comp in enumerate(comps):
        n = sum(1 for _, _, r in rows if r["compound"] == comp)
        w = min(1.0, n / 150)                  # shrink toward prior while few laps exist
        est = float(np.clip(beta[len(drvs) + 1 + j], 0.0, 0.2))
        deg[comp] = w * est + (1 - w) * DEG_PRIOR.get(comp, 0.06)
    return fuel, deg

def plan(a, R, n, d_cur, d_next):
    """Even-split schedule for n more stops from tyre age a with R laps left.

    Returns (stop laps counted from now, cumulative tyre-wear + pit time after each of the R laps).
    The current stint wears at d_cur, later stints at d_next.
    """
    stops = []
    if n:
        stint_len = (a + R) / (n + 1)
        first = max(1, round(stint_len - a))
        stops = sorted({min(R, first + round(k * stint_len)) for k in range(n)})
    first = stops[0] if stops else R + 1
    t, cum = 0.0, [0.0]
    for k in range(1, R + 1):
        a += 1
        t += (d_cur if k <= first else d_next) * a
        if k in stops:
            t += PIT_LOSS
            a = 0
        cum.append(t)
    return stops, cum


def choose_stops(a, R, n_min, d_cur, d_next):
    """Stops a strategist would make: the fewest the rules allow, plus extra ones only while fresh
    tyres save more time than a pit stop costs. A fixed stint cap (formerly 35 laps for every race)
    both invented stops (Australia 2026: Russell, 46 laps on hards, 'still had to pit' with 2 laps
    left) and missed the 2-3 stop races."""
    best_n, best_t = n_min, plan(a, R, n_min, d_cur, d_next)[1][-1]
    for n in range(n_min + 1, n_min + 4):
        stops, cum = plan(a, R, n, d_cur, d_next)
        if len(stops) < n:                     # stints too short to fit another stop
            break
        if cum[-1] < best_t - EXTRA_STOP:
            best_n, best_t = n, cum[-1]
    return best_n


out_rows = []
for L in range(1, TOTAL_LAPS + 1):
    running = [c for c in D if L in D[c]]
    if not running:
        break
    lead_t = min(D[c][L]["sesT"] for c in running)
    fit = fit_model(L)
    # before enough clean laps exist (lap 1) treat every compound alike, so only gaps count
    fuel, deg = fit if fit else (-0.05, {c: 0.05 for c in DEG_PRIOR})
    R = TOTAL_LAPS - L
    # Pace relative to the field on the same laps. Raw recent lap times mix track states (a drying
    # track, rubbering in): a driver whose clean laps all come from the later, faster phase would look
    # seconds quicker than rivals still carrying older laps (Bahrain 2026 lap 14). So each clean lap is
    # compared with the median of the field on that lap, and base = recent field level + own delta.
    corr = lambda l, x: x["time"] - fuel * l - deg.get(x["compound"], 0.06) * x["life"]
    lap_med = {}
    for l in range(2, L + 1):
        xs = [corr(l, D[c][l]) for c in D if l in D[c] and clean(D[c][l], l)]
        if len(xs) >= 5:
            lap_med[l] = float(np.median(xs))
    ref_laps = sorted(lap_med)[-3:]
    field_ref = float(np.median([lap_med[l] for l in ref_laps])) if ref_laps else None
    # Only the current stint keeps the driver's own compound; after a stop everyone can pick the same
    # tyre, so later stints use one common degradation (the most durable dry compound seen). Otherwise
    # a driver who already switched to hards looks ~15 s better than leaders still on mediums, as if
    # they would stay on mediums after their stop (Miami 2026 lap 11).
    # The hardest dry compound seen, by compound order, not the smallest fitted value: a thinly
    # sampled compound can fit ~0 s/lap (Australia 2026 mediums: 0.00-0.02 vs hards 0.047), which made
    # every extra stop look free.
    # Dry compounds without clean laps yet borrow their prior, scaled by how the fitted compounds
    # compare with theirs. Otherwise a fresh hard runs on the bare prior (0.04) while everyone else's
    # later stints use a measured 0.10 (Austria 2026 lap 13: Hamilton looked able to do 58 laps).
    ratios = [deg[c] / DEG_PRIOR[c] for c in DEG_PRIOR if c in deg]
    scale = float(np.clip(np.median(ratios), 0.3, 3.0)) if ratios else 1.0
    deg = {**{c: v * scale for c, v in DEG_PRIOR.items()}, **deg}
    deg_next = deg["HARD"]
    st = []
    for c in running:
        r = D[c][L]
        comp = r["compound"]
        pitting = r["pin"] != "None"
        age = 0 if pitting else r["life"]
        comps_used = {D[c][l]["compound"] for l in D[c] if l <= L}
        cl = [(l, D[c][l]) for l in sorted(D[c]) if l in lap_med and clean(D[c][l], l)][-5:]
        base = (field_ref + float(np.median([corr(l, x) - lap_med[l] for l, x in cl]))
                if cl else None)
        d_cur = deg.get(comp, DEG_PRIOR.get(comp, 0.06))
        n_min = 0
        if R <= 0:
            need = 0
        else:
            if MAX_STINT:                      # hard limit set by Pirelli
                n_min = max(0, math.ceil((R - max(0, MAX_STINT - age)) / MAX_STINT))
            if not pitting and len(comps_used) < 2:
                n_min = max(n_min, 1)          # two dry compounds are mandatory
            need = choose_stops(age, R, n_min, d_cur, deg_next)
        st.append(dict(c=c, r=r, gap=r["sesT"] - lead_t + (OUTLAP_SHARE if pitting else 0.0),
                       raw_gap=r["sesT"] - lead_t, base=base, deg=d_cur,
                       age=age, need=need, need_min=n_min, stops_done=sum(1 for l in D[c] if l <= L and D[c][l]["pin"] != "None")))
    known = [s["base"] for s in st if s["base"] is not None]
    fill = (float(np.median(known)) + 1.0) if known else 90.0
    for s in st:
        if s["base"] is None:
            s["base"] = fill
    # deterministic projection of the remaining laps (fuel term is the same for all, so dropped)
    N = len(st)
    cum = np.zeros((N, R + 1))
    first_stop = np.full(N, R + 1)
    for i, s in enumerate(st):
        stop_laps, wear = plan(s["age"], R, s["need"], s["deg"], deg_next)
        if stop_laps:
            first_stop[i] = stop_laps[0]
        cum[i] = s["base"] * np.arange(R + 1) + np.array(wear)
    gap = np.array([s["gap"] for s in st])
    need = np.array([s["need"] for s in st])
    if R == 0:
        p_win = (gap == gap.min()).astype(float)
        p_pod = np.array([1.0 if (num(s["r"]["pos"]) or 99) <= 3 else 0.0 for s in st])
    else:
        S = args.sims
        dp = rng.normal(0, SIG_PACE, (S, N))
        z = rng.normal(0, 1, (S, N))
        stopn = rng.normal(0, SIG_STOP, (S, N)) * np.sqrt(np.maximum(need, 0))
        k_sc = rng.geometric(args.p_sc, S)             # laps from now until a safety car
        total = gap + cum[:, R] + dp * R + SIG_LAP * np.sqrt(R) * z + stopn
        idx = np.where(k_sc <= R)[0]
        if len(idx):
            k = k_sc[idx]
            t_k = gap + cum[:, k].T + dp[idx] * k[:, None] + SIG_LAP * np.sqrt(k)[:, None] * z[idx] * 0.7
            order = np.argsort(np.argsort(t_k, axis=1), axis=1)
            bunched = order * 0.8                      # field bunched behind the SC, ~0.8 s apart
            # a driver whose next stop is still ahead takes it under the SC and saves about half the loss
            sc_stop = (first_stop[None, :] > k[:, None]) & (need[None, :] > 0)
            rest = (cum[:, R][None, :] - cum[:, k].T) - np.where(sc_stop, PIT_LOSS * 0.5, 0)
            rem = (R - k)[:, None]
            total[idx] = (bunched + rest + dp[idx] * rem
                          + SIG_LAP * np.sqrt(rem) * rng.normal(0, 1, (len(idx), N)) + stopn[idx])
        # Passing costs time. A car ahead on the road with no more stops left than you cannot be
        # cleared by the pit cycle, so beating it means an on-track pass. One-shot approximation:
        # count such cars you end up beating and add OVERTAKE seconds for each.
        road = gap                                   # road order after this lap's pit exits
        must_pass = (road[None, :] < road[:, None]) & (need[None, :] <= need[:, None])   # [i, j]
        passes = ((total[:, :, None] < total[:, None, :]) & must_pass[None]).sum(axis=2)
        total = total + OVERTAKE * passes
        p_win = np.bincount(np.argmin(total, axis=1), minlength=N) / S
        p_pod = (np.argsort(np.argsort(total, axis=1), axis=1) < 3).mean(axis=0)
    for i, s in enumerate(st):
        r = s["r"]
        m = drivers_meta.get(s["c"], {})
        out_rows.append(dict(
            lap=L, driver=s["c"], name=f'{m.get("fn", "")} {m.get("ln", "")}'.strip() or s["c"],
            team=m.get("team", ""), color="#" + m.get("tc", "888888"), pos=r["pos"],
            gap=round(s["raw_gap"], 3), compound=r["compound"], tyre_age=r["life"], stint=r["stint"],
            stops_done=s["stops_done"], pit_in=r["pin"] != "None",
            track="VSC" if ("6" in r["status"] or "7" in r["status"]) else ("SC" if "4" in r["status"] else "Green"),
            pace=round(s["base"], 3), stops_left=int(s["need"]), stops_min=int(s["need_min"]),
            p_win=round(float(p_win[i]), 4), p_podium=round(float(p_pod[i]), 4)))
    top = sorted(zip([s["c"] for s in st], p_win), key=lambda x: -x[1])[:3]
    print(L, " ".join(f"{c}:{p:.2f}" for c, p in top), file=sys.stderr)

meeting = info.get("session_info", {}).get("Meeting", {})
meta = {
    "race": meeting.get("Name", ""),
    "circuit": meeting.get("Circuit", {}).get("ShortName", ""),
    "date": info.get("session_info", {}).get("StartDate", "")[:10],
    "total_laps": TOTAL_LAPS,
    "sims": args.sims,
    "pit_loss": round(PIT_LOSS, 1),
    "pit_note": pit_note,
    "max_stint": MAX_STINT,
    "p_sc": args.p_sc,
}
json.dump({"meta": meta, "rows": out_rows}, open(args.out_file, "w"), separators=(",", ":"))
print(f"{len(out_rows)} rows, pit loss {pit_note}", file=sys.stderr)
