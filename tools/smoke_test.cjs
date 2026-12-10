// Uji JS dashboard di jsdom: muat halaman Blade (HTML dari server), suntik data, jalankan semua lap.
// node tools/smoke_test.cjs http://127.0.0.1:8000 qatar-2026 monaco-2026 ...  (server harus jalan)
// Cetak kalimat panel "Bagaimana model menjagokan" di lap tertentu: env WHY_LAPS=20,40
// jsdom tidak dipasang di proyek: npm i jsdom@24 --prefix storage/app/f1-raw/jsdom (atau set env JSDOM)
const path0 = require('path');
const { JSDOM } = require(process.env.JSDOM || path0.resolve(__dirname, '../storage/app/f1-raw/jsdom/node_modules/jsdom'));
const fs = require('fs');
const path = require('path');

const root = path.resolve(__dirname, '..');
const js = fs.readFileSync(path.join(root, 'resources/js/f1-replay.js'), 'utf8');
const base = process.argv[2];

(async () => {
  for (const slug of process.argv.slice(3)) {
    const html = await (await fetch(base + '/f1/' + slug)).text();
    const data = JSON.parse(fs.readFileSync(path.join(root, 'storage/app/f1', slug + '.json'), 'utf8'));
    const timing = JSON.parse(fs.readFileSync(path.join(root, 'storage/app/f1', slug + '-timing.json'), 'utf8'));
    // tanpa data-src: komponen membaca window.F1R_DATA / F1R_TIMING
    const page = html.replace(/<script[^>]*src=[^>]*><\/script>/g, '').replace(/ data-src="[^"]*"/, '').replace(/ data-timing="[^"]*"/, '');
    const dom = new JSDOM(page, { runScripts: 'outside-only', pretendToBeVisual: true });
    const w = dom.window;
    const errs = [];
    w.ResizeObserver = class { observe() {} disconnect() {} };
    w.matchMedia = () => ({ matches: true });
    w.F1R_DATA = data;
    w.F1R_TIMING = timing;
    w.addEventListener('error', (e) => errs.push('window: ' + e.message));
    try { w.eval(js); w.F1Replay.init(); } catch (e) { errs.push('eval: ' + e.message); }
    const el = w.document.querySelector('.f1r');
    const api = el && el.__f1r;
    if (!api) { console.log(slug.padEnd(22), 'TIDAK TER-MOUNT', errs.join(' | ')); continue; }
    let whyMin = Infinity, whyBad = 0;   // panel "Bagaimana model menjagokan …"
    for (let L = 1; L <= api.data.maxLap; L++) {
      try { api.setLap(L); } catch (e) { errs.push('L' + L + ': ' + e.message); if (errs.length > 3) break; }
      const why = el.querySelector('#cara-menebak');
      if (why) {
        whyMin = Math.min(whyMin, why.querySelectorAll('[data-f1=why-text] li').length);
        if (/NaN|undefined|null/.test(why.textContent)) whyBad++;
        if ((process.env.WHY_LAPS || '').split(',').includes(String(L))) {
          console.log('  ' + slug + ' L' + L + ':');
          why.querySelectorAll('[data-f1=why-text] li').forEach((li) => console.log('    - ' + li.textContent));
        }
      }
    }
    const gaps = [...el.querySelectorAll('.f1r-row')].filter((r) => !r.hidden).map((r) => r.querySelector('.f1r-gap').textContent);
    const cars = [...el.querySelectorAll('.f1r-car')].filter((c) => c.style.display !== 'none').length;
    console.log(slug.padEnd(22),
      'lap', api.data.maxLap,
      '| error', errs.length, errs.length ? '(' + errs[0] + ')' : '',
      '| mobil di peta', cars,
      '| DNF', gaps.filter((g) => g === 'DNF').length,
      '| tertinggal lap', gaps.filter((g) => /lap/.test(g)).length,
      '| kartu tim', el.querySelectorAll('.f1r-teamcard').length,
      '| duel', el.querySelectorAll('[data-f1=duels] button').length,
      '| nav', w.document.querySelectorAll('.f1r-nav a').length,
      '| penjelasan min', whyMin === Infinity ? '—' : whyMin, 'kalimat', whyBad ? '(' + whyBad + ' lap NaN!)' : '',
      '| pemenang', api.data.winner ? api.data.winner.code : '—');
    w.close();
  }
})();
