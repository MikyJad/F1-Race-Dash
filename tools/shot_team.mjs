// Screenshot halaman profil tim per langkah scroll lewat CDP (Edge headless, Node >= 22, tanpa dependensi).
// node tools/shot_team.mjs <url> <prefix-output> <lebar> <tinggi> <langkah...>   contoh: ... out/rb 1440 900 0 1 2 3
import { spawn } from 'node:child_process';
import { writeFileSync, mkdtempSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
const [url, out, w, h, ...steps] = process.argv.slice(2);
const E = 'C:/Program Files (x86)/Microsoft/Edge/Application/158.0.4370.61/msedge.exe';
const prof = mkdtempSync(join(tmpdir(), 'edgecdp-'));
const port = 9300 + Math.floor(Math.random() * 400);
const ed = spawn(E, ['--headless=new', '--use-angle=d3d11', '--enable-gpu', '--ignore-gpu-blocklist', '--hide-scrollbars', '--force-prefers-reduced-motion', `--remote-debugging-port=${port}`, `--user-data-dir=${prof}`, `--window-size=${w},${h}`, 'about:blank']);
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
let tabs;
for (let i = 0; i < 50; i++) { try { tabs = await (await fetch(`http://127.0.0.1:${port}/json`)).json(); break; } catch { await sleep(200); } }
const ws = new WebSocket(tabs.find((t) => t.type === 'page').webSocketDebuggerUrl);
await new Promise((r) => ws.addEventListener('open', r));
let id = 0; const pend = {};
ws.addEventListener('message', (e) => { const m = JSON.parse(e.data); if (m.id && pend[m.id]) { pend[m.id](m); delete pend[m.id]; } });
const send = (method, params = {}) => new Promise((r) => { const i = ++id; pend[i] = r; ws.send(JSON.stringify({ id: i, method, params })); });
const ev = async (expr) => (await send('Runtime.evaluate', { expression: expr, returnByValue: true, awaitPromise: true })).result.result.value;
await send('Emulation.setDeviceMetricsOverride', { width: +w, height: +h, deviceScaleFactor: 1, mobile: +w < 600 });
await send('Page.navigate', { url }); await sleep(+(process.env.WAIT || 3500));
for (const s of steps) {
  const info = await ev(`(async()=>{const st=document.querySelector('[data-f1=team-story]');const b=document.querySelector('.f1r-team-who[data-step="${s}"]');if(b&&!b.hasAttribute('aria-current'))b.click();else if(!b)scrollTo(0,0);await new Promise(r=>setTimeout(r,500));const g=document.querySelector('.f1r-team-stage').getBoundingClientRect();return JSON.stringify({y:scrollY,stageTop:Math.round(g.top),stageH:Math.round(g.height),storyH:st.offsetHeight,ih:innerHeight,active:[...document.querySelectorAll('[data-panel]')].findIndex(p=>p.classList.contains('is-active')),js:document.querySelector('.f1r-tim').classList.contains('is-js'),hash:location.hash})})()`);
  console.log(s, info);
  const shot = await send('Page.captureScreenshot', { format: 'png' });
  writeFileSync(`${out}${s}.png`, Buffer.from(shot.result.data, 'base64'));
}
ws.close(); ed.kill(); process.exit(0);
