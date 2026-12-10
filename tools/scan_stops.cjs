// Bandingkan sisa pit stop menurut model (stops_left) dengan yang benar-benar terjadi, untuk finisher.
// node tools/scan_stops.cjs            -> semua stop
// PLANNED=1 node tools/scan_stops.cjs  -> hanya stop terencana (bendera hijau, antar-ban kering)
// "kelebihan" = model meramalkan pit yang tidak terjadi; "kekurangan" = pit terjadi tapi tidak diramal.
const path = require('path');
const APP = path.resolve(__dirname, '../storage/app');
const s = require(path.join(APP, 'f1-season', (process.env.YEAR || '2026') + '.json'));
let totAll = 0, totBad = 0, totUnder = 0;
for (const race of s.races.filter((r) => r.available)) {
  const d = require(path.join(APP, 'f1', race.slug + '.json'));
  // stop "terencana": saat bendera hijau, dan bukan ganti ke/dari ban hujan (env PLANNED=1)
  const t = require(path.join(APP, 'f1', race.slug + '-timing.json'));
  const ti = Object.fromEntries(t.columns.map((c, i) => [c, i]));
  const opp = new Set();
  t.rows.forEach((r) => { if (r[ti.pit_in] && (/[4567]/.test(r[ti.status]) || /INTER|WET/.test(r[ti.compound]))) opp.add(r[1] + ':' + r[0]); });
  const R = d.rows.map((a) => Object.fromEntries(d.columns.map((c, i) => [c, a[i]])));
  const by = {}; R.forEach((r) => (by[r.driver] = by[r.driver] || []).push(r));
  const maxLap = Math.max(...R.map((r) => r.lap));
  let n = 0, over = 0, under = 0; const ex = [];
  for (const [c, a] of Object.entries(by)) {
    a.sort((x, y) => x.lap - y.lap);
    if (a[a.length - 1].lap < maxLap - 2) continue;              // DNF dilewati
    const planned = !!process.env.PLANNED;
    const isStop = (r) => r.pit_in && !(planned && opp.has(c + ':' + r.lap));
    for (const r of a) {
      if (r.lap < 5 || r.lap >= maxLap) continue;
      const actual = a.filter((x) => x.lap > r.lap && isStop(x)).length + (isStop(r) ? 1 : 0);                      // pit sesungguhnya setelah lap ini
      n++;
      if (r.stops_left > actual) { over++; if (ex.length < 2) ex.push(c + ' L' + r.lap + ' model ' + r.stops_left + ' nyata ' + actual); }
      if (r.stops_left < actual) under++;
    }
  }
  totAll += n; totBad += over; totUnder += under;
  console.log(race.slug.padEnd(22), 'stint ' + d.meta.max_stint, '| kelebihan ' + (100 * over / n).toFixed(0).padStart(3) + '%', '| kekurangan ' + (100 * under / n).toFixed(0).padStart(3) + '%', '|', ex.join('; '));
}
console.log('TOTAL kelebihan ' + (100 * totBad / totAll).toFixed(1) + '%, kekurangan ' + (100 * totUnder / totAll).toFixed(1) + '%');
