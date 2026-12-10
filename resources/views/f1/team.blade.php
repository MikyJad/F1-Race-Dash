@use('App\Support\F1Format', 'F')
@php
  $drivers = $t['drivers'];
  $pr = $t['principal'] ?? null;
  $st = $t['stats'];
  $initials = fn (string $n) => collect(explode(' ', $n))->map(fn ($w) => mb_substr($w, 0, 1))->take(2)->implode('');
  // orang yang menetap di atas: pembalap lalu principal. Langkah 0 = mobil, langkah 1.. = orang.
  $people = [];
  foreach ($drivers as $d) $people[] = ['label' => F::last($d['name']), 'name' => $d['name'], 'sub' => 'Pembalap #'.($d['number'] ?? '—'), 'photo' => $d['photo'] ?? null];
  if ($pr) $people[] = ['label' => F::last($pr['name']), 'name' => $pr['name'], 'sub' => 'Team principal', 'photo' => $pr['photo'] ?? null];
  $n = count($people) + 1;
  $m = $t['model'];
  // parameter embed Sketchfab; sebagian ui_* hanya berlaku kalau pemilik model berlangganan Sketchfab
  $opts = [
      'autostart' => 1, 'preload' => 1, 'transparent' => 1, 'ui_theme' => 'dark', 'scrollwheel' => 0,
      'double_click' => 0, 'dnt' => 1, 'camera' => 0, 'ui_infos' => 0, 'ui_controls' => 0, 'ui_stop' => 0,
      'ui_settings' => 0, 'ui_help' => 0, 'ui_vr' => 0, 'ui_ar' => 0, 'ui_fullscreen' => 0, 'ui_annotations' => 0,
      'ui_inspector' => 0, 'ui_watermark_link' => 0, 'ui_hint' => 0,
  ];
  $src = $m ? 'https://sketchfab.com/models/'.$m['id'].'/embed?'.http_build_query($opts) : null;
  $posClass = fn ($p) => $p === 1 ? 'is-win' : ($p !== null && $p <= 3 ? 'is-pod' : ($p !== null && $p <= 10 ? 'is-pts' : ''));
@endphp
<!DOCTYPE html>
<html lang="id">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>{{ $t['team'] }} {{ $year }} — Profil tim</title>
  <link rel="preconnect" href="https://fonts.googleapis.com">
  <link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
  <link href="https://fonts.googleapis.com/css2?family=Titillium+Web:wght@400;600;700;900&display=swap" rel="stylesheet">
  @vite(['resources/css/f1-replay.css', 'resources/js/f1-team.js'])
</head>
<body class="f1r-page">
<main class="f1r-season f1r-tim" style="--c: {{ $t['color'] }}">
  <section class="f1r-team-story" data-f1="team-story" style="--n: {{ $n }}">
    <div class="f1r-team-stage">
      <header class="f1r-team-top">
        <div>
          <p class="f1r-kl">Profil tim · {{ $year }}</p>
          <h1>{{ $t['team'] }}</h1>
        </div>
        <nav class="f1r-team-nav" aria-label="Navigasi">
          <a href="{{ route('f1.home') }}">← Semua GP {{ $year }}</a>
          @foreach ($teams as $slug => $tm)
            @if ($tm['name'] !== $t['team'])<a href="{{ route('f1.team', ['team' => $slug]) }}">{{ $tm['name'] }}</a>@endif
          @endforeach
        </nav>
      </header>

      {{-- orang-orangnya: tetap di atas sepanjang cerita; klik untuk membuka profil (klik lagi untuk kembali ke mobil) --}}
      <nav class="f1r-team-people" aria-label="Pilih profil">
        @foreach ($people as $i => $p)
          <button type="button" class="f1r-team-who" data-step="{{ $i + 1 }}">
            <span class="f1r-team-face">
              @if (! empty($p['photo']))
                <img src="{{ asset(ltrim($p['photo'], '/')) }}" alt="" width="240" height="240">
              @else
                <b>{{ $initials($p['name']) }}</b>
              @endif
            </span>
            <span class="f1r-team-who-name">{{ $p['label'] }}</span>
            <small>{{ $p['sub'] }}</small>
          </button>
        @endforeach
      </nav>

      <div class="f1r-team-panels">
        {{-- 0: mobil --}}
        <article class="f1r-team-panel f1r-team-car is-active" data-panel="0" aria-label="Mobil {{ $t['car'] ?? $year }}">
          <div class="f1r-team-model">
            @if ($src)
              <iframe data-f1="team-model" title="Model 3D {{ $m['title'] ?? $t['car'] }}" data-uid="{{ $m['id'] }}"
                data-src="{{ $src }}" data-zoom="{{ $m['zoom'] }}" data-aspect="{{ $m['aspect'] }}" data-opts='@json($opts)'
                allow="autoplay; fullscreen; xr-spatial-tracking"></iframe>
              <noscript><iframe title="Model 3D {{ $m['title'] ?? $t['car'] }}" src="{{ $src }}" allow="autoplay; fullscreen; xr-spatial-tracking"></iframe></noscript>
            @else
              <p class="f1r-note">Model 3D mobil belum tersedia.</p>
            @endif
          </div>
          <div class="f1r-team-facts">
            <div>
              <p class="f1r-kl">Mobil {{ $year }}</p>
              <h2 class="f1r-team-big">{{ $t['car'] ?? '—' }}</h2>
            </div>
            <dl class="f1r-team-dl">
              @if (! empty($t['power_unit']))<div><dt>Power unit</dt><dd>{{ $t['power_unit'] }}</dd></div>@endif
              @if (! empty($t['base']))<div><dt>Markas</dt><dd>{{ $t['base'] }}</dd></div>@endif
            </dl>
            <ul class="f1r-team-stats">
              <li><b>{{ $st['wins'] }}</b><span>Kemenangan</span></li>
              <li><b>{{ $st['podiums'] }}</b><span>Podium</span></li>
              <li><b>{{ $st['points'] }}</b><span>Poin GP*</span></li>
              <li><b>{{ $st['led'] }}</b><span>Lap memimpin</span></li>
            </ul>
            @if ($src)<p class="f1r-team-hint">Tahan klik lalu geser untuk memutar mobil · scroll untuk profil tiap orang</p>@endif
          </div>
        </article>

        {{-- pembalap --}}
        @foreach ($drivers as $k => $d)
          <article class="f1r-team-panel f1r-team-person{{ ! empty($d['photo_full']) ? ' has-body' : '' }}" data-panel="{{ $k + 1 }}" aria-label="Profil {{ $d['name'] }}">
            <span class="f1r-team-num" aria-hidden="true">{{ $d['number'] ?? '' }}</span>
            @if (! empty($d['photo_full']))
              <div class="f1r-team-body"><img src="{{ asset(ltrim($d['photo_full'], '/')) }}" alt="Foto {{ $d['name'] }} dengan seragam tim {{ $year }}" loading="lazy"></div>
            @endif
            <div class="f1r-team-info f1r-team-id">
              <p class="f1r-kl">Pembalap · #{{ $d['number'] ?? '—' }}</p>
              <h2 class="f1r-team-big">{{ $d['name'] }}</h2>
              @if (! empty($d['h2h']) && $d['h2h']['of'])
                @php($h = $d['h2h'])
                <div class="f1r-team-h2h">
                  <p>Finish di depan {{ F::last($h['vs']) }}: <b>{{ $h['ahead'] }} dari {{ $h['of'] }}</b> balapan yang sama-sama finish</p>
                  <span class="f1r-team-h2h-bar"><i style="width: {{ round(100 * $h['ahead'] / $h['of']) }}%"></i></span>
                </div>
              @endif
            </div>
            <div class="f1r-team-info f1r-team-nums">
              <ul class="f1r-team-stats">
                <li><b>{{ $d['starts'] }}</b><span>Start</span></li>
                <li><b>{{ $d['wins'] }}</b><span>Menang</span></li>
                <li><b>{{ $d['podiums'] }}</b><span>Podium</span></li>
                <li><b>{{ $d['points'] }}</b><span>Poin GP*</span></li>
                <li><b>{{ $d['best'] ? 'P'.$d['best'] : '—' }}</b><span>Finish terbaik</span></li>
                <li><b>{{ $d['avg'] !== null ? F::num($d['avg'], 1) : '—' }}</b><span>Rata-rata finish</span></li>
                <li><b>{{ $d['led'] }}</b><span>Lap memimpin</span></li>
                <li><b>{{ $d['dnf'] }}</b><span>Tidak finish{{ ! empty($d['dns']) ? ' · '.$d['dns'].' DNS' : '' }}</span></li>
              </ul>
              <p class="f1r-kl">Hasil tiap GP</p>
              <ol class="f1r-team-results">
                @foreach ($d['results'] as $r)
                  @php($dns = ! empty($r['dns']))
                  <li class="{{ $posClass($r['pos']) }}{{ $dns ? ' is-dns' : ($r['ran'] ? '' : ' is-absent') }}" title="{{ $r['name'] }}: {{ $r['pos'] ? 'P'.$r['pos'] : ($r['dnf'] ? 'tidak finish' : ($dns ? 'DNS, terdaftar tetapi tidak menyelesaikan satu lap pun' : 'tidak turun')) }}">
                    <a href="{{ route('f1.replay', ['race' => $r['slug']]) }}"><small>{{ $r['round'] }}</small>{{ $r['pos'] ? $r['pos'] : ($r['dnf'] ? 'DNF' : ($dns ? 'DNS' : '–')) }}</a>
                  </li>
                @endforeach
              </ol>
            </div>
          </article>
        @endforeach

        {{-- principal --}}
        @if ($pr)
          <article class="f1r-team-panel f1r-team-person{{ ! empty($pr['photo_card']) ? ' has-body' : '' }}" data-panel="{{ $n - 1 }}" aria-label="Profil {{ $pr['name'] }}">
            @if (! empty($pr['photo_card']))
              <div class="f1r-team-body is-framed"><img src="{{ asset(ltrim($pr['photo_card'], '/')) }}" alt="Foto {{ $pr['name'] }}" loading="lazy"></div>
            @endif
            <div class="f1r-team-info f1r-team-id">
              <p class="f1r-kl">{{ $pr['role'] ?? 'Team principal' }}{{ ! empty($pr['since']) ? ' · sejak '.$pr['since'] : '' }}</p>
              <h2 class="f1r-team-big">{{ $pr['name'] }}</h2>
              @if (! empty($pr['bio']))<p class="f1r-team-bio">{{ $pr['bio'] }}</p>@endif
            </div>
            <div class="f1r-team-info f1r-team-nums">
              <p class="f1r-kl">Musim {{ $year }} di bawah kepemimpinannya</p>
              <ul class="f1r-team-stats">
                <li><b>{{ $st['races'] }}</b><span>Balapan</span></li>
                <li><b>{{ $st['wins'] }}</b><span>Kemenangan</span></li>
                <li><b>{{ $st['podiums'] }}</b><span>Podium</span></li>
                <li><b>{{ $st['one_two'] }}</b><span>Finish 1-2</span></li>
              </ul>
            </div>
          </article>
        @endif
      </div>
      <span class="f1r-team-progress" aria-hidden="true"><i data-f1="team-progress"></i></span>
    </div>
  </section>

  <footer class="f1r-team-foot">
    <p class="f1r-note">DNS = terdaftar untuk tim tetapi tidak menyelesaikan satu lap pun. Data timing tidak membedakan tidak start dari berhenti sebelum lap pertama selesai. DNS tidak dihitung sebagai start.</p>
    <p class="f1r-note">* {{ $t['note'] }} Poin dihitung dari posisi finish (25-18-15-12-10-8-6-4-2-1), jadi bisa berbeda dari klasemen resmi.</p>
    @if (! empty($t['others']))
      <p class="f1r-note">Juga membela tim menurut data timing:
        {{ collect($t['others'])->map(fn ($o) => $o['name'].' ('.$o['starts'].' balapan, seri '.implode(', ', $o['rounds']).(! empty($o['dns_rounds']) ? '; DNS seri '.implode(', ', $o['dns_rounds']) : '').')')->implode('; ') }}.</p>
    @endif
    @if ($m)
      <p class="f1r-note">Model 3D:
        @if ($m['url'])<a href="{{ $m['url'] }}" target="_blank" rel="nofollow noopener">{{ $m['title'] }}</a>@else{{ $m['title'] }}@endif
        oleh
        @if ($m['author_url'])<a href="{{ $m['author_url'] }}" target="_blank" rel="nofollow noopener">{{ $m['author'] }}</a>@else{{ $m['author'] }}@endif
        di Sketchfab.</p>
    @endif
    <p class="f1r-note">Foto pembalap: formula1.com (musim {{ $year }}). Data principal dan spesifikasi mobil diisi manual.</p>
    @if ($pr && ! empty($pr['credit']))
      @php($cr = $pr['credit'])
      <p class="f1r-note">Foto {{ $pr['name'] }} (dipotong):
        {{ $cr['author'] ?: 'tanpa nama' }},
        @if (! empty($cr['license_url']))<a href="{{ $cr['license_url'] }}" target="_blank" rel="nofollow noopener license">{{ $cr['license'] }}</a>@else{{ $cr['license'] }}@endif,
        via @if (! empty($cr['source']))<a href="{{ $cr['source'] }}" target="_blank" rel="nofollow noopener">Wikimedia Commons</a>@else Wikimedia Commons @endif.</p>
    @endif
  </footer>
</main>
</body>
</html>
