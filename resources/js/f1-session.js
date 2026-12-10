/* Peta sirkuit di halaman analisis sesi: pilih tim/pembalap, bandingkan per segmen.
   Vanilla JS tanpa dependensi. Data dari <script type="application/json" data-f1="map-data">.
   Teks dari data selalu dipasang lewat textContent. */
(function () {
  'use strict';

  const KIND = { lurus: 'Lurus', lambat: 'Tikungan lambat', sedang: 'Tikungan sedang', cepat: 'Tikungan cepat' };
  const CNAME = { SOFT: 'Soft', MEDIUM: 'Medium', HARD: 'Hard', INTERMEDIATE: 'Intermediate', WET: 'Wet' };
  // selisih ke yang tercepat (dtk) -> warna; sama dengan heatmap tabel
  const HEAT = [[0.005, '#1f9d63', 'tercepat'], [0.03, '#6fd39b', '< 0,03'], [0.07, '#ffd166', '0,03–0,07'],
    [0.12, '#ff8a5b', '0,07–0,12'], [Infinity, '#ff4d4d', '> 0,12']];
  // selisih langsung dua mobil: hijau = yang dipilih lebih cepat, merah = lebih lambat
  const DIV = [[0.01, '#8a919c'], [0.03, 0], [0.06, 1], [Infinity, 2]];
  const GOOD = ['#9be7bd', '#4fca86', '#1f9d63'];
  const BAD = ['#ffb3a8', '#ff7a6b', '#ff3b30'];

  const num = (v, d = 3) => Math.abs(v).toFixed(d).replace('.', ',');
  const sgn = (v, d = 3) => (Math.abs(v) < 0.0005 ? '±0' : (v > 0 ? '+' : '−') + num(v, d));
  const sum = (a) => a.reduce((s, v) => s + v, 0);
  const last = (name) => name.split(' ').pop();

  function el(tag, cls, text, parent) {
    const e = document.createElement(tag);
    if (cls) e.className = cls;
    if (text != null) e.textContent = text;
    if (parent) parent.appendChild(e);
    return e;
  }

  function heat(d) {
    return HEAT.find((h) => d <= h[0]);
  }

  function diverge(d) {
    const a = Math.abs(d);
    const band = DIV.find((b) => a <= b[0]);
    if (band[1] === '#8a919c') return band[1];
    return (d < 0 ? GOOD : BAD)[band[1]];
  }

  function mount(root) {
    const src = root.querySelector('[data-f1="map-data"]');
    if (!src) return;
    let data;
    try { data = JSON.parse(src.textContent); } catch (e) { return; }
    const segEls = Array.from(root.querySelectorAll('.f1r-ses-trk-seg'));
    const S = data.segments;
    const n = S.length;
    if (!n || segEls.length !== n) return;
    const refTot = sum(S.map((s) => s.ref || 0)) || 1;
    const share = S.map((s) => (s.ref || 0) / refTot);

    const sorted = data.drivers.slice().sort((a, b) => a.lap - b.lap);
    const teams = [];
    const seen = {};
    const drivers = sorted.map((d) => {
      const second = !!seen[d.team];
      if (!second) {
        seen[d.team] = true;
        teams.push({ id: d.team, label: d.team + ' (' + d.code + ')', short: d.team, color: d.color, seg: d.seg, lap: d.lap, compound: d.compound, second: false });
      }
      return { id: d.code, label: d.name + ' (' + d.team + ')', short: last(d.name), color: d.color, seg: d.seg, lap: d.lap, compound: d.compound, second };
    });

    const ctl = root.querySelector('[data-f1="map-ctl"]');
    const pick = root.querySelector('[data-f1="map-pick"]');
    const vs = root.querySelector('[data-f1="map-vs"]');
    const info = root.querySelector('[data-f1="map-info"]');
    const legend = root.querySelector('[data-f1="map-legend"]');
    const buttons = Array.from(ctl.querySelectorAll('button[data-mode]'));
    const state = { mode: 'team', pick: '', vs: '' };
    ctl.hidden = false;

    const list = () => (state.mode === 'team' ? teams : drivers);
    const find = (id) => list().find((x) => x.id === id);

    function fillSelects() {
      const L = list();
      pick.textContent = '';
      el('option', null, 'Semua: siapa tercepat di tiap segmen', pick).value = '';
      L.forEach((x) => { el('option', null, x.label, pick).value = x.id; });
      pick.value = state.pick;
      vs.textContent = '';
      el('option', null, 'Yang tercepat di tiap segmen', vs).value = '';
      L.filter((x) => x.id !== state.pick).forEach((x) => { el('option', null, x.label, vs).value = x.id; });
      vs.value = state.vs;
      vs.disabled = !state.pick;
    }

    function paint(i, color, dashed, title) {
      const p = segEls[i];
      p.style.stroke = color;
      if (dashed) p.setAttribute('stroke-dasharray', '10 7'); else p.removeAttribute('stroke-dasharray');
      let t = p.querySelector('title');
      if (!t) t = el('title', null, null, p);
      t.textContent = title;
    }

    function segNames(idx) {
      return idx.map((i) => S[i].label).join(', ');
    }

    function render() {
      const L = list();
      const fastest = [];
      const owner = [];
      for (let i = 0; i < n; i++) {
        let best = null;
        L.forEach((x) => { if (x.seg[i] != null && (best === null || x.seg[i] < best.seg[i])) best = x; });
        owner[i] = best;
        fastest[i] = best ? best.seg[i] : 0;
      }
      info.textContent = '';
      legend.textContent = '';
      const who = state.mode === 'team' ? 'tim' : 'pembalap';
      const A = state.pick ? find(state.pick) : null;
      const B = state.vs ? find(state.vs) : null;

      if (!A) {
        // siapa tercepat di tiap segmen
        const count = {};
        for (let i = 0; i < n; i++) {
          const o = owner[i];
          const second = L.filter((x) => x !== o).reduce((m, x) => Math.min(m, x.seg[i]), Infinity);
          paint(i, o.color, o.second, S[i].label + ': tercepat ' + o.short + ', unggul ' + num(second - o.seg[i]) + ' dtk dari ' + who + ' berikutnya');
          (count[o.id] = count[o.id] || { o, idx: [] }).idx.push(i);
        }
        el('p', 'f1r-kl', 'Tercepat di tiap segmen', info);
        const ul = el('ul', 'f1r-ses-maplist', null, info);
        Object.values(count).sort((a, b) => b.idx.length - a.idx.length).forEach(({ o, idx }) => {
          const li = el('li', null, null, ul);
          li.style.setProperty('--c', o.color);
          el('span', 'f1r-ses-team' + (o.second ? ' is-second' : ''), o.short, li);
          el('b', null, ' ' + idx.length + ' segmen', li);
          el('small', null, segNames(idx), li);
        });
        legend.textContent = 'Warna lintasan = ' + who + ' yang tercepat di segmen itu.' +
          (state.mode === 'driver' ? ' Garis putus-putus = mobil kedua dari tim yang sama.' : '');
        return;
      }

      if (!B) {
        // satu tim/pembalap dibanding yang tercepat di tiap segmen
        const delta = A.seg.map((v, i) => v - fastest[i]);
        const tot = sum(delta);
        const resid = delta.map((d, i) => d - tot * share[i]);
        for (let i = 0; i < n; i++) {
          const h = heat(delta[i]);
          paint(i, h[1], false, S[i].label + ': ' + A.short + (delta[i] <= 0.0005 ? ' tercepat' : ' ' + sgn(delta[i]) + ' dtk dari tercepat (' + owner[i].short + ')'));
        }
        const leader = L[0];
        el('p', 'f1r-kl', A.label, info);
        el('p', 'f1r-ses-mapbig', A === leader ? 'Tercepat' : sgn(A.lap - leader.lap) + ' dtk', info);
        el('p', 'f1r-note', A === leader ? 'Lap terbaik paling cepat di antara semua ' + who + '.' : 'dari ' + leader.short + ' (lap terbaik, dari telemetri)', info);
        if (A.compound && CNAME[A.compound]) el('p', 'f1r-note', 'Ban di lap itu: ' + CNAME[A.compound], info);
        const won = delta.map((d, i) => [d, i]).filter((x) => x[0] <= 0.0005).map((x) => x[1]);
        if (won.length) el('p', null, 'Tercepat di: ' + segNames(won), info).className = 'f1r-ses-mapline up';
        const order = resid.map((r, i) => [r, i]).sort((a, b) => a[0] - b[0]);
        const strong = order.filter((x) => x[0] < -0.015).slice(0, 3);
        const weak = order.filter((x) => x[0] > 0.015).reverse().slice(0, 3);
        if (strong.length) el('p', 'f1r-ses-mapline', 'Relatif kuat: ' + strong.map((x) => S[x[1]].label + ' (' + sgn(x[0], 2) + ')').join(', '), info);
        if (weak.length) el('p', 'f1r-ses-mapline', 'Relatif lemah: ' + weak.map((x) => S[x[1]].label + ' (' + sgn(x[0], 2) + ')').join(', '), info);
        const dl = el('dl', 'f1r-ses-mapkind', null, info);
        Object.keys(KIND).forEach((k) => {
          const idx = S.map((s, i) => (s.kind === k ? i : -1)).filter((i) => i >= 0);
          if (!idx.length) return;
          const v = sum(idx.map((i) => resid[i]));
          el('dt', null, KIND[k], dl);
          el('dd', v < -0.02 ? 'up' : v > 0.02 ? 'down' : '', sgn(v, 2), dl);
        });
        el('p', 'f1r-note', '"Relatif" = dibanding ketertinggalan totalnya yang dibagi rata ke semua segmen. Negatif = lebih baik dari yang wajar.', info);
        HEAT.forEach((h) => {
          const s = el('span', 'f1r-ses-key', null, legend);
          s.style.setProperty('--c', h[1]);
          s.textContent = h[2];
        });
        el('span', 'f1r-note', ' dtk dari yang tercepat di segmen itu', legend);
        return;
      }

      // dua tim/pembalap dibanding langsung
      const diff = A.seg.map((v, i) => v - B.seg[i]);
      for (let i = 0; i < n; i++) {
        paint(i, diverge(diff[i]), false, S[i].label + ': ' + A.short + ' ' + (Math.abs(diff[i]) < 0.0005 ? 'sama dengan ' : sgn(diff[i]) + ' dtk dibanding ') + B.short);
      }
      const total = A.lap - B.lap;
      el('p', 'f1r-kl', A.short + ' vs ' + B.short, info);
      el('p', 'f1r-ses-mapbig ' + (total < 0 ? 'up' : 'down'), sgn(total) + ' dtk', info);
      el('p', 'f1r-note', total < 0 ? A.short + ' lebih cepat dalam satu lap' : A.short + ' lebih lambat dalam satu lap', info);
      const order = diff.map((d, i) => [d, i]).sort((a, b) => a[0] - b[0]);
      const gain = order.filter((x) => x[0] < -0.005).slice(0, 4);
      const lose = order.filter((x) => x[0] > 0.005).reverse().slice(0, 4);
      if (gain.length) el('p', 'f1r-ses-mapline up', 'Unggul paling banyak: ' + gain.map((x) => S[x[1]].label + ' (' + sgn(x[0]) + ')').join(', '), info);
      if (lose.length) el('p', 'f1r-ses-mapline down', 'Kalah paling banyak: ' + lose.map((x) => S[x[1]].label + ' (' + sgn(x[0]) + ')').join(', '), info);
      const dl = el('dl', 'f1r-ses-mapkind', null, info);
      Object.keys(KIND).forEach((k) => {
        const idx = S.map((s, i) => (s.kind === k ? i : -1)).filter((i) => i >= 0);
        if (!idx.length) return;
        const v = sum(idx.map((i) => diff[i]));
        el('dt', null, KIND[k], dl);
        el('dd', v < -0.01 ? 'up' : v > 0.01 ? 'down' : '', sgn(v), dl);
      });
      [['#ff3b30', B.short + ' lebih cepat'], ['#8a919c', 'hampir sama (< 0,01)'], ['#1f9d63', A.short + ' lebih cepat']].forEach((k) => {
        const s = el('span', 'f1r-ses-key', k[1], legend);
        s.style.setProperty('--c', k[0]);
      });
    }

    // Tampilan bisa dibagikan lewat hash: #peta=team|driver[/pilih[/bandingkan]]
    function readHash() {
      const m = location.hash.match(/^#peta=(team|driver)(?:\/([^/]*))?(?:\/([^/]*))?$/);
      if (!m) return;
      state.mode = m[1];
      const ok = (id) => (id && list().some((x) => x.id === id) ? id : '');
      state.pick = ok(decodeURIComponent(m[2] || ''));
      state.vs = state.pick ? ok(decodeURIComponent(m[3] || '')) : '';
      if (state.vs === state.pick) state.vs = '';
      buttons.forEach((x) => x.setAttribute('aria-pressed', String(x.dataset.mode === state.mode)));
    }
    function writeHash() {
      if (!window.history || !history.replaceState) return;
      const h = '#peta=' + state.mode + (state.pick ? '/' + encodeURIComponent(state.pick) + (state.vs ? '/' + encodeURIComponent(state.vs) : '') : '');
      history.replaceState(null, '', h);
    }

    buttons.forEach((b) => b.addEventListener('click', () => {
      if (state.mode === b.dataset.mode) return;
      state.mode = b.dataset.mode;
      state.pick = '';
      state.vs = '';
      buttons.forEach((x) => x.setAttribute('aria-pressed', String(x === b)));
      fillSelects();
      render();
      writeHash();
    }));
    pick.addEventListener('change', () => {
      state.pick = pick.value;
      if (state.vs === state.pick) state.vs = '';
      fillSelects();
      render();
      writeHash();
    });
    vs.addEventListener('change', () => { state.vs = vs.value; render(); writeHash(); });

    readHash();
    fillSelects();
    render();
  }

  // Tautan ke panel buka-tutup (#alasan-prediksi): buka dulu, lalu gulir ke sana
  function openTarget() {
    const id = location.hash.slice(1);
    if (!id || id.indexOf('peta=') === 0) return;
    const el = document.getElementById(id);
    if (el && el.tagName === 'DETAILS' && !el.open) {
      el.open = true;
      el.scrollIntoView();
    }
  }

  function init() {
    document.querySelectorAll('.f1r-ses [data-f1="map"]').forEach(mount);
    openTarget();
    window.addEventListener('hashchange', openTarget);
  }
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', init);
  else init();
})();
