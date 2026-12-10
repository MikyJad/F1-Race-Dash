/* Profil tim: scrollytelling. Panggung menempel (sticky) setinggi layar: deretan orang selalu di atas,
   area di bawahnya berganti mengikuti scroll (langkah 0 = mobil 3D, lalu profil tiap orang).
   Klik orang untuk lompat ke profilnya, klik lagi untuk kembali ke mobil. Tanpa JS semua panel tampil
   berurutan. Vanilla JS; satu-satunya skrip luar adalah Viewer API resmi Sketchfab, dimuat hanya kalau
   ada model, untuk membingkai kamera supaya seluruh mobil terlihat. */
(function () {
  'use strict';

  const API = 'https://static.sketchfab.com/api/sketchfab-viewer-1.12.1.js';

  function loadApi() {
    return new Promise((resolve, reject) => {
      if (window.Sketchfab) return resolve();
      const s = document.createElement('script');
      s.src = API;
      s.async = true;
      s.onload = () => (window.Sketchfab ? resolve() : reject(new Error('no Sketchfab')));
      s.onerror = reject;
      document.head.appendChild(s);
      setTimeout(() => reject(new Error('timeout')), 10000);
    });
  }

  /* Pembingkaian kamera. focusOnVisibleGeometries membingkai bola pembatas model (sama untuk semua
     ukuran iframe; mobil tampak kecil). Dari bingkai itu: mobil setinggi `zoom` × (jarak fokus) dan
     panjang:tinggi tampaknya `aspect`. Jarak dipilih supaya mobil pas di sisi iframe yang paling sempit:
     k = zoom × max(1, aspect × tinggi / lebar). Arah pandang pengguna (setelah diputar) dipertahankan. */
  function fitter(api, frame, zoom, aspect) {
    let base = 0; // jarak kamera hasil focusOnVisibleGeometries
    return function fit(animate) {
      api.getCameraLookAt((err, cam) => {
        if (err || !cam || !cam.position || !cam.target) return;
        const t = cam.target;
        const v = cam.position.map((x, i) => x - t[i]);
        const d = Math.hypot(v[0], v[1], v[2]) || 1;
        if (!base) base = d;
        const r = frame.getBoundingClientRect();
        if (r.width < 10 || r.height < 10) return;
        const k = zoom * Math.max(1, (aspect * r.height) / r.width);
        const p = v.map((x, i) => t[i] + (x / d) * base * k);
        api.setCameraLookAt(p, t, animate ? 0.8 : 0);
      });
    };
  }

  function mountModel(frame) {
    const fallback = () => { if (!frame.src) frame.src = frame.dataset.src; };
    let opts = {};
    try { opts = JSON.parse(frame.dataset.opts || '{}'); } catch (e) { opts = {}; }
    const zoom = Number(frame.dataset.zoom) || 1;
    const aspect = Number(frame.dataset.aspect) || 2;
    loadApi().then(() => {
      const client = new window.Sketchfab(frame);
      client.init(frame.dataset.uid, Object.assign({}, opts, {
        success(api) {
          api.start();
          api.addEventListener('viewerready', () => {
            // latar bawaan model terang dengan vignette; buat transparan supaya mobil menyatu dengan kartu gelap.
            // Diulang setelah pembingkaian karena pengaturan bawaan model bisa diterapkan belakangan.
            const clear = () => {
              try {
                if (typeof api.setBackground === 'function') api.setBackground({ transparent: true }, () => {});
                if (typeof api.setPostProcessing === 'function') api.setPostProcessing({ vignetteEnable: false }, () => {});
              } catch (e) { /* abaikan: tampilan bawaan tetap jalan */ }
            };
            clear();
            if (typeof api.focusOnVisibleGeometries !== 'function') return;
            const fit = fitter(api, frame, zoom, aspect);
            api.focusOnVisibleGeometries(() => setTimeout(() => {
              clear();
              fit(true);
              frame.closest('.f1r-team-model').classList.add('is-ready');
              let rt = 0;
              window.addEventListener('resize', () => { clearTimeout(rt); rt = setTimeout(() => fit(false), 250); });
            }, 900));
          });
        },
        error: fallback,
      }));
    }).catch(fallback);
  }

  function mount(story) {
    const root = story.closest('.f1r-tim');
    const panels = Array.from(story.querySelectorAll('[data-panel]'));
    const who = Array.from(story.querySelectorAll('.f1r-team-who'));
    const bar = story.querySelector('[data-f1="team-progress"]');
    const n = panels.length;
    root.classList.add('has-js');
    const model = story.querySelector('[data-f1="team-model"]');
    if (model) mountModel(model);
    if (n < 2) return;
    root.classList.add('is-js');
    const reduce = window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches;
    let cur = -1;
    let ticking = false;

    // panjang scroll per langkah = tinggi layar; total = (n - 1) langkah
    function span() {
      return Math.max(1, story.offsetHeight - window.innerHeight);
    }

    function progress() {
      const top = story.getBoundingClientRect().top;
      return Math.min(1, Math.max(0, -top / span()));
    }

    function show(i) {
      if (i === cur) return;
      cur = i;
      root.classList.toggle('is-person', i > 0);
      panels.forEach((p, k) => {
        const on = k === i;
        p.classList.toggle('is-active', on);
        p.classList.toggle('is-before', k < i);
        p.setAttribute('aria-hidden', String(!on));
        // panel yang tidak aktif tidak bisa difokus/diklik (termasuk iframe mobil)
        if ('inert' in p) p.inert = !on;
      });
      who.forEach((b) => {
        if (Number(b.dataset.step) === i) b.setAttribute('aria-current', 'true'); else b.removeAttribute('aria-current');
      });
    }

    function update() {
      ticking = false;
      const pr = progress();
      if (bar) bar.style.width = (pr * 100).toFixed(1) + '%';
      show(Math.min(n - 1, Math.round(pr * (n - 1))));
    }

    function onScroll() {
      if (!ticking) {
        ticking = true;
        window.requestAnimationFrame(update);
      }
    }

    function go(i, smooth) {
      const top = window.scrollY + story.getBoundingClientRect().top + (span() * i) / (n - 1);
      window.scrollTo({ top: Math.round(top) + (i ? 1 : 0), behavior: smooth && !reduce ? 'smooth' : 'auto' });
      // tautan langsung ke profil ini: #profil-<langkah>
      if (window.history && history.replaceState) history.replaceState(null, '', i ? '#profil-' + i : location.pathname + location.search);
    }

    who.forEach((b) => b.addEventListener('click', () => {
      const i = Number(b.dataset.step) || 0;
      go(i === cur ? 0 : i, true);
    }));

    window.addEventListener('scroll', onScroll, { passive: true });
    window.addEventListener('resize', onScroll);
    const m = /^#profil-(\d+)$/.exec(location.hash);
    if (m && Number(m[1]) > 0 && Number(m[1]) < n) go(Number(m[1]), false);
    update();
  }

  function init() {
    document.querySelectorAll('.f1r-tim [data-f1="team-story"]').forEach(mount);
  }
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', init);
  else init();
})();
