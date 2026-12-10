// Uji JS peta sirkuit di halaman analisis sesi (jsdom). Server harus jalan.
//   node tools/smoke_session.cjs http://127.0.0.1:8000 qatar-2026 abu-dhabi-2026
// jsdom dipasang terpisah, sama seperti smoke_test.cjs.
const path = require('path');
const fs = require('fs');
const { JSDOM } = require(process.env.JSDOM || path.resolve(__dirname, '../storage/app/f1-raw/jsdom/node_modules/jsdom'));
const base = process.argv[2] || 'http://127.0.0.1:8000';
const slugs = process.argv.slice(3);
const js = fs.readFileSync(path.resolve(__dirname, '../resources/js/f1-session.js'), 'utf8');
const bad = (s) => /NaN|undefined|null|Infinity/.test(s);

(async () => {
  let fail = 0;
  for (const slug of slugs) {
    for (const ses of ['fp1', 'fp2', 'fp3', 'kualifikasi']) {
      const res = await fetch(`${base}/f1/${slug}/sesi/${ses}`);
      if (res.status !== 200) { console.log(slug, ses, 'HTTP', res.status); continue; }
      const html = (await res.text()).replace(/<script[^>]+src=[^>]*><\/script>/g, '');
      const dom = new JSDOM(html, { runScripts: 'outside-only', url: `${base}/f1/${slug}/sesi/${ses}` });
      const errors = [];
      dom.window.addEventListener('error', (e) => errors.push(e.message));
      try { dom.window.eval(js); } catch (e) { errors.push(e.message); }
      await new Promise((r) => setTimeout(r, 30));   // tunggu DOMContentLoaded
      const d = dom.window.document;
      const root = d.querySelector('[data-f1="map"]');
      if (!root) { console.log(slug.padEnd(16), ses.padEnd(12), 'tanpa peta'); continue; }
      const pick = root.querySelector('[data-f1="map-pick"]');
      const vs = root.querySelector('[data-f1="map-vs"]');
      const info = root.querySelector('[data-f1="map-info"]');
      const segs = root.querySelectorAll('.f1r-ses-trk-seg');
      const change = (el, v) => { el.value = v; el.dispatchEvent(new dom.window.Event('change')); };
      const out = [];
      const check = (label) => {
        const t = info.textContent;
        const titles = Array.from(segs).map((p) => (p.querySelector('title') || {}).textContent || '').join('|');
        const colors = Array.from(segs).every((p) => /^(#|rgb)/.test(p.style.stroke));
        if (bad(t) || bad(titles) || !colors || !t.trim()) { fail++; out.push(label + ' GAGAL'); }
        return t;
      };
      for (const mode of ['team', 'driver']) {
        root.querySelector(`button[data-mode="${mode}"]`).click();
        check(mode + ' semua');
        const opts = Array.from(pick.options).slice(1);
        opts.forEach((o) => { change(pick, o.value); check(mode + ' ' + o.value); });
        change(pick, opts[0].value);
        Array.from(vs.options).slice(1).forEach((o) => { change(vs, o.value); check(mode + ' vs ' + o.value); });
        change(vs, opts[1].value);
        if (mode === 'team') out.push('contoh: ' + info.textContent.replace(/\s+/g, ' ').slice(0, 150));
        change(pick, '');
      }
      if (errors.length) { fail++; out.push('error: ' + errors.join('; ')); }
      console.log(slug.padEnd(16), ses.padEnd(12), 'segmen', segs.length, '| opsi tim', pick.options.length - 1, out.join(' | '));
    }
  }
  process.exit(fail ? 1 : 0);
})();
