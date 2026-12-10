/*
 * F1 Replay: peluang menang lap demi lap. Tanpa dependensi.
 *
 * Pemakaian:
 *   <div class="f1r" data-src="/f1/qatar-2026/data.json" data-refresh="10"> …markup komponen… </div>
 *   - data-src     : URL JSON {meta, columns, rows} (hasil tools/export_data.py)
 *   - data-refresh : (opsional) ambil ulang data tiap N detik, untuk balapan yang sedang berjalan
 *   - data-timing  : (opsional) URL JSON timing (hasil tools/export_timing.py) untuk panel
 *                    "Lap & sektor tercepat" dan "Analisis strategi tim"
 *   Tanpa data-src, data diambil dari window.F1R_DATA (dan window.F1R_TIMING).
 *   Dari kode lain: F1Replay.mount(element, data, null, timing) atau F1Replay.load(element).
 */
(function () {
  'use strict';

  const COMP = { SOFT: '#DA291C', MEDIUM: '#FFD12E', HARD: '#EDEDED', INTERMEDIATE: '#43B02A', WET: '#0067AD', UNKNOWN: '#6b7380' };
  const CLET = { SOFT: 'S', MEDIUM: 'M', HARD: 'H', INTERMEDIATE: 'I', WET: 'W', UNKNOWN: '?' };
  const CNAME = { SOFT: 'Soft', MEDIUM: 'Medium', HARD: 'Hard', INTERMEDIATE: 'Intermediate', WET: 'Wet', UNKNOWN: 'Ban tidak diketahui' };
  const NEUTRAL_NAME = { VSC: 'Virtual Safety Car', SC: 'Safety Car' };
  const NS = 'http://www.w3.org/2000/svg';
  const RED = '#e10600';
  const AMBER = '#ffb400';

  const pct = (p) => (p > 0 && p < 0.005 ? '<1%' : Math.round(p * 100) + '%');
  const f3 = (v) => (+v).toFixed(3);
  const clamp = (v, a, b) => Math.max(a, Math.min(b, v));
  const lastName = (n) => String(n || '').trim().split(/\s+/).slice(-1)[0];

  function svgEl(tag, attrs, parent) {
    const e = document.createElementNS(NS, tag);
    for (const k in attrs) e.setAttribute(k, attrs[k]);
    if (parent) parent.appendChild(e);
    return e;
  }
  function htmlEl(tag, cls, text) {
    const e = document.createElement(tag);
    if (cls) e.className = cls;
    if (text != null) e.textContent = text;
    return e;
  }
  function scale(d0, d1, r0, r1) { return (v) => r0 + ((v - d0) / (d1 - d0 || 1)) * (r1 - r0); }
  function ticks(min, max, n) {
    const step0 = (max - min) / n;
    const p = Math.pow(10, Math.floor(Math.log10(step0)));
    const s = [1, 2, 5, 10].map((m) => m * p).find((v) => v >= step0);
    const out = [];
    for (let v = Math.ceil(min / s) * s; v <= max + 1e-9; v += s) out.push(Math.round(v * 1e6) / 1e6);
    return out;
  }
  function placeTip(tip, box, px, py) {
    tip.style.display = 'block';
    const tw = tip.offsetWidth;
    tip.style.left = (px + 16 + tw > box.clientWidth ? Math.max(0, px - 16 - tw) : px + 16) + 'px';
    tip.style.top = Math.max(0, py) + 'px';
  }
  function push(map, key, val) {
    if (!map.has(key)) map.set(key, []);
    map.get(key).push(val);
  }

  /* ---------------- data ---------------- */
  function prepare(raw) {
    const M = raw.meta || {};
    const cols = raw.columns;
    const rows = raw.rows.map((a) => {
      const o = {};
      for (let i = 0; i < cols.length; i++) o[cols[i]] = a[i];
      return o;
    });
    const byLap = new Map();
    const byDrv = new Map();
    rows.forEach((r) => { push(byLap, r.lap, r); push(byDrv, r.driver, r); });
    byLap.forEach((a) => a.sort((x, y) => x.pos - y.pos));
    byDrv.forEach((a) => a.sort((x, y) => x.lap - y.lap));
    const laps = Array.from(byLap.keys()).sort((a, b) => a - b);
    const maxLap = laps.length ? laps[laps.length - 1] : 1;
    const total = Math.max(M.total_laps || maxLap, maxLap);
    const finished = maxLap >= total;

    // classification: FIA classifies a car that covered 90% of the distance
    const minLaps = Math.floor(0.9 * total);
    const final = [];
    byDrv.forEach((a, code) => {
      const last = a[a.length - 1];
      const classified = finished ? last.lap >= minLaps : last.lap === maxLap;
      final.push({
        code, name: last.name, short: lastName(last.name), team: last.team, color: last.color,
        lastLap: last.lap, pos: classified ? last.pos : null, out: !classified,
        // finish tapi tertinggal lap: datanya berhenti sebelum lap terakhir pemimpin
        lapsDown: classified && finished ? maxLap - last.lap : 0,
      });
    });
    final.sort((a, b) => (a.pos == null ? 99 : a.pos) - (b.pos == null ? 99 : b.pos) || b.lastLap - a.lastLap);
    const info = new Map(final.map((f) => [f.code, f]));
    const winner = finished ? final.find((f) => f.pos === 1) || null : null;

    const favByLap = new Map();
    laps.forEach((L) => favByLap.set(L, byLap.get(L).reduce((b, r) => (r.p_win > b.p_win ? r : b))));

    let lock = null;
    if (winner) {
      const wl = byDrv.get(winner.code);
      for (let i = wl.length - 1; i >= 0; i--) { if (wl[i].p_win > 0.5) lock = wl[i].lap; else break; }
    }

    // safety-car / VSC periods, from the leader's laps
    const neutral = [];
    laps.forEach((L) => {
      const t = byLap.get(L)[0].track;
      if (t === 'Green') return;
      const prev = neutral[neutral.length - 1];
      if (prev && prev.kind === t && prev.to === L - 1) prev.to = L;
      else neutral.push({ kind: t, from: L, to: L });
    });

    const peak = (k) => Math.max(0, ...byDrv.get(k).filter((r) => r.lap >= 2).map((r) => r.p_win));
    const plotted = Array.from(byDrv.keys()).filter((k) => peak(k) >= 0.03).sort((a, b) => peak(b) - peak(a));
    const teams = new Set();
    const dashed = new Set();
    plotted.forEach((k) => {
      const t = info.get(k).team;
      if (teams.has(t)) dashed.add(k); else teams.add(t);
    });

    // key moments
    const moments = [];
    let prevLeader = null, prevFav = null;
    laps.forEach((L) => {
      const rs = byLap.get(L), leader = rs[0].driver, fav = favByLap.get(L).driver;
      if (prevLeader && leader !== prevLeader)
        moments.push({ lap: L, color: info.get(leader).color, text: info.get(leader).short + ' mengambil alih pimpinan' });
      if (L >= 2 && prevFav && fav !== prevFav)
        moments.push({ lap: L, color: info.get(fav).color, text: 'Model kini menjagokan ' + info.get(fav).short + ' (' + pct(favByLap.get(L).p_win) + ')' });
      prevLeader = leader;
      prevFav = fav;
    });
    neutral.forEach((n) => moments.push({ lap: n.from, color: AMBER, text: (NEUTRAL_NAME[n.kind] || n.kind) + ' keluar' + (n.to > n.from ? ' (lap ' + n.from + '–' + n.to + ')' : ' (1 lap)') }));
    final.filter((f) => f.pos && f.pos <= 3).forEach((f) => {
      byDrv.get(f.code).filter((r) => r.pit_in).forEach((r) => moments.push({ lap: r.lap, color: f.color, text: f.short + ' masuk pit' }));
    });
    if (lock) moments.push({ lap: lock, color: winner.color, text: 'Mulai lap ini, ' + winner.short + ' tidak pernah lagi di bawah 50%' });
    moments.sort((a, b) => a.lap - b.lap);

    return { M, byLap, byDrv, laps, maxLap, total, finished, final, info, winner, favByLap, lock, neutral, plotted, dashed, moments };
  }

  /* ---------------- timing: lap/sektor tercepat & strategi tim ---------------- */
  const PURPLE = '#b44dff';
  const TKEYS = ['time', 's1', 's2', 's3'];
  const TLABEL = { time: 'Lap', s1: 'Sektor 1', s2: 'Sektor 2', s3: 'Sektor 3' };
  const TSHORT = { time: 'Lap', s1: 'S1', s2: 'S2', s3: 'S3' };
  const fmtLap = (v) => {
    if (v == null) return '—';
    const m = Math.floor(v / 60), s = v - m * 60;
    return m ? m + ':' + (s < 10 ? '0' : '') + s.toFixed(3) : s.toFixed(3);
  };
  const fmtId = (v, d) => (+v).toLocaleString('id-ID', { minimumFractionDigits: d, maximumFractionDigits: d });
  const signed = (v, d) => (v > 0 ? '+' : v < 0 ? '−' : '±') + fmtId(Math.abs(v), d);
  const isNeutral = (status) => /[4567]/.test(status || '');
  const median = (a) => {
    if (!a.length) return null;
    const s = a.slice().sort((x, y) => x - y), m = s.length >> 1;
    return s.length % 2 ? s[m] : (s[m - 1] + s[m]) / 2;
  };

  // eliminasi Gauss untuk sistem kecil; null bila singular
  function solve(A, b) {
    const n = b.length, M = A.map((row, i) => row.concat(b[i]));
    for (let c = 0; c < n; c++) {
      let p = c;
      for (let r = c + 1; r < n; r++) if (Math.abs(M[r][c]) > Math.abs(M[p][c])) p = r;
      if (Math.abs(M[p][c]) < 1e-6) return null;
      [M[c], M[p]] = [M[p], M[c]];
      for (let r = 0; r < n; r++) {
        if (r === c) continue;
        const f = M[r][c] / M[c][c];
        for (let k = c; k <= n; k++) M[r][k] -= f * M[c][k];
      }
    }
    return M.map((row, i) => row[n] / row[i]);
  }

  function prepareTiming(raw, D) {
    if (!raw || !raw.rows || !raw.track || !raw.track.points) return null;
    const cols = raw.columns;
    const rows = raw.rows.map((a) => {
      const o = {};
      for (let i = 0; i < cols.length; i++) o[cols[i]] = a[i];
      return o;
    });
    const byLap = new Map(), byDrv = new Map(), atMap = new Map();
    rows.forEach((r) => { push(byLap, r.lap, r); push(byDrv, r.driver, r); atMap.set(r.driver + '|' + r.lap, r); });
    byLap.forEach((a) => a.sort((x, y) => (x.pos == null ? 99 : x.pos) - (y.pos == null ? 99 : y.pos)));
    byDrv.forEach((a) => a.sort((x, y) => x.lap - y.lap));
    const at = (code, L) => atMap.get(code + '|' + L);
    const laps = Array.from(byLap.keys()).sort((a, b) => a - b);
    const maxLap = laps.length ? laps[laps.length - 1] : 1;

    const info = new Map();
    (raw.drivers || []).forEach((d) => {
      const m = D && D.info.get(d.code);
      info.set(d.code, { code: d.code, name: d.name, short: lastName(d.name), team: d.team || (m && m.team) || '', color: (m && m.color) || d.color || '#888' });
    });
    byDrv.forEach((_, code) => { if (!info.has(code)) info.set(code, { code, name: code, short: code, team: '', color: '#888' }); });

    // tercepat di tiap lap + rekor balapan sampai lap itu
    const perLap = new Map(), recAt = new Map(), rec = {};
    laps.forEach((L) => {
      const o = {};
      TKEYS.forEach((k) => {
        let b = null;
        byLap.get(L).forEach((r) => {
          const v = r[k];
          if (v == null || r.deleted) return;
          if (!b || v < b.v) b = { code: r.driver, v, lap: L, r };
        });
        if (b && (!rec[k] || b.v < rec[k].v)) { rec[k] = b; b.rec = true; }
        o[k] = b;
      });
      perLap.set(L, o);
      recAt.set(L, Object.assign({}, rec));
    });

    // lap bersih: bukan lap 1, bukan in/out lap, bendera hijau penuh (juga lap sebelumnya), <107% rekor saat itu
    byDrv.forEach((a) => a.forEach((r, i) => {
      const p = a[i - 1], best = recAt.get(r.lap).time;
      r.clean = r.lap >= 2 && r.time != null && !r.deleted && !r.pit_in && !r.pit_out &&
        r.status === '1' && (!p || p.status === '1') && !!best && r.time < best.v * 1.07;
    }));

    // pit stop dan duel strategi
    const stops = [];
    byDrv.forEach((a, code) => a.forEach((r) => {
      if (!r.pit_in) return;
      const out = at(code, r.lap + 1);
      stops.push({ code, lap: r.lap, lane: out ? out.pit_lane : null, neutral: isNeutral(r.status) || (out && isNeutral(out.status)) });
    }));
    const duels = [], seen = new Set();
    stops.forEach((s) => {
      const B = s.lap - 1, me = at(s.code, B);
      if (!me || me.pos == null || me.ses_t == null) return;
      [me.pos - 1, me.pos + 1].forEach((p) => {
        const rv = (byLap.get(B) || []).find((r) => r.pos === p);
        if (!rv || rv.ses_t == null) return;
        const gap = Math.abs(rv.ses_t - me.ses_t);
        if (gap > 3.5) return;
        const o = stops.find((t) => t.code === rv.driver && t.lap > s.lap && t.lap <= s.lap + 8);
        if (!o) return;
        const key = [s.code, s.lap, o.code, o.lap].join('|');
        if (seen.has(key)) return;
        seen.add(key);
        const C = o.lap + 1, a1 = at(s.code, C), b1 = at(o.code, C);
        if (!a1 || !b1 || a1.pos == null || b1.pos == null) return;
        const aheadBefore = me.pos < rv.pos, aheadAfter = a1.pos < b1.pos;
        const kind = !aheadBefore ? (aheadAfter ? 'undercut' : 'undercut-fail') : (aheadAfter ? 'cover' : 'overcut');
        duels.push({
          first: s.code, firstLap: s.lap, second: o.code, secondLap: o.lap, resolved: C, gap, kind,
          winner: kind === 'undercut' || kind === 'cover' ? s.code : o.code,
          neutral: s.neutral || o.neutral,
        });
      });
    });
    duels.sort((a, b) => a.resolved - b.resolved || a.firstLap - b.firstLap);

    // tim, urutan awal mengikuti klasemen akhir model (kalau ada)
    const teamOf = new Map();
    info.forEach((f) => { if (!teamOf.has(f.team)) teamOf.set(f.team, []); teamOf.get(f.team).push(f.code); });

    // ---- tertinggal lap ----
    // waktu pemimpin melintasi garis di akhir tiap lap = ses_t paling kecil di lap itu
    const leaderT = new Map();
    laps.forEach((L) => {
      let m = null;
      byLap.get(L).forEach((r) => { if (r.ses_t != null && (m == null || r.ses_t < m)) m = r.ses_t; });
      leaderT.set(L, m);
    });
    // jumlah lap yang sudah diselesaikan pemimpin di atas lap L sebelum mobil ini menyelesaikan lap L
    function lapsDown(code, L) {
      const r = at(code, L);
      if (!r || r.ses_t == null) return 0;
      let k = 0;
      while (leaderT.get(L + k + 1) != null && leaderT.get(L + k + 1) <= r.ses_t) k++;
      return k;
    }
    // finish (terklasifikasi) menurut model; tanpa data model: menempuh ≥ 90% jarak
    const finisher = (code) => {
      const f = D && D.info.get(code);
      if (f) return !f.out;
      const a = byDrv.get(code);
      return !!a && a[a.length - 1].lap >= Math.floor(0.9 * maxLap);
    };
    // lap tertinggal untuk finisher yang belum punya baris di lap L
    const finDown = (code, L) => {
      const a = byDrv.get(code), last = a[a.length - 1];
      return Math.max(lapsDown(code, last.lap), L - last.lap);
    };

    // ---- peta sirkuit ----
    const P = raw.track.points; // [x, y, jarak, waktu ref]
    const len = raw.track.length || P[P.length - 1][2];
    const refT = P[P.length - 1][3];
    function bsearch(idx, v) {
      let lo = 0, hi = P.length - 1;
      while (hi - lo > 1) { const m = (lo + hi) >> 1; if (P[m][idx] <= v) lo = m; else hi = m; }
      return lo;
    }
    function atDist(d) {
      d = ((d % len) + len) % len;
      const i = bsearch(2, d), a = P[i], b = P[Math.min(i + 1, P.length - 1)];
      const f = clamp((d - a[2]) / ((b[2] - a[2]) || 1), 0, 1);
      return [a[0] + (b[0] - a[0]) * f, a[1] + (b[1] - a[1]) * f];
    }
    // posisi menurut fraksi waktu lap (memperhitungkan tikungan lambat)
    function distAtFrac(f) {
      const t = (((f % 1) + 1) % 1) * refT;
      const i = bsearch(3, t), a = P[i], b = P[Math.min(i + 1, P.length - 1)];
      const k = clamp((t - a[3]) / ((b[3] - a[3]) || 1), 0, 1);
      return a[2] + (b[2] - a[2]) * k;
    }
    // progres tiap mobil (lap + fraksi) saat pemimpin melintasi garis finish di akhir lap L
    function carProgress(L) {
      const rs = byLap.get(L) || [];
      const lead = rs.reduce((b, r) => (r.ses_t != null && (!b || r.ses_t < b.ses_t) ? r : b), null);
      const out = new Map();
      if (!lead) return out;
      rs.forEach((r) => {
        if (r.ses_t == null) return;
        const g = r.ses_t - lead.ses_t, own = r.time || lead.time || refT;
        out.set(r.driver, { prog: L - g / own, gap: g, r, down: lapsDown(r.driver, L) });
      });
      // mobil yang tertinggal lap dan belum menyelesaikan lap L: posisinya dari baris terakhirnya
      byDrv.forEach((a, code) => {
        const last = a[a.length - 1];
        if (out.has(code) || !finisher(code) || last.lap >= L || L - last.lap > 3 || last.ses_t == null) return;
        const own = last.time || lead.time || refT;
        out.set(code, { prog: last.lap - (last.ses_t - lead.ses_t) / own, gap: null, r: last, down: finDown(code, L) });
      });
      return out;
    }

    return { rows, byLap, byDrv, at, laps, maxLap, info, perLap, recAt, stops, duels, teamOf, track: raw.track, P, len, atDist, distAtFrac, carProgress, lapsDown, finisher, finDown };
  }

  // efek bahan bakar (bersama) + degradasi per compound, dari lap bersih sampai lap L
  function degModel(T, L) {
    const comps = ['SOFT', 'MEDIUM', 'HARD'];
    const X = [], Y = [];
    T.byDrv.forEach((a) => {
      const c = a.filter((r) => r.clean && r.lap <= L);
      if (c.length < 4) return;
      const xs = c.map((r) => [r.lap].concat(comps.map((k) => (r.compound === k ? r.life : 0))));
      const mx = xs[0].map((_, j) => xs.reduce((s, x) => s + x[j], 0) / xs.length);
      const my = c.reduce((s, r) => s + r.time, 0) / c.length;
      xs.forEach((x, i) => { X.push(x.map((v, j) => v - mx[j])); Y.push(c[i].time - my); });
    });
    if (Y.length < 30) return null;
    const used = [0, 1, 2, 3].filter((j) => j === 0 || X.filter((x) => Math.abs(x[j]) > 1e-9).length >= 8);
    const A = used.map((i) => used.map((j) => X.reduce((s, x) => s + x[i] * x[j], 0)));
    const b = used.map((i) => X.reduce((s, x, k) => s + x[i] * Y[k], 0));
    const beta = solve(A, b);
    if (!beta) return null;
    const out = { fuel: beta[0], deg: {} };
    used.forEach((j, i) => { if (j) out.deg[comps[j - 1]] = beta[i]; });
    return out.fuel < -0.2 || out.fuel > 0.05 ? null : out;
  }

  // degradasi satu tim per compound, efek bahan bakar dari model global.
  // Selama datanya sedikit, nilai ditarik ke degradasi rata-rata semua tim (prior seberat PRIOR_SXX).
  const PRIOR_SXX = 80;
  function teamDeg(T, codes, L, model) {
    const fuel = model.fuel;
    const acc = {};
    codes.forEach((code) => {
      const groups = new Map();
      (T.byDrv.get(code) || []).forEach((r) => { if (r.clean && r.lap <= L) push(groups, r.stint, r); });
      groups.forEach((g) => {
        if (g.length < 3) return;
        const c = g[0].compound;
        const ys = g.map((r) => r.time - fuel * r.lap), xs = g.map((r) => r.life);
        const my = ys.reduce((s, v) => s + v, 0) / ys.length, mx = xs.reduce((s, v) => s + v, 0) / xs.length;
        const a = acc[c] || (acc[c] = { sxy: 0, sxx: 0, n: 0 });
        xs.forEach((x, i) => { a.sxy += (x - mx) * (ys[i] - my); a.sxx += (x - mx) * (x - mx); a.n++; });
      });
    });
    const out = {};
    Object.keys(acc).forEach((c) => {
      const a = acc[c], g = model.deg[c];
      if (a.n < 6 || a.sxx <= 0) return;
      out[c] = g == null ? a.sxy / a.sxx : (a.sxy + PRIOR_SXX * g) / (a.sxx + PRIOR_SXX);
    });
    return out;
  }

  function stintsOf(T, code, L) {
    const runs = [];
    (T.byDrv.get(code) || []).forEach((r) => {
      if (r.lap > L) return;
      const last = runs[runs.length - 1];
      if (last && last.stint === r.stint) { last.to = r.lap; if (r.clean) last.clean.push(r.time); }
      else runs.push({ stint: r.stint, compound: r.compound, from: r.lap, to: r.lap, life0: r.life, clean: r.clean ? [r.time] : [] });
    });
    return runs;
  }

  function ink(hex) {
    const h = String(hex || '').replace('#', '');
    if (h.length < 6) return '#fff';
    const [r, g, b] = [0, 2, 4].map((i) => parseInt(h.slice(i, i + 2), 16) / 255);
    return 0.2126 * r + 0.7152 * g + 0.0722 * b > 0.55 ? '#0b0d11' : '#fff';
  }

  const DUEL = {
    undercut: { tag: 'Undercut berhasil', cls: 'is-ok', text: (F, Sx, d) => F + ' pit lebih dulu di L' + d.firstLap + ' dan berhasil keluar di depan ' + Sx + ', yang baru pit di L' + d.secondLap + '.' },
    'undercut-fail': { tag: 'Undercut gagal', cls: 'is-bad', text: (F, Sx, d) => F + ' pit lebih dulu di L' + d.firstLap + ', tetapi tetap di belakang ' + Sx + ' yang pit di L' + d.secondLap + '.' },
    overcut: { tag: 'Overcut berhasil', cls: 'is-ok', text: (F, Sx, d) => Sx + ' bertahan di lintasan sampai L' + d.secondLap + ' dan keluar di depan ' + F + ', yang sudah pit di L' + d.firstLap + '.' },
    cover: { tag: 'Posisi aman', cls: 'is-mid', text: (F, Sx, d) => F + ' pit lebih dulu di L' + d.firstLap + ' untuk menutup peluang undercut dan tetap di depan ' + Sx + ' (pit L' + d.secondLap + ').' },
  };

  function timingView(T, ctx) {
    const { q, on, S, D, jump } = ctx;
    const reduce = window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches;
    const colorOf = (code) => (T.info.get(code) || {}).color || '#888';
    const shortOf = (code) => (T.info.get(code) || {}).short || code;
    let lastLap = null, anim = 0;

    /* ---- peta sirkuit ---- */
    const box = q('trackmap');
    const svg = box && box.querySelector('svg');
    const tip = box && box.querySelector('.f1r-tip');
    const tr = T.track, PAD = 70;
    const secEls = [], dots = new Map();
    let carLayer = null;
    const line = (pts) => pts.map((p, i) => (i ? 'L' : 'M') + p[0].toFixed(1) + ',' + p[1].toFixed(1)).join('');
    function tick(d, half, cls, parent) {
      const p = T.atDist(d), p2 = T.atDist(d + 12);
      const dx = p2[0] - p[0], dy = p2[1] - p[1], n = Math.hypot(dx, dy) || 1;
      const nx = -dy / n, ny = dx / n;
      return svgEl('line', { x1: p[0] - nx * half, y1: p[1] - ny * half, x2: p[0] + nx * half, y2: p[1] + ny * half, class: cls }, parent);
    }
    if (svg) {
      svg.replaceChildren();
      svg.setAttribute('viewBox', [-PAD, -PAD, tr.w + 2 * PAD, tr.h + 2 * PAD].join(' '));
      svgEl('path', { d: line(T.P) + 'Z', class: 'f1r-trk-base' }, svg);
      const secD = [0].concat(tr.sectors, [T.len]);
      const badgeLayer = svgEl('g', {}, svg);
      for (let i = 0; i < 3; i++) {
        const a = secD[i], b = secD[i + 1];
        const pts = [T.atDist(a)];
        T.P.forEach((p) => { if (p[2] > a && p[2] < b) pts.push(p); });
        pts.push(T.atDist(b));
        const d = line(pts);
        const glow = svgEl('path', { d, class: 'f1r-trk-glow' }, svg);
        const path = svgEl('path', { d, class: 'f1r-trk-sec' }, svg);
        // lingkaran S1–S3 di sisi luar lintasan (menjauhi titik tengah peta), supaya tidak tertutup mobil
        const md = (a + b) / 2, m = T.atDist(md), m2 = T.atDist(md + 12);
        const tx = m2[0] - m[0], ty = m2[1] - m[1], tn = Math.hypot(tx, ty) || 1;
        let nx = -ty / tn, ny = tx / tn;
        if (nx * (m[0] - tr.w / 2) + ny * (m[1] - tr.h / 2) < 0) { nx = -nx; ny = -ny; }
        const bx = m[0] + nx * 58, by = m[1] + ny * 58;
        svgEl('line', { x1: m[0], y1: m[1], x2: bx, y2: by, class: 'f1r-trk-lead' }, badgeLayer);
        const bg = svgEl('g', { transform: 'translate(' + bx.toFixed(1) + ',' + by.toFixed(1) + ')', class: 'f1r-trk-badge' }, badgeLayer);
        const circle = svgEl('circle', { r: 27 }, bg);
        const text = svgEl('text', { 'text-anchor': 'middle', dy: '0.36em' }, bg);
        text.textContent = 'S' + (i + 1);
        secEls.push({ glow, path, circle, text });
      }
      svg.appendChild(badgeLayer);
      tr.sectors.forEach((d) => tick(d, 26, 'f1r-trk-tick', svg));
      tick(0, 34, 'f1r-trk-sf', svg);
      const sf = T.atDist(0);
      svgEl('text', { x: sf[0], y: sf[1] + 62, 'text-anchor': 'middle', class: 'f1r-trk-sflbl' }, svg).textContent = 'START / FINISH';
      (tr.corners || []).forEach((c) => {
        svgEl('text', { x: c.lx, y: c.ly, 'text-anchor': 'middle', dy: '0.35em', class: 'f1r-trk-corner' }, svg).textContent = c.n;
      });
      carLayer = svgEl('g', {}, svg);
      on(svg, 'pointerleave', () => { tip.style.display = 'none'; });
    }
    function makeDot(code) {
      const g = svgEl('g', { class: 'f1r-car' }, carLayer);
      const c = colorOf(code);
      svgEl('circle', { r: 19, fill: c }, g);
      const t = svgEl('text', { 'text-anchor': 'middle', dy: '0.36em', fill: ink(c) }, g);
      const lbl = svgEl('text', { 'text-anchor': 'middle', y: -30, class: 'f1r-car-lbl' }, g);
      lbl.textContent = code;
      const dot = { g, t, lbl, cur: null };
      on(g, 'pointerenter', (ev) => showCarTip(code, ev));
      on(g, 'pointermove', (ev) => showCarTip(code, ev));
      dots.set(code, dot);
      return dot;
    }
    function showCarTip(code, ev) {
      const d = dots.get(code);
      if (!d || !d.cur || !tip) return;
      const r = d.cur.r, f = T.info.get(code);
      tip.replaceChildren();
      const hd = htmlEl('p', null, 'P' + r.pos + ' · ' + f.name);
      hd.style.fontWeight = '700';
      tip.append(hd,
        htmlEl('p', null, r.pos === 1 ? 'Memimpin balapan'
          : d.cur.down > 0 ? 'Tertinggal ' + d.cur.down + ' lap dari pemimpin'
          : '+' + f3(d.cur.gap) + ' dtk dari pemimpin'),
        htmlEl('p', null, (CNAME[r.compound] || r.compound || '?') + ', umur ' + r.life + ' lap' + (r.time ? ' · lap ' + fmtLap(r.time) : '')));
      const b = box.getBoundingClientRect();
      placeTip(tip, box, ev.clientX - b.left, ev.clientY - b.top - 20);
    }
    function setCar(dot, prog) {
      const p = T.atDist(T.distAtFrac(prog));
      dot.g.setAttribute('transform', 'translate(' + p[0].toFixed(1) + ',' + p[1].toFixed(1) + ')');
    }
    function placeCars(L, playing) {
      if (!carLayer) return;
      const now = T.carProgress(L);
      const from = playing && !reduce && lastLap != null && L === lastLap + 1 ? T.carProgress(lastLap) : null;
      cancelAnimationFrame(anim);
      dots.forEach((d, code) => { d.g.style.display = now.has(code) ? '' : 'none'; });
      Array.from(now.entries())
        .sort((a, b) => (b[1].r.pos || 99) - (a[1].r.pos || 99)) // pemimpin digambar paling atas
        .forEach(([code, c]) => {
          const d = dots.get(code) || makeDot(code);
          d.cur = c;
          d.t.textContent = c.r.pos != null ? String(c.r.pos) : '';
          d.lbl.style.display = c.r.pos != null && c.r.pos <= 3 ? '' : 'none';
          d.g.classList.toggle('is-pit', !!(c.r.pit_in || c.r.pit_out));
          carLayer.appendChild(d.g);
          if (!from) setCar(d, c.prog);
        });
      if (!from) return;
      const t0 = performance.now(), dur = 520;
      const step = (t) => {
        const k = Math.min(1, (t - t0) / dur);
        now.forEach((c, code) => {
          const f = from.get(code);
          setCar(dots.get(code), f && Math.abs(c.prog - f.prog) < 2.5 ? f.prog + (c.prog - f.prog) * k : c.prog);
        });
        if (k < 1) anim = requestAnimationFrame(step);
      };
      anim = requestAnimationFrame(step);
    }
    function paintSectors(L) {
      const pl = T.perLap.get(L) || {};
      secEls.forEach((s, i) => {
        const b = pl['s' + (i + 1)];
        const c = b ? colorOf(b.code) : '#3a404c';
        s.path.style.stroke = c;
        s.glow.style.display = b && b.rec ? '' : 'none';
        s.circle.style.stroke = b && b.rec ? PURPLE : c;
        s.circle.style.fill = b && b.rec ? PURPLE : '#0b0d11';
      });
    }

    /* ---- tabel tercepat ---- */
    const tabBox = q('fl-table');
    const cells = {};
    if (tabBox) {
      tabBox.replaceChildren();
      const t = htmlEl('table', 'f1r-fltab');
      const hr = htmlEl('tr');
      ['', 'Tercepat di lap ini', 'Rekor balapan sejauh ini'].forEach((h) => hr.append(htmlEl('th', null, h)));
      const th = htmlEl('thead');
      th.append(hr);
      const tb = htmlEl('tbody');
      TKEYS.forEach((k) => {
        const row = htmlEl('tr');
        const lab = htmlEl('th', null, TLABEL[k]);
        lab.scope = 'row';
        cells[k] = { lap: htmlEl('td'), rec: htmlEl('td') };
        row.append(lab, cells[k].lap, cells[k].rec);
        tb.append(row);
      });
      t.append(th, tb);
      tabBox.append(t);
    }
    function chip(td, b, extra, purple) {
      td.replaceChildren();
      if (!b) { td.textContent = '—'; return; }
      const s = htmlEl('span', 'f1r-chip' + (purple ? ' is-rec' : ''));
      s.style.setProperty('--c', colorOf(b.code));
      s.append(htmlEl('b', null, b.code), htmlEl('span', null, fmtLap(b.v)));
      td.append(s);
      if (extra) td.append(htmlEl('small', null, extra));
    }
    function renderTable(L) {
      const pl = T.perLap.get(L) || {}, rec = T.recAt.get(L) || {};
      TKEYS.forEach((k) => {
        if (!cells[k]) return;
        const b = pl[k], r = rec[k];
        chip(cells[k].lap, b, b ? (b.rec ? 'rekor baru' : '+' + f3(b.v - r.v)) : '', b && b.rec);
        chip(cells[k].rec, r, r ? 'L' + r.lap + (k === 'time' ? ' · ' + (CLET[r.r.compound] || '?') + ', umur ' + r.r.life : '') : '', true);
      });
      const ideal = q('fl-ideal');
      if (ideal) {
        if (rec.s1 && rec.s2 && rec.s3 && rec.time) {
          const sum = rec.s1.v + rec.s2.v + rec.s3.v;
          ideal.textContent = 'Lap ideal, gabungan tiga sektor terbaik, adalah ' + fmtLap(sum) + ': ' + f3(rec.time.v - sum) + ' dtk lebih cepat dari lap tercepat sejauh ini.';
        } else ideal.textContent = '';
      }
      const top = q('fl-top');
      if (top) {
        top.replaceChildren();
        T.rows.filter((r) => r.lap <= L && r.time != null && !r.deleted)
          .sort((a, b) => a.time - b.time).slice(0, 5)
          .forEach((r, i) => {
            const li = htmlEl('li');
            const s = htmlEl('span', 'f1r-chip' + (i === 0 ? ' is-rec' : ''));
            s.style.setProperty('--c', colorOf(r.driver));
            s.append(htmlEl('b', null, r.driver), htmlEl('span', null, fmtLap(r.time)));
            const tyre = htmlEl('i', 'f1r-tyredot');
            tyre.style.setProperty('--c', COMP[r.compound] || '#888');
            tyre.title = CNAME[r.compound] || r.compound || '';
            li.append(s, htmlEl('span', 'f1r-toplap', 'L' + r.lap), tyre, htmlEl('small', null, 'umur ' + r.life + ' lap'));
            top.append(li);
          });
      }
    }

    /* ---- grid tercepat per lap ---- */
    const grid = q('flgrid');
    const gsvg = grid && grid.querySelector('svg');
    const gtip = grid && grid.querySelector('.f1r-tip');
    let gGeo = null, gCells = [], gCursor = null;
    function drawGrid() {
      if (!gsvg) return;
      gsvg.replaceChildren();
      gCells = [];
      const w = grid.clientWidth;
      if (!w) return;
      const lw = 34, rh = 18, gap = 4, rowsH = TKEYS.length * (rh + gap) - gap;
      grid.style.height = rowsH + 26 + 'px';
      const cw = (w - lw) / D.total;
      gGeo = { lw, cw };
      TKEYS.forEach((k, i) => {
        const y = i * (rh + gap);
        svgEl('text', { x: 0, y: y + rh / 2, dy: '0.35em', class: 'f1r-grid-lbl' }, gsvg).textContent = TSHORT[k];
        for (let L = 1; L <= T.maxLap; L++) {
          const b = (T.perLap.get(L) || {})[k];
          if (!b) continue;
          const x = lw + (L - 1) * cw + 0.5, wd = Math.max(1, cw - 1);
          const g = svgEl('g', {}, gsvg);
          svgEl('rect', { x, y, width: wd, height: rh, rx: Math.min(2, wd / 3), fill: colorOf(b.code) }, g);
          if (b.rec) svgEl('rect', { x, y: y + rh - 5, width: wd, height: 5, fill: PURPLE }, g);
          gCells.push({ g, L });
        }
      });
      ticks(1, D.total, w < 520 ? 4 : 8).forEach((v) => {
        svgEl('text', { x: lw + (v - 0.5) * cw, y: rowsH + 18, 'text-anchor': 'middle' }, gsvg).textContent = String(v);
      });
      gCursor = svgEl('rect', { y: -3, width: cw + 2, height: rowsH + 6, rx: 3, fill: 'none', stroke: RED, 'stroke-width': 2 }, gsvg);
      moveGrid();
    }
    function moveGrid() {
      if (!gGeo) return;
      gCells.forEach((c) => c.g.setAttribute('opacity', c.L <= S.lap ? 1 : 0.2));
      gCursor.setAttribute('x', gGeo.lw + (S.lap - 1) * gGeo.cw - 1);
    }
    const gridLap = (ev) => {
      const px = ev.clientX - gsvg.getBoundingClientRect().left;
      return { px, lap: clamp(Math.floor((px - gGeo.lw) / gGeo.cw) + 1, 1, T.maxLap) };
    };
    on(gsvg, 'pointermove', (ev) => {
      if (!gGeo) return;
      const p = gridLap(ev), pl = T.perLap.get(p.lap) || {};
      gtip.replaceChildren();
      const hd = htmlEl('p', null, 'Lap ' + p.lap);
      hd.style.fontWeight = '700';
      gtip.append(hd);
      TKEYS.forEach((k) => {
        const b = pl[k];
        if (!b) return;
        const ln = htmlEl('p');
        const dot = htmlEl('span', 'f1r-dot');
        dot.style.background = colorOf(b.code);
        ln.append(dot, document.createTextNode(TSHORT[k] + '  ' + b.code + '  ' + fmtLap(b.v) + (b.rec ? '  · rekor' : '')));
        gtip.append(ln);
      });
      placeTip(gtip, grid, p.px, -10);
    });
    on(gsvg, 'pointerleave', () => { gtip.style.display = 'none'; });
    on(gsvg, 'click', (ev) => { if (gGeo) jump(gridLap(ev).lap); });

    /* ---- strategi tim ---- */
    function renderTeams(L) {
      const wrap = q('teams');
      if (!wrap) return;
      const model = degModel(T, L);
      const list = [];
      T.teamOf.forEach((codes, team) => {
        const drv = codes.map((code) => {
          const all = T.byDrv.get(code) || [];
          const row = T.at(code, L), last = all[all.length - 1];
          // tertinggal lap ≠ keluar: finisher tanpa baris di lap L memakai baris terakhirnya
          const lapped = !row && last && last.lap < L && T.finisher(code);
          const cur = row || (lapped ? last : null);
          const runs = stintsOf(T, code, L);
          const stops = T.stops.filter((s) => s.code === code && s.lap <= L);
          return {
            code, cur, first: all[0], runs, stops,
            out: !cur && !!last && last.lap < L,
            down: row ? T.lapsDown(code, L) : lapped ? T.finDown(code, L) : 0,
          };
        }).filter((d) => d.runs.length);
        if (!drv.length) return;
        drv.sort((a, b) => ((a.cur && a.cur.pos) || 99) - ((b.cur && b.cur.pos) || 99));
        const recent = [];
        codes.forEach((c) => (T.byDrv.get(c) || []).forEach((r) => { if (r.clean && r.lap <= L && r.lap > L - 10) recent.push(r.time); }));
        const lanes = [];
        drv.forEach((d) => d.stops.forEach((s) => { if (s.lane != null && s.lap + 1 <= L) lanes.push(s.lane); }));
        const duel = T.duels.filter((x) => x.resolved <= L && (codes.includes(x.first) || codes.includes(x.second)));
        const won = duel.filter((x) => codes.includes(x.winner)).length;
        list.push({
          team, color: colorOf(codes[0]), drv,
          best: Math.min.apply(null, drv.map((d) => (d.cur && d.cur.pos) || 99)),
          pace: recent.length >= 3 ? median(recent) : null,
          lane: lanes.length ? lanes.reduce((s, v) => s + v, 0) / lanes.length : null,
          deg: model ? teamDeg(T, codes, L, model) : null,
          won, lost: duel.length - won,
        });
      });
      list.sort((a, b) => a.best - b.best);
      const fastest = Math.min.apply(null, list.map((t) => (t.pace == null ? Infinity : t.pace)));

      wrap.replaceChildren();
      list.forEach((t) => {
        const card = htmlEl('article', 'f1r-teamcard');
        card.style.setProperty('--c', t.color);
        card.append(htmlEl('h3', null, t.team));
        t.drv.forEach((d) => {
          const row = htmlEl('div', 'f1r-tdrv');
          const topl = htmlEl('div', 'f1r-tdrv-top');
          topl.append(htmlEl('span', 'f1r-tpos', d.cur && d.cur.pos ? 'P' + d.cur.pos : 'OUT'), htmlEl('b', null, d.code), htmlEl('small', null, shortOf(d.code)));
          if (d.cur && d.cur.pos && d.first && d.first.pos) {
            const mv = d.first.pos - d.cur.pos;
            const m = htmlEl('span', 'f1r-tmove' + (mv > 0 ? ' is-up' : mv < 0 ? ' is-down' : ''), mv > 0 ? '▲' + mv : mv < 0 ? '▼' + -mv : '=');
            m.title = 'Perubahan posisi dibanding akhir lap 1 (P' + d.first.pos + ')';
            topl.append(m);
          }
          if (d.down > 0) topl.append(htmlEl('span', 'f1r-tmove f1r-tlap', '+' + d.down + ' lap'));
          const bar = htmlEl('div', 'f1r-stints');
          d.runs.forEach((s) => {
            const n = s.to - s.from + 1;
            const st = htmlEl('span', 'f1r-stint', n >= 4 ? (CLET[s.compound] || '?') + ' ' + n : '');
            st.style.flexGrow = String(n);
            st.style.setProperty('--c', COMP[s.compound] || '#888');
            st.style.color = s.compound === 'SOFT' ? '#fff' : '#111';
            const pace = median(s.clean);
            st.title = (CNAME[s.compound] || s.compound) + ', lap ' + s.from + '–' + s.to + ' (' + n + ' lap' +
              (s.life0 > 1 ? ', ban bekas ' + (s.life0 - 1) + ' lap' : '') + ')' + (pace ? ' · tempo median ' + fmtLap(pace) : '');
            bar.append(st);
          });
          const lastRun = d.runs[d.runs.length - 1].to;
          const rest = D.total - (d.out ? lastRun : L);
          if (rest > 0) { const r = htmlEl('span', 'f1r-stint-rest' + (d.out ? ' is-out' : '')); r.style.flexGrow = String(rest); bar.append(r); }
          const pitTxt = d.stops.length
            ? 'Pit ' + d.stops.map((s) => 'L' + s.lap + (s.lane != null && s.lap + 1 <= L ? ' (' + fmtId(s.lane, 1) + ' dtk' + (s.neutral ? ', VSC/SC' : '') + ')' : '')).join(' · ')
            : d.out ? '' : 'Belum pit';
          const pit = htmlEl('p', 'f1r-tpit', [pitTxt, d.out ? 'berhenti di lap ' + lastRun : ''].filter(Boolean).join(' · '));
          row.append(topl, bar, pit);
          card.append(row);
        });
        const dl = htmlEl('dl', 'f1r-tstats');
        const stat = (k, v, sub) => {
          const dv = htmlEl('div');
          const dd = htmlEl('dd', null, v);
          if (sub) dd.append(htmlEl('small', null, ' ' + sub));
          dv.append(htmlEl('dt', null, k), dd);
          dl.append(dv);
        };
        stat('Tempo 10 lap terakhir', t.pace ? fmtLap(t.pace) : '—', t.pace ? (t.pace === fastest ? 'tercepat' : '+' + f3(t.pace - fastest)) : '');
        const degTxt = t.deg && Object.keys(t.deg).length
          ? ['SOFT', 'MEDIUM', 'HARD'].filter((c) => t.deg[c] != null).map((c) => CLET[c] + ' ' + signed(t.deg[c], 2)).join(' · ')
          : '—';
        stat('Degradasi ban', degTxt, degTxt !== '—' ? 'dtk/lap' : t.deg ? '' : 'menunggu pit stop pertama');
        stat('Rata-rata di pit lane', t.lane != null ? fmtId(t.lane, 1) + ' dtk' : '—');
        stat('Duel pit', t.won + t.lost ? t.won + ' menang · ' + t.lost + ' kalah' : '—');
        card.append(dl);
        wrap.append(card);
      });

      const fuel = q('fuel');
      if (fuel) fuel.textContent = model ? signed(model.fuel, 3) + ' dtk/lap' : 'belum bisa dihitung karena belum ada yang pit';
    }

    function renderDuels(L) {
      const ol = q('duels');
      if (!ol) return;
      ol.replaceChildren();
      const list = T.duels.filter((d) => d.resolved <= L).slice().reverse();
      if (!list.length) { ol.append(htmlEl('li', 'f1r-note', 'Sampai lap ini belum ada duel pit yang tuntas.')); return; }
      list.forEach((d) => {
        const k = DUEL[d.kind];
        const li = htmlEl('li');
        const b = htmlEl('button');
        b.type = 'button';
        const dot = htmlEl('span', 'f1r-mdot');
        dot.style.background = colorOf(d.winner);
        const body = htmlEl('span', null, k.text(shortOf(d.first), shortOf(d.second), d) +
          ' Sebelum pit, jarak mereka ' + fmtId(d.gap, 1) + ' dtk.' + (d.neutral ? ' Salah satu pit dilakukan saat VSC/SC.' : ''));
        b.append(htmlEl('span', 'f1r-mlap', 'L' + d.resolved), dot, htmlEl('span', 'f1r-duel-tag ' + k.cls, k.tag), body);
        on(b, 'click', () => jump(d.resolved));
        li.append(b);
        ol.append(li);
      });
    }

    drawGrid();
    return {
      render(playing) {
        const L = S.lap;
        paintSectors(L);
        placeCars(L, playing);
        renderTable(L);
        moveGrid();
        renderTeams(L);
        renderDuels(L);
        lastLap = L;
      },
      resize: drawGrid,
      destroy() { cancelAnimationFrame(anim); },
    };
  }

  /* ---------------- view ---------------- */
  function mount(root, raw, prev, timing) {
    if (root.__f1r) root.__f1r.destroy();
    const D = prepare(raw);
    const T = prepareTiming(timing, D);
    const q = (k) => root.querySelector('[data-f1="' + k + '"]');
    const setAll = (k, t) => root.querySelectorAll('[data-f1="' + k + '"]').forEach((e) => { e.textContent = t; });
    const cleanup = [];
    const on = (t, ev, fn) => { if (!t) return; t.addEventListener(ev, fn); cleanup.push(() => t.removeEventListener(ev, fn)); };

    const startLap = prev ? (prev.follow ? D.maxLap : prev.lap) : (D.M.start_lap || D.maxLap);
    const S = { lap: clamp(startLap, 1, D.maxLap), timer: null, mode: prev ? prev.mode : 'int', hl: null };

    /* static text */
    const title = D.M.title || D.M.race || 'Balapan F1';
    // nama resmi GP dan sirkuit (dari build_season.py); tanpa itu pakai judul pendek
    setAll('race', D.M.official_name || title);
    setAll('meta', [D.M.circuit_name || (D.M.circuit && 'Sirkuit ' + D.M.circuit), D.M.date_text, D.total + ' lap'].filter(Boolean).join(' · '));
    const flagImg = q('flag'), flagAlt = q('flag-fallback');
    if (flagImg) {
      const ok = typeof D.M.flag === 'string' && /^\/[\w\/.-]+\.svg$/.test(D.M.flag);   // hanya berkas lokal
      const showFlag = (on) => { flagImg.hidden = !on; if (flagAlt) flagAlt.hidden = on; };
      showFlag(ok);
      if (ok) {
        flagImg.onerror = () => showFlag(false);   // mis. pratinjau statis tanpa server
        flagImg.alt = 'Bendera ' + (D.M.country || '');
        flagImg.src = D.M.flag;
      }
    }
    setAll('title', D.finished ? 'Kapan pemenang ' + title + ' mulai terlihat?' : title + ': siapa yang akan menang?');
    setAll('total', String(D.total));
    setAll('win-name', D.winner ? D.winner.name : '—');
    setAll('lock', D.lock == null ? '—' : String(D.lock));
    setAll('sims', (D.M.sims || 0).toLocaleString('id-ID'));
    setAll('pitnote', D.M.pit_note_id || (D.M.pit_loss != null ? D.M.pit_loss + ' dtk' : '—'));
    setAll('maxstint', D.M.max_stint != null ? D.M.max_stint + ' lap (ketentuan Pirelli untuk GP ini)' : 'tidak ada ketentuan khusus untuk GP ini');
    setAll('why-pit', D.M.pit_loss != null ? fmtId(D.M.pit_loss, 1) : '—');
    setAll('psc', D.M.p_sc != null ? (D.M.p_sc * 100).toLocaleString('id-ID') + '%' : '—');
    const ledeDone = q('lede-done');
    if (ledeDone) ledeDone.hidden = !D.winner;
    const live = q('live');
    if (live) live.hidden = !(root.getAttribute('data-refresh') && !D.finished);
    const range = q('range');
    if (range) { range.min = '1'; range.max = String(D.total); }

    /* legend (built once, values updated per lap) */
    const legend = q('legend');
    const legendVals = new Map();
    if (legend) {
      legend.replaceChildren();
      D.plotted.forEach((k) => {
        const f = D.info.get(k);
        const li = htmlEl('li');
        const b = htmlEl('button');
        b.type = 'button';
        b.setAttribute('aria-label', 'Sorot ' + f.name);
        const sw = htmlEl('span', 'f1r-sw');
        sw.style.borderTopColor = f.color;
        sw.style.borderTopStyle = D.dashed.has(k) ? 'dashed' : 'solid';
        const v = htmlEl('b', null, '—');
        b.append(sw, document.createTextNode(k + ' '), v);
        legendVals.set(k, v);
        const hl = (code) => () => { S.hl = code; drawChart(); };
        on(b, 'mouseenter', hl(k));
        on(b, 'focus', hl(k));
        on(b, 'mouseleave', hl(null));
        on(b, 'blur', hl(null));
        li.append(b);
        legend.append(li);
      });
    }

    /* key moments */
    const momentsEl = q('moments');
    const momentItems = [];
    if (momentsEl) {
      momentsEl.replaceChildren();
      D.moments.forEach((m) => {
        const li = htmlEl('li');
        const b = htmlEl('button');
        b.type = 'button';
        const dot = htmlEl('span', 'f1r-mdot');
        dot.style.background = m.color;
        b.append(htmlEl('span', 'f1r-mlap', 'L' + m.lap), dot, htmlEl('span', null, m.text));
        on(b, 'click', () => { setPlaying(false); setLap(m.lap); });
        li.append(b);
        momentsEl.append(li);
        momentItems.push({ li, lap: m.lap });
      });
    }

    /* ---------- timing tower ---------- */
    const ROWH = 34;
    const towerBody = q('tower');
    const rowEls = new Map();
    if (towerBody) towerBody.replaceChildren();
    function buildRow(code) {
      const li = htmlEl('li', 'f1r-row');
      const r = {
        pos: htmlEl('span', 'f1r-pos'),
        team: htmlEl('span', 'f1r-team'),
        code: htmlEl('span', 'f1r-code'),
        codeB: htmlEl('b', null, code),
        name: htmlEl('small'),
        pit: htmlEl('span', 'f1r-pit', 'PIT'),
        gap: htmlEl('span', 'f1r-gap'),
        tyre: htmlEl('span', 'f1r-tyre'),
        tyreI: htmlEl('i'),
        tyreAge: htmlEl('span'),
        win: htmlEl('span', 'f1r-win'),
        winB: htmlEl('b'),
        winBar: htmlEl('i'),
      };
      const f = D.info.get(code);
      r.team.style.background = f.color;
      r.name.textContent = f.short;
      r.code.append(r.codeB, r.pit, r.name);
      r.tyre.append(r.tyreI, r.tyreAge);
      const track = htmlEl('span');
      track.append(r.winBar);
      r.win.append(r.winB, track);
      li.append(r.pos, r.team, r.code, r.gap, r.tyre, r.win);
      li._r = r;
      return li;
    }
    function renderTower() {
      if (!towerBody) return;
      const L = S.lap;
      const rows = D.byLap.get(L) || [];
      const fav = D.favByLap.get(L);
      const here = new Set(rows.map((r) => r.driver));
      const missing = D.final.filter((f) => !here.has(f.code) && f.lastLap < L);
      // Mobil yang tertinggal lap belum punya baris di lap L (data per lap milik pembalap sendiri),
      // jadi pakai baris terakhirnya. Hanya yang tidak terklasifikasi yang DNF/OUT.
      const list = rows.map((r) => ({ code: r.driver, r, down: T ? T.lapsDown(r.driver, L) : 0 }))
        .concat(missing.filter((f) => !f.out).map((f) => {
          const a = D.byDrv.get(f.code);
          return { code: f.code, r: a[a.length - 1], down: f.lapsDown || L - f.lastLap, stale: true };
        }))
        .concat(missing.filter((f) => f.out).map((f) => ({ code: f.code, r: null })));
      const lapTxt = (n) => '+' + n + ' lap';
      towerBody.style.height = list.length * ROWH + 'px';
      const seen = new Set();
      list.forEach((it, i) => {
        seen.add(it.code);
        let li = rowEls.get(it.code);
        if (!li) {
          li = buildRow(it.code);
          rowEls.set(it.code, li);
          li.style.transform = 'translateY(' + i * ROWH + 'px)';
          towerBody.appendChild(li);
        }
        const x = li._r, r = it.r;
        li.hidden = false;
        li.classList.toggle('is-out', !r);
        li.classList.toggle('is-fav', !!(r && fav && fav.driver === it.code));
        x.pos.textContent = r ? String(r.pos) : '—';
        x.pit.hidden = !(r && r.pit_in && !it.stale);
        const ahead = list[i - 1];
        if (!r) x.gap.textContent = D.finished ? 'DNF' : 'OUT';
        else if (i === 0) x.gap.textContent = 'Terdepan';
        else if (S.mode === 'gap') x.gap.textContent = it.down > 0 ? lapTxt(it.down) : '+' + f3(r.gap);
        else if (it.stale) x.gap.textContent = lapTxt(it.down);
        else if (it.down > ahead.down) x.gap.textContent = lapTxt(it.down - ahead.down);
        else x.gap.textContent = '+' + f3(r.gap - ahead.r.gap);
        if (r) {
          const c = COMP[r.compound] || '#888';
          x.tyreI.style.setProperty('--c', c);
          x.tyreI.textContent = CLET[r.compound] || '?';
          x.tyreI.title = CNAME[r.compound] || r.compound;
          x.tyreAge.textContent = String(r.tyre_age);
          x.winB.textContent = pct(r.p_win);
          x.winBar.style.width = (r.p_win * 100).toFixed(1) + '%';
        } else {
          x.tyreI.textContent = '';
          x.tyreAge.textContent = '';
          x.winB.textContent = '—';
          x.winBar.style.width = '0';
        }
        li.style.transform = 'translateY(' + i * ROWH + 'px)';
      });
      rowEls.forEach((li, code) => { if (!seen.has(code)) li.hidden = true; });
    }

    /* ---------- favourite card & text ---------- */
    function renderText() {
      const L = S.lap;
      const rows = D.byLap.get(L) || [];
      const fav = D.favByLap.get(L);
      setAll('lap', String(L));
      if (fav) {
        const f = D.info.get(fav.driver);
        setAll('fav-name', f.name);
        setAll('fav-p', pct(fav.p_win));
        setAll('fav-team', f.team + ' · podium ' + pct(fav.p_podium));
        root.style.setProperty('--fav', f.color);
        const before = (D.byLap.get(L - 1) || []).find((r) => r.driver === fav.driver);
        const delta = q('fav-delta');
        if (delta) {
          delta.classList.remove('is-up', 'is-down');
          if (!before) delta.textContent = 'Lap pertama';
          else {
            const d = Math.round((fav.p_win - before.p_win) * 100);
            delta.textContent = d > 0 ? '▲ naik ' + d + ' poin dari lap ' + (L - 1) : d < 0 ? '▼ turun ' + -d + ' poin dari lap ' + (L - 1) : '= sama seperti lap ' + (L - 1);
            if (d > 0) delta.classList.add('is-up');
            if (d < 0) delta.classList.add('is-down');
          }
        }
        setAll('fav-stops', fav.stops_left === 0 ? 'Tidak perlu lagi' : fav.stops_left + ' kali lagi');
      }
      const lead = rows[0];
      setAll('lead-name', lead ? D.info.get(lead.driver).short : '—');
      setAll('lead-gap', rows[1] ? 'unggul ' + fmtId(rows[1].gap, 1) + ' dtk' : '');
      const flag = q('track');
      if (flag && lead) {
        flag.textContent = lead.track === 'Green' ? 'Bendera hijau' : NEUTRAL_NAME[lead.track] || lead.track;
        flag.classList.toggle('is-neutral', lead.track !== 'Green');
      }
      setAll('left', String(Math.max(0, D.total - L)));
      legendVals.forEach((v, k) => {
        const r = rows.find((x) => x.driver === k);
        v.textContent = r ? pct(r.p_win) : 'out';
      });
      momentItems.forEach((m) => {
        m.li.classList.toggle('is-now', m.lap === L);
        m.li.classList.toggle('is-future', m.lap > L);
      });
      renderWhy(L, rows, fav);
    }

    /* ---------- "bagaimana model menebak": penjelasan favorit di lap ini ---------- */
    const whyText = q('why-text'), whyTable = q('why-table');
    function renderWhy(L, rows, fav) {
      if (!whyText || !whyTable) return;
      whyText.replaceChildren();
      whyTable.replaceChildren();
      if (!fav) { setAll('why-name', '—'); return; }
      const nm = (r) => D.info.get(r.driver).short;
      const F = nm(fav);
      setAll('why-name', F);
      const R = Math.max(0, D.total - L);
      const pit = D.M.pit_loss != null ? D.M.pit_loss : 22;
      const lead = rows[0];
      const byWin = rows.slice().sort((a, b) => b.p_win - a.p_win);
      const rival = byWin.find((r) => r.driver !== fav.driver);
      // lawan utama: pemimpin di lintasan kalau favorit tidak memimpin, selain itu penantang terkuat
      const opp = fav.pos === 1 ? rival : lead;
      const paceKnown = rows.some((r) => Math.abs(r.pace - rows[0].pace) > 1e-6);

      // satu kalimat = potongan teks bergantian biasa / tebal
      const line = (...parts) => {
        const li = htmlEl('li');
        parts.forEach((t, i) => li.append(i % 2 ? htmlEl('b', null, t) : document.createTextNode(t)));
        whyText.append(li);
      };
      const sec = (v) => fmtId(v, 1) + ' dtk';

      // Semua kalimat membandingkan favorit dengan satu lawan yang sama (opp), dan sebuah faktor
      // hanya ditulis kalau pengaruhnya terasa (>= MIN detik). Kalau tidak ada yang berbeda,
      // kalimat penutup menjelaskan apa yang sebenarnya menentukan.
      const MIN = 1.0;
      const O = opp ? nm(opp) : '';
      if (fav.pos === 1) {
        if (!opp) line('', F, ' memimpin balapan.');
        else if (opp.pos === 2) line('', F, ' memimpin balapan, ' + sec(opp.gap) + ' di depan ', O, '.');
        else line('', F, ' memimpin balapan. Penantang terkuat menurut model adalah ', O,
          ' (P' + opp.pos + ', ' + sec(opp.gap) + ' di belakang).');
      } else {
        line('', F, ' ada di P' + fav.pos + ', ' + sec(fav.gap) + ' di belakang pemimpin ', nm(lead), '.' +
          (fav.pit_in ? ' Ia masuk pit di lap ini.' : ''));
      }

      if (R === 0) {
        line('Balapan sudah selesai, jadi peluang menang tinggal mengikuti hasil akhir.');
      } else if (opp) {
        const gapAdv = opp.gap - fav.gap;                                  // + = favorit di depan
        const pitAdv = (opp.stops_left - fav.stops_left) * pit;           // + = favorit lebih sedikit pit
        const paceAdv = paceKnown ? (opp.pace - fav.pace) * R : 0;        // + = favorit lebih cepat
        const est = gapAdv + pitAdv + paceAdv;
        const said = [];

        if (Math.abs(pitAdv) >= MIN) {
          // stop wajib (aturan dua compound / batas stint Pirelli) dibedakan dari stop pilihan strategi
          const few = (k) => (k === 0 ? 'tidak perlu pit lagi' : 'hanya ' + k + ' kali');
          const optional = (r) => (r.stops_min != null ? r.stops_min : r.stops_left) < r.stops_left;
          const verb = (r) => (optional(r) ? 'diperkirakan masih pit ' : 'masih wajib pit ') + r.stops_left + ' kali';
          const why = (r) => (optional(r) ? ' Stop itu bukan kewajiban, tetapi menurut model lebih cepat daripada bertahan dengan ban yang sudah ' +
            r.tyre_age + ' lap.' : '');
          const [more, less] = pitAdv > 0 ? [opp, fav] : [fav, opp];
          line('', nm(more), ' ' + verb(more) + ', sedangkan ', nm(less), ' ' + few(less.stops_left) + '.' + why(more) +
            (pitAdv > 0 ? ' Selisih ini menguntungkan ' + F + ' sekitar ' + sec(pitAdv) + '.'
              : ' Itu membebani ' + F + ' sekitar ' + sec(-pitAdv) + '.'));
          said.push('pit');
        }
        if (!paceKnown) {
          line('Lap bersih belum cukup untuk mengukur pace, jadi sejauh ini yang dihitung baru jarak dan pit stop.');
        } else if (Math.abs(paceAdv) >= MIN) {
          const dp = paceAdv / R;
          line('', F, ' ' + fmtId(Math.abs(dp), 2) + ' dtk per lap ' + (dp > 0 ? 'lebih cepat' : 'lebih lambat') + ' dari ', O,
            '. Dalam ' + R + ' lap tersisa, selisihnya terkumpul jadi sekitar ' + sec(Math.abs(paceAdv)) + '.');
          said.push('pace');
        }
        // umur ban hanya relevan kalau stint ini masih berjalan cukup lama
        const ageGap = opp.tyre_age - fav.tyre_age;
        if (!fav.pit_in && !opp.pit_in && Math.abs(ageGap) >= 5 && R >= 5) {
          const cn = (r) => CNAME[r.compound] || r.compound;
          const [young, old] = ageGap > 0 ? [fav, opp] : [opp, fav];
          line('Ban ', nm(young), ' baru berumur ' + young.tyre_age + ' lap (' + cn(young) + '), sedangkan milik ', nm(old),
            ' sudah ' + old.tyre_age + ' lap (' + cn(old) + '). Untuk sementara ' + nm(young) + ' kehilangan lebih sedikit waktu karena degradasi.');
          said.push('ban');
        }

        // penutup: apa yang menentukan
        if (gapAdv > 0 && !said.includes('pit') && !said.includes('pace')) {
          line((paceKnown ? 'Pit stop dan pace keduanya setara' : 'Sisa pit stop mereka sama') + ', jadi keunggulan ', F,
            ' adalah posisinya: ', O, ' harus menutup ' + sec(gapAdv) + ' dan menyalip di lintasan.');
        } else if (est > 0 && (gapAdv < 0 || said.length)) {
          line('Jika dijumlah, ', F, ' diperkirakan finish sekitar ' + sec(est) + ' di depan ', O, '.');
        } else if (est <= 0) {
          line('Hitungan kasar masih menempatkan ', O, ' sekitar ' + sec(-est) + ' di depan. Keunggulan ', F,
            ' dalam simulasi datang dari hal yang tidak masuk hitungan kasar: degradasi ban, kemungkinan safety car, dan sulitnya menyalip.');
        }

        // SC/VSC hanya disebut kalau ada yang masih harus pit (pit jadi murah) atau favorit memimpin (jarak hilang)
        if (lead && lead.track !== 'Green') {
          const nt = NEUTRAL_NAME[lead.track] || lead.track;
          const pitter = [fav, opp].filter((r) => r.stops_left > 0 && !r.pit_in).map(nm);
          if (pitter.length) line('', nt, ' sedang keluar: pit stop sekarang jauh lebih murah, dan ' + pitter.join(' serta ') + ' masih harus pit.');
          else if (fav.pos === 1) line('', nt, ' sedang keluar, jadi jarak ', F, ' atas lawan-lawannya dirapatkan. Keunggulannya bisa hilang saat restart.');
        }
      }
      if (R > 0) {
        const sims = (D.M.sims || 0).toLocaleString('id-ID');
        line('Dari ' + sims + ' simulasi sisa ' + R + ' lap, ', F, ' menang di ' + pct(fav.p_win) + ' simulasi' +
          (rival ? ', penantang terdekatnya ' + nm(rival) + ' di ' + pct(rival.p_win) : '') + '.');
      }

      // tabel hitungan kasar: favorit sebagai acuan, lalu penantang teratas (+ pemimpin bila belum masuk)
      const pick = byWin.filter((r) => r.driver !== fav.driver).slice(0, 3);
      if (lead && lead.driver !== fav.driver && !pick.includes(lead)) pick.push(lead);
      const thead = htmlEl('thead'), hr = htmlEl('tr');
      ['Pembalap', 'Jarak sekarang', 'Pit tersisa', 'Pace × sisa lap', 'Perkiraan kasar', 'Menang']
        .forEach((t) => hr.append(htmlEl('th', null, t)));
      thead.append(hr);
      const tbody = htmlEl('tbody');
      const sg = (v) => signed(v, 1);
      const addRow = (r, cells) => {
        const tr = htmlEl('tr', r === fav ? 'is-fav' : null);
        const th = htmlEl('th');
        const sw = htmlEl('i', 'f1r-why-sw');
        sw.style.setProperty('--c', D.info.get(r.driver).color);
        th.append(sw, document.createTextNode(nm(r) + ' '), htmlEl('small', null, 'P' + r.pos + ' · ' + r.stops_left + ' pit lagi'));
        tr.append(th);
        cells.forEach((c, i) => tr.append(htmlEl('td', i === cells.length - 2 ? 'f1r-why-sum' : null, c)));
        tbody.append(tr);
      };
      addRow(fav, ['acuan', 'acuan', 'acuan', 'acuan', pct(fav.p_win)]);
      pick.forEach((r) => {
        const g = r.gap - fav.gap;
        const ps = (r.stops_left - fav.stops_left) * pit;
        const pc = paceKnown ? (r.pace - fav.pace) * R : 0;
        addRow(r, [sg(g), sg(ps), paceKnown ? sg(pc) : '—', sg(g + ps + pc), pct(r.p_win)]);
      });
      whyTable.append(thead, tbody);
    }

    /* ---------- win-probability chart ---------- */
    const chartBox = q('chart');
    const chartSvg = chartBox && chartBox.querySelector('svg');
    const chartTip = chartBox && chartBox.querySelector('.f1r-tip');
    let geo = null;
    function drawChart() {
      if (!chartSvg) return;
      chartSvg.replaceChildren();
      const w = chartBox.clientWidth, h = chartBox.clientHeight || 340;
      if (!w) return;
      const mg = { t: 28, r: 16, b: 28, l: 42 };
      const x = scale(1, D.total, mg.l, w - mg.r);
      const y = scale(0, 1, h - mg.b, mg.t);
      geo = { mg, w };
      const g = svgEl('g', {}, chartSvg);
      D.neutral.forEach((n) => {
        const x0 = x(Math.max(1, n.from - 1)), x1 = x(n.to);
        svgEl('rect', { x: x0, y: mg.t, width: Math.max(3, x1 - x0), height: h - mg.t - mg.b, fill: 'rgba(255,180,0,.13)' }, g);
        svgEl('text', { x: (x0 + x1) / 2, y: h - mg.b - 8, 'text-anchor': 'middle', style: 'fill:' + AMBER + ';font-weight:700;font-size:11px' }, g).textContent = n.kind;
      });
      ticks(0, 1, w < 520 ? 2 : 4).forEach((v) => {
        svgEl('line', { x1: mg.l, x2: w - mg.r, y1: y(v), y2: y(v), stroke: v === 0.5 ? '#3a404c' : '#20252d', 'stroke-dasharray': v === 0.5 ? '4 4' : 'none' }, g);
        svgEl('text', { x: mg.l - 8, y: y(v), 'text-anchor': 'end', dy: '0.35em' }, g).textContent = Math.round(v * 100) + '%';
      });
      ticks(1, D.total, w < 520 ? 4 : 8).forEach((v) => {
        svgEl('text', { x: x(v), y: h - mg.b + 18, 'text-anchor': 'middle' }, g).textContent = String(v);
      });
      svgEl('line', { x1: mg.l, x2: w - mg.r, y1: h - mg.b, y2: h - mg.b, stroke: '#3a404c' }, g);
      D.plotted.slice().reverse().forEach((k) => {
        const a = D.byDrv.get(k), f = D.info.get(k);
        const dim = S.hl && S.hl !== k;
        const d = a.map((r, i) => (i ? 'L' : 'M') + x(r.lap).toFixed(1) + ',' + y(r.p_win).toFixed(1)).join('');
        const lg = svgEl('g', { opacity: dim ? 0.18 : 1 }, g);
        if (!dim && (S.hl === k || (D.winner && D.winner.code === k && !S.hl))) {
          svgEl('path', { d, fill: 'none', stroke: f.color, 'stroke-width': 8, opacity: 0.15, 'stroke-linejoin': 'round' }, lg);
        }
        svgEl('path', { d, fill: 'none', stroke: f.color, 'stroke-width': 2.5, 'stroke-dasharray': D.dashed.has(k) ? '7 5' : 'none', 'stroke-linejoin': 'round' }, lg);
        a.filter((r) => r.pit_in).forEach((r) => {
          svgEl('circle', { cx: x(r.lap), cy: y(r.p_win), r: 4, fill: '#12151b', stroke: f.color, 'stroke-width': 2 }, lg);
        });
      });
      const cx = x(S.lap);
      svgEl('line', { x1: cx, x2: cx, y1: mg.t - 4, y2: h - mg.b, stroke: RED, 'stroke-width': 2 }, g);
      svgEl('rect', { x: cx - 20, y: 2, width: 40, height: 20, rx: 10, fill: RED }, g);
      svgEl('text', { x: cx, y: 12, 'text-anchor': 'middle', dy: '0.35em', style: 'fill:#fff;font-weight:700;font-size:12px' }, g).textContent = 'L' + S.lap;
      (D.byLap.get(S.lap) || []).filter((r) => D.plotted.includes(r.driver)).forEach((r) => {
        svgEl('circle', { cx, cy: y(r.p_win), r: 5.5, fill: D.info.get(r.driver).color, stroke: '#0b0d11', 'stroke-width': 2 }, g);
      });
    }
    function lapAt(ev) {
      const px = ev.clientX - chartSvg.getBoundingClientRect().left;
      const L = Math.round(1 + ((px - geo.mg.l) / (geo.w - geo.mg.l - geo.mg.r)) * (D.total - 1));
      return { px, lap: clamp(L, 1, D.maxLap) };
    }
    on(chartSvg, 'pointermove', (ev) => {
      if (!geo) return;
      const p = lapAt(ev);
      const all = D.byLap.get(p.lap) || [];
      const rows = all.filter((r) => D.plotted.includes(r.driver)).sort((a, b) => b.p_win - a.p_win);
      chartTip.replaceChildren();
      const hd = htmlEl('p', null, 'Lap ' + p.lap + (all[0] && all[0].track !== 'Green' ? ' · ' + all[0].track : ''));
      hd.style.fontWeight = '700';
      chartTip.append(hd);
      rows.forEach((r) => {
        const line = htmlEl('p');
        const dot = htmlEl('span', 'f1r-dot');
        dot.style.background = D.info.get(r.driver).color;
        line.append(dot, document.createTextNode(r.driver + '  ' + pct(r.p_win) + (r.pit_in ? '  · pit' : '')));
        chartTip.append(line);
      });
      placeTip(chartTip, chartBox, p.px, 30);
    });
    on(chartSvg, 'pointerleave', () => { chartTip.style.display = 'none'; });
    on(chartSvg, 'click', (ev) => { if (!geo) return; setPlaying(false); setLap(lapAt(ev).lap); });

    /* ---------- story strip behind the scrubber ---------- */
    const strip = q('strip');
    function drawStrip() {
      if (!strip) return;
      strip.replaceChildren();
      const w = strip.clientWidth || (strip.parentNode && strip.parentNode.clientWidth);
      const h = strip.clientHeight || 52;
      if (!w) return;
      const TH = 14;
      const span = w - TH;
      const step = span / Math.max(1, D.total - 1);
      const bw = Math.max(1, Math.min(10, step - 1.5));
      svgEl('line', { x1: TH / 2, x2: w - TH / 2, y1: h - 3, y2: h - 3, stroke: '#2a2f38', 'stroke-width': 2 }, strip);
      for (let L = 1; L <= D.total; L++) {
        const cx = TH / 2 + (L - 1) * step;
        const fav = D.favByLap.get(L);
        if (!fav) continue;
        const bh = 4 + fav.p_win * (h - 16);
        svgEl('rect', { x: cx - bw / 2, y: h - 4 - bh, width: bw, height: bh, rx: Math.min(2, bw / 2),
          fill: D.info.get(fav.driver).color, opacity: L <= S.lap ? 1 : 0.25 }, strip);
        if (fav.track !== 'Green' || (D.byLap.get(L)[0] || {}).track !== 'Green')
          svgEl('rect', { x: cx - bw / 2, y: 1, width: bw, height: 3, fill: AMBER }, strip);
      }
    }

    /* ---------- tyre strategy ---------- */
    const stratBox = q('strat');
    const stratSvg = stratBox && stratBox.querySelector('svg');
    const stratTip = stratBox && stratBox.querySelector('.f1r-tip');
    let stratCursor = null, stratX = null;
    function drawStrat() {
      if (!stratSvg) return;
      stratSvg.replaceChildren();
      const rowH = 22, mg = { t: 4, r: 38, b: 26, l: 58 };
      const h = D.final.length * rowH + mg.t + mg.b;
      stratBox.style.height = h + 'px';
      const w = stratBox.clientWidth;
      if (!w) return;
      const x = scale(0, D.total, mg.l, w - mg.r);
      stratX = x;
      const g = svgEl('g', {}, stratSvg);
      D.final.forEach((fr, i) => {
        const y0 = mg.t + i * rowH + 3, bh = rowH - 7;
        svgEl('rect', { x: 0, y: y0, width: 3, height: bh, fill: fr.color }, g);
        svgEl('text', { x: 10, y: y0 + bh / 2, dy: '0.35em', style: 'fill:#cfd4da;font-weight:700;font-size:12px' }, g).textContent = fr.code;
        const runs = [];
        (D.byDrv.get(fr.code) || []).forEach((r) => {
          const last = runs[runs.length - 1];
          if (last && last.stint === r.stint && last.compound === r.compound) last.to = r.lap;
          else runs.push({ stint: r.stint, compound: r.compound, from: r.lap, to: r.lap });
        });
        runs.forEach((d) => {
          const x0 = x(d.from - 1) + 1, wd = Math.max(2, x(d.to) - x(d.from - 1) - 2);
          const c = COMP[d.compound] || '#888';
          const rc = svgEl('rect', { x: x0, y: y0, width: wd, height: bh, rx: bh / 2, fill: c }, g);
          if (wd > 22) svgEl('text', { x: x0 + 9, y: y0 + bh / 2, dy: '0.35em', style: 'fill:' + (d.compound === 'SOFT' ? '#fff' : '#111') + ';font-weight:900;font-size:10px;pointer-events:none' }, g).textContent = CLET[d.compound] || '';
          on(rc, 'pointermove', (ev) => {
            const b = stratBox.getBoundingClientRect();
            stratTip.textContent = fr.name + ': ' + (CNAME[d.compound] || d.compound) + ', lap ' + d.from + '–' + d.to + ' (' + (d.to - d.from + 1) + ' lap)';
            placeTip(stratTip, stratBox, ev.clientX - b.left, ev.clientY - b.top - 40);
          });
        });
        if (fr.out && D.finished) svgEl('text', { x: x(fr.lastLap) + 6, y: y0 + bh / 2, dy: '0.35em', style: 'fill:#ff5a4f;font-weight:700;font-size:11px' }, g).textContent = 'DNF';
      });
      ticks(0, D.total, w < 520 ? 4 : 8).forEach((v) => {
        svgEl('text', { x: x(v), y: h - mg.b + 18, 'text-anchor': 'middle' }, g).textContent = String(v);
      });
      stratCursor = svgEl('line', { y1: mg.t, y2: h - mg.b + 4, stroke: RED, 'stroke-width': 2 }, g);
      moveStratCursor();
    }
    function moveStratCursor() {
      if (!stratCursor || !stratX) return;
      const cx = stratX(S.lap);
      stratCursor.setAttribute('x1', cx);
      stratCursor.setAttribute('x2', cx);
    }
    on(stratSvg, 'pointerleave', () => { stratTip.style.display = 'none'; });

    /* ---------- timing panels ---------- */
    root.querySelectorAll('[data-f1="needs-timing"]').forEach((e) => { e.hidden = !T; });
    const TV = T ? timingView(T, { root, q, on, S, D, jump: (L) => { setPlaying(false); setLap(L); } }) : null;

    /* ---------- controls ---------- */
    function renderLap() {
      renderText();
      renderTower();
      drawChart();
      drawStrip();
      moveStratCursor();
      if (TV) TV.render(!!S.timer);
    }
    function setLap(L) {
      S.lap = clamp(Math.round(L) || 1, 1, D.maxLap);
      if (range) range.value = String(S.lap);
      renderLap();
    }
    function setPlaying(onOff) {
      if (S.timer) { clearInterval(S.timer); S.timer = null; }
      if (onOff) {
        if (S.lap >= D.maxLap) setLap(1);
        S.timer = setInterval(() => {
          if (S.lap >= D.maxLap) { setPlaying(false); return; }
          setLap(S.lap + 1);
        }, 600);
      }
      const pl = q('play'), pa = q('pause');
      if (pl) pl.hidden = onOff;
      if (pa) pa.hidden = !onOff;
    }
    on(range, 'input', () => { setPlaying(false); setLap(+range.value); });
    on(q('play'), 'click', () => setPlaying(true));
    on(q('pause'), 'click', () => setPlaying(false));
    on(q('prev'), 'click', () => { setPlaying(false); setLap(S.lap - 1); });
    on(q('next'), 'click', () => { setPlaying(false); setLap(S.lap + 1); });
    const modeBtns = [['mode-int', 'int'], ['mode-gap', 'gap']];
    modeBtns.forEach(([k, mode]) => on(q(k), 'click', () => {
      S.mode = mode;
      modeBtns.forEach(([k2, m2]) => { const b = q(k2); if (b) b.setAttribute('aria-pressed', String(m2 === mode)); });
      renderTower();
    }));
    modeBtns.forEach(([k2, m2]) => { const b = q(k2); if (b) b.setAttribute('aria-pressed', String(m2 === S.mode)); });

    let raf = 0;
    const ro = new ResizeObserver(() => {
      cancelAnimationFrame(raf);
      raf = requestAnimationFrame(() => { drawChart(); drawStrip(); drawStrat(); if (TV) TV.resize(); });
    });
    ro.observe(root);

    setLap(S.lap);
    drawStrat();
    setPlaying(false);
    root.classList.remove('is-error');
    root.classList.add('is-ready');

    const api = {
      data: D,
      setLap,
      state: () => ({ lap: S.lap, follow: S.lap === D.maxLap, mode: S.mode }),
      destroy() {
        setPlaying(false);
        if (TV) TV.destroy();
        ro.disconnect();
        cancelAnimationFrame(raf);
        cleanup.forEach((fn) => fn());
        root.__f1r = null;
      },
    };
    root.__f1r = api;
    if (D.finished && root.__f1rPoll) { clearInterval(root.__f1rPoll); root.__f1rPoll = null; }
    return api;
  }

  /* ---------------- loading ---------------- */
  function showError(root, err) {
    root.classList.add('is-error');
    const l = root.querySelector('[data-f1="loading"]');
    if (l) l.textContent = 'Data balapan tidak bisa dimuat (' + (err && err.message ? err.message : err) + '). Coba muat ulang halaman.';
  }
  function getJSON(url) {
    return fetch(url, { headers: { Accept: 'application/json' }, credentials: 'same-origin', cache: 'no-cache' })
      .then((r) => { if (!r.ok) throw new Error('HTTP ' + r.status); return r.json(); });
  }
  function load(root) {
    const src = root.getAttribute('data-src');
    if (!src) {
      if (window.F1R_DATA) mount(root, window.F1R_DATA, null, window.F1R_TIMING || null);
      else showError(root, 'tidak ada data-src');
      return;
    }
    // data timing opsional: kalau gagal, panel lap/sektor & strategi tim disembunyikan
    const tsrc = root.getAttribute('data-timing');
    const timing = !tsrc ? Promise.resolve(null)
      : root.__f1rT && !root.getAttribute('data-refresh') ? Promise.resolve(root.__f1rT)
      : getJSON(tsrc).catch(() => root.__f1rT || null);
    Promise.all([getJSON(src), timing])
      .then(([raw, t]) => {
        const first = !root.__f1r;
        root.__f1rT = t;
        mount(root, raw, first ? null : root.__f1r.state(), t);
        // tautan ke #section yang baru tampil setelah data dimuat
        const target = first && location.hash && document.getElementById(decodeURIComponent(location.hash.slice(1)));
        if (target && root.contains(target)) {
          if (target.tagName === 'DETAILS') target.open = true;   // mis. #cara-menebak
          target.scrollIntoView();
        }
      })
      .catch((err) => { if (!root.__f1r) showError(root, err); });
    const every = +root.getAttribute('data-refresh');
    if (every > 0 && !root.__f1rPoll) root.__f1rPoll = setInterval(() => load(root), every * 1000);
  }
  function init() { document.querySelectorAll('.f1r').forEach((el) => { if (!el.__f1rInit) { el.__f1rInit = true; load(el); } }); }

  window.F1Replay = { mount, load, init };
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', init);
  else init();
})();
