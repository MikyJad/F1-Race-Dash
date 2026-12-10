@use('App\Support\F1Format', 'F')
@php
  $isQ = $key === 'kualifikasi';
  $CL = ['SOFT' => 'S', 'MEDIUM' => 'M', 'HARD' => 'H', 'INTERMEDIATE' => 'I', 'WET' => 'W', 'UNKNOWN' => '?'];
  // kelas warna untuk selisih: 0 = tercepat ... 4 = paling jauh. $k = skala (sektor lebih panjang dari tikungan)
  $heat = function (?float $v, float $k = 1.0): string {
      if ($v === null) return '';
      foreach ([0.005, 0.03, 0.07, 0.12] as $i => $t) {
          if ($v <= $t * $k) return 'h'.$i;
      }
      return 'h4';
  };
  $kindName = ['lurus' => 'Lurus', 'lambat' => 'Tikungan lambat', 'sedang' => 'Tikungan sedang', 'cepat' => 'Tikungan cepat'];
  $kindShort = ['lurus' => 'L', 'lambat' => 'Lb', 'sedang' => 'Sd', 'cepat' => 'Cp'];
  $runName = ['long' => 'Long run', 'quali' => 'One shot', 'short' => 'Run pendek'];
  $names = [];
  foreach ($all as $ss) {
      foreach (($ss['classification'] ?? $ss['results'] ?? []) as $x) $names[$x['code']] = $x['name'];
  }
  $who = fn (?string $c) => $c ? F::last($names[$c] ?? $c) : '—';
  $keys = array_keys($tabs);
  $prevKey = null;
  foreach ($keys as $i => $k) if ($k === $key && $i > 0) $prevKey = $keys[$i - 1];
@endphp
<!DOCTYPE html>
<html lang="id">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>{{ $s['name'] }} — {{ $title }}</title>
  <link rel="preconnect" href="https://fonts.googleapis.com">
  <link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
  <link href="https://fonts.googleapis.com/css2?family=Titillium+Web:wght@400;600;700;900&display=swap" rel="stylesheet">
  @vite(['resources/css/f1-replay.css', 'resources/js/f1-session.js'])
</head>
<body class="f1r-page">
  <nav class="f1r-nav" aria-label="Navigasi">
    <a href="{{ route('f1.home') }}">← Semua GP {{ $year }}</a>
    <span>
      @if ($replay)<a href="{{ route('f1.replay', ['race' => $race]) }}">Replay balapan ›</a>@endif
    </span>
  </nav>
<main class="f1r-season f1r-ses">
  <header class="f1r-head">
    <div class="f1r-topline">
      <span class="f1r-tag">
        @if ($flag)<img class="f1r-cflag" src="{{ asset(ltrim($flag, '/')) }}" alt="" width="27" height="18">@else<span class="f1r-flag" aria-hidden="true"></span>@endif
        {{ $official }}
      </span>
      <span class="f1r-meta">{{ $circuit }}</span>
    </div>
    <h1 class="f1r-title">{{ $s['name'] }}</h1>
    <p class="f1r-meta">
      {{ $s['when'] }} waktu setempat{{ $s['daypart'] ? ' · '.$s['daypart'].' hari' : '' }}
      @if (! $isQ) · {{ $s['race_like'] ? 'jamnya mirip kualifikasi dan balapan' : 'lebih awal dari jam kualifikasi dan balapan' }}@endif
      @if (! empty($s['track_temp'])) · suhu lintasan {{ F::num($s['track_temp'][0], 1) }}–{{ F::num($s['track_temp'][1], 1) }} °C @endif
    </p>
    <nav class="f1r-ses-tabs" aria-label="Pilih sesi">
      @foreach ($tabs as $k => $label)
        <a href="{{ route('f1.session', ['race' => $race, 'session' => $k]) }}" @if ($k === $key) aria-current="page" @endif>{{ $label }}</a>
      @endforeach
      @if ($replay)<a href="{{ route('f1.replay', ['race' => $race]) }}">Balapan</a>@endif
    </nav>
  </header>

  <section class="f1r-card">
    <h2 class="f1r-ses-h">Ringkasan</h2>
    <ul class="f1r-ses-sum">
      @foreach ($s['summary'] ?? [] as $line)<li>{{ $line }}</li>@endforeach
    </ul>
  </section>

@if (! $isQ)
  {{-- ===================================================== LATIHAN BEBAS ===================================================== --}}
  <div class="f1r-ses-grid">
    <section class="f1r-card">
      <h2 class="f1r-ses-h">Klasemen sesi</h2>
      <p class="f1r-note">Lap tercepat tiap pembalap. Di latihan bebas tiap tim menjalankan program berbeda (muatan bahan bakar, mode mesin, compound), jadi urutan ini belum tentu menggambarkan kecepatan sebenarnya.</p>
      <div class="f1r-ses-scroll">
        <table class="f1r-ses-table">
          <thead><tr><th>Pos</th><th>Pembalap</th><th class="r">Lap terbaik</th><th class="r">Selisih</th><th>Ban</th><th class="r">Lap</th></tr></thead>
          <tbody>
            @foreach ($s['classification'] as $x)
              <tr>
                <td class="f1r-ses-pos">{{ $x['pos'] }}</td>
                <td><span class="f1r-ses-drv" style="--c: {{ $x['color'] }}"><b>{{ $x['name'] }}</b><small>{{ $x['team'] }}</small></span></td>
                <td class="r num">{{ F::lap($x['best']) }}</td>
                <td class="r num">{{ F::gap($x['gap']) }}</td>
                <td><i class="f1r-cmp f1r-cmp-{{ strtolower($x['compound']) }}" title="{{ F::compound($x['compound']) }}">{{ $CL[$x['compound']] ?? '?' }}</i></td>
                <td class="r num">{{ $x['laps'] }}</td>
              </tr>
            @endforeach
          </tbody>
        </table>
      </div>
    </section>

    <section class="f1r-card">
      <h2 class="f1r-ses-h">Prediksi setelah {{ $s['label'] }}</h2>
      <p class="f1r-note">Berdasarkan {{ implode(', ', $s['prediction']['basis']) }}. Sesi yang jamnya mirip dengan kualifikasi dan balapan diberi bobot dua kali lipat karena kondisi lintasannya paling representatif.</p>
      @php($prevPred = $prevKey && isset($all[$prevKey]['prediction']) ? $all[$prevKey]['prediction'] : null)
      @foreach (['quali' => ['Peluang pole', 'p_pole'], 'race' => ['Peluang menang balapan', 'p_win']] as $pk => [$ptitle, $pf])
        @php($before = $prevPred ? collect($prevPred[$pk])->pluck($pf, 'code') : null)
        <h3 class="f1r-kl f1r-ses-sub">{{ $ptitle }}</h3>
        <ol class="f1r-ses-bars">
          @foreach ($s['prediction'][$pk] as $x)
            <li style="--c: {{ $x['color'] }}">
              <span class="f1r-ses-bar-name">{{ F::last($x['name']) }}</span>
              <span class="f1r-ses-bar"><i style="width: {{ round(100 * $x[$pf], 1) }}%"></i></span>
              <b class="num">{{ F::pct($x[$pf]) }}</b>
              @if ($before)
                @php($d = $x[$pf] - ($before[$x['code']] ?? 0))
                <small class="f1r-ses-d {{ $d > 0.005 ? 'up' : ($d < -0.005 ? 'down' : '') }}">{{ abs($d) < 0.005 ? '=' : ($d > 0 ? '▲' : '▼').round(abs($d) * 100) }}</small>
              @endif
            </li>
          @endforeach
        </ol>
      @endforeach
      @if ($prevPred)<p class="f1r-note">▲▼ = perubahan poin persentase dibanding prediksi setelah {{ $all[$prevKey]['label'] }}.</p>@endif
      @if (! empty($s['prediction']['why']))<p class="f1r-ses-whylink"><a href="#alasan-prediksi">Kenapa model menjagokan mereka? ↓</a></p>@endif
      @if ($actual)
        <p class="f1r-ses-actual">Hasil sebenarnya:
          @if (! empty($actual['pole'])) pole <b>{{ $who($actual['pole']) }}</b>@endif
          @if (! empty($actual['winner'])) · pemenang <b>{{ $who($actual['winner']) }}</b>@endif
          @if (! empty($actual['podium'])) · podium {{ implode(', ', array_map($who, $actual['podium'])) }}@endif
        </p>
      @endif
    </section>
  </div>

  @if (! empty($s['prediction']['why']))
    @include('f1.partials.session-why', ['w' => $s['prediction']['why'], 'isQ' => false])
  @endif

  <section class="f1r-card">
    <h2 class="f1r-ses-h">Performa tim: one shot dan long run</h2>
    <p class="f1r-note">One shot = lap tercepat dengan ban baru dan bahan bakar sedikit, gambaran kecepatan di kualifikasi. Long run = pace rata-rata saat simulasi balapan. Keduanya sudah disetarakan ke ban Medium memakai selisih antar-compound yang terukur di sesi ini (Soft {{ F::gap($s['offsets']['oneshot']['SOFT'] ?? null) }} dtk, Hard {{ F::gap($s['offsets']['oneshot']['HARD'] ?? null) }} dtk untuk one shot).</p>
    @php($cmp = $s['compare'] ? collect($s['compare']['rows'])->keyBy('team') : null)
    @php($maxO = max(0.5, collect($s['teams'])->max('oneshot_gap') ?? 0))
    @php($maxL = max(0.5, collect($s['teams'])->max('longrun_gap') ?? 0))
    <div class="f1r-ses-scroll">
      <table class="f1r-ses-table f1r-ses-teams">
        <thead>
          <tr>
            <th>Tim</th>
            <th colspan="2">One shot</th>
            @if ($cmp)<th class="r">vs {{ $s['compare']['prev_label'] }}</th>@endif
            <th colspan="2">Long run</th>
            @if ($cmp)<th class="r">vs {{ $s['compare']['prev_label'] }}</th>@endif
          </tr>
        </thead>
        <tbody>
          @foreach ($s['teams'] as $t)
            @php($c = $cmp[$t['team']] ?? null)
            <tr style="--c: {{ $t['color'] }}">
              <td><span class="f1r-ses-team">{{ $t['team'] }}</span></td>
              <td class="num f1r-ses-rank">{{ $t['oneshot_rank'] ?? '—' }}</td>
              <td class="f1r-ses-gapbar">
                @if (isset($t['oneshot_gap']))
                  <span class="f1r-ses-bar is-gap"><i style="width: {{ max(2, round(100 * $t['oneshot_gap'] / $maxO, 1)) }}%"></i></span>
                  <span class="num">{{ F::gap($t['oneshot_gap'], 3, 'tercepat') }}</span>
                @else <span class="f1r-note">tidak ada</span> @endif
              </td>
              @if ($cmp)
                <td class="r num f1r-ses-cmp">
                  @if ($c && isset($c['oneshot_prev'], $c['oneshot_now']))
                    @php($d = $c['oneshot_now'] - $c['oneshot_prev'])
                    <span class="{{ $d < -0.05 ? 'up' : ($d > 0.05 ? 'down' : '') }}" title="{{ $s['compare']['prev_label'] }}: {{ F::gap($c['oneshot_prev'], 3, '0') }}, sekarang {{ F::gap($c['oneshot_now'], 3, '0') }}">{{ F::gap($d, 2, '±0') }}</span>
                  @endif
                </td>
              @endif
              <td class="num f1r-ses-rank">{{ $t['longrun_rank'] ?? '—' }}</td>
              <td class="f1r-ses-gapbar">
                @if (isset($t['longrun_gap']))
                  <span class="f1r-ses-bar is-gap"><i style="width: {{ max(2, round(100 * $t['longrun_gap'] / $maxL, 1)) }}%"></i></span>
                  <span class="num">{{ F::gap($t['longrun_gap'], 3, 'tercepat') }}</span>
                @else <span class="f1r-note">tidak ada long run</span> @endif
              </td>
              @if ($cmp)
                <td class="r num f1r-ses-cmp">
                  @if ($c && isset($c['longrun_prev'], $c['longrun_now']))
                    @php($d = $c['longrun_now'] - $c['longrun_prev'])
                    <span class="{{ $d < -0.05 ? 'up' : ($d > 0.05 ? 'down' : '') }}" title="{{ $s['compare']['prev_label'] }}: {{ F::gap($c['longrun_prev'], 3, '0') }}, sekarang {{ F::gap($c['longrun_now'], 3, '0') }}">{{ F::gap($d, 2, '±0') }}</span>
                  @endif
                </td>
              @endif
            </tr>
          @endforeach
        </tbody>
      </table>
    </div>
    @if ($cmp)<p class="f1r-note">Kolom "vs {{ $s['compare']['prev_label'] }}" = perubahan jarak ke tim tercepat dibanding {{ $s['compare']['prev_label'] }}, dalam detik. Hijau = makin dekat, merah = makin jauh. Perubahan juga bisa datang dari program yang berbeda, bukan hanya peningkatan mobil.</p>@endif
  </section>

  @if (! empty($s['corners']['map']))
    @include('f1.partials.session-map', ['ca' => $s['corners'], 'intro' => 'Dari telemetri lap tercepat tiap pembalap di sesi ini. Ingat, di latihan bebas lap tercepat bisa dicatat dengan ban dan muatan bahan bakar yang berbeda-beda.'])
  @endif

  <section class="f1r-card">
    <h2 class="f1r-ses-h">Simulasi balapan (long run)</h2>
    @if (! empty($s['chart']))
      @php($ch = $s['chart'])
      <p class="f1r-note">Waktu tiap lap dalam long run terpanjang tiap pembalap, dimulai dari lap pertama run itu. Makin ke bawah = makin lambat, jadi garis yang terus turun menandakan ban makin aus. Lap yang terganggu lalu lintas (lebih dari 1,5 dtk di atas median run) sudah dibuang. Mobil kedua dari tim yang sama digambar putus-putus.</p>
      <figure class="f1r-ses-fig">
        <svg viewBox="0 0 {{ $ch['w'] }} {{ $ch['h'] }}" role="img" aria-label="Grafik waktu lap long run">
          @foreach ($ch['yticks'] as $t)
            <line class="f1r-ses-grid-l" x1="{{ $ch['left'] }}" x2="{{ $ch['right'] }}" y1="{{ $t['y'] }}" y2="{{ $t['y'] }}"/>
            <text class="f1r-ses-ax" x="{{ $ch['left'] - 6 }}" y="{{ $t['y'] }}" text-anchor="end" dy="0.35em">{{ F::lap($t['t'], 1) }}</text>
          @endforeach
          @foreach ($ch['xticks'] as $t)
            <text class="f1r-ses-ax" x="{{ $t['x'] }}" y="{{ $ch['bottom'] + 18 }}" text-anchor="middle">{{ $t['n'] }}</text>
          @endforeach
          @foreach ($ch['lines'] as $l)
            <polyline class="f1r-ses-line{{ $l['top'] ? ' is-top' : '' }}" points="{{ $l['points'] }}" style="--c: {{ $l['color'] }}" @if ($l['dash']) stroke-dasharray="5 4" @endif><title>{{ $l['code'] }} ({{ $l['team'] }}), {{ F::compound($l['compound']) }}</title></polyline>
            @if ($l['top'])<text class="f1r-ses-lab" x="{{ $l['end'][0] + 5 }}" y="{{ $l['label_y'] }}" dy="0.35em" style="--c: {{ $l['color'] }}">{{ $l['code'] }}</text>@endif
          @endforeach
        </svg>
        <figcaption class="f1r-note">Sumbu datar: lap ke-n dalam run. Sumbu tegak: waktu lap (makin atas makin cepat). Label hanya untuk enam pace tercepat.</figcaption>
      </figure>
      @php($lrs = collect($s['longruns'])->sortBy(fn ($r) => $r['median'] - ($s['offsets']['longrun'][$r['compound']] ?? 0))->values())
      @php($lr0 = $lrs[0]['median'] - ($s['offsets']['longrun'][$lrs[0]['compound']] ?? 0))
      <div class="f1r-ses-scroll">
        <table class="f1r-ses-table">
          <thead><tr><th>Pembalap</th><th>Ban</th><th class="r">Lap</th><th class="r">Rata-rata</th><th class="r">Setara Medium</th><th class="r" title="Kenaikan waktu lap per lap umur ban, setelah dikoreksi bahan bakar yang terbakar">Degradasi/lap</th></tr></thead>
          <tbody>
            @foreach ($lrs as $r)
              @php($eq = $r['median'] - ($s['offsets']['longrun'][$r['compound']] ?? 0))
              <tr>
                <td><span class="f1r-ses-drv" style="--c: {{ $r['color'] }}"><b>{{ $r['name'] }}</b><small>{{ $r['team'] }}</small></span></td>
                <td><i class="f1r-cmp f1r-cmp-{{ strtolower($r['compound']) }}">{{ $CL[$r['compound']] ?? '?' }}</i> {{ $r['fresh'] ? 'baru' : 'bekas '.($r['life0'] - 1).' lap' }}</td>
                <td class="r num">{{ $r['laps'] }}</td>
                <td class="r num">{{ F::lap($r['median']) }}</td>
                <td class="r num">{{ F::gap($eq - $lr0, 3, 'tercepat') }}</td>
                <td class="r num">{{ $r['deg'] !== null ? F::gap($r['deg'], 2, '0,00') : '—' }}</td>
              </tr>
            @endforeach
          </tbody>
        </table>
      </div>
    @else
      <p class="f1r-note">Tidak ada long run di sesi ini (minimal 6 lap berturut-turut dengan usaha penuh). Biasanya tim memakai sesi ini untuk simulasi kualifikasi.</p>
    @endif
  </section>

  <section class="f1r-card">
    <h2 class="f1r-ses-h">Performa per compound</h2>
    <p class="f1r-note">Lap tercepat (one shot dan run pendek) dan pace long run, dipisah menurut ban yang dipakai. Angka di sini belum disetarakan antar-compound.</p>
    <div class="f1r-ses-comps">
      @foreach (['SOFT', 'MEDIUM', 'HARD'] as $comp)
        @php($os = $s['oneshot_by_compound'][$comp] ?? [])
        @php($lr = $s['longrun_by_compound'][$comp] ?? [])
        @if ($os || $lr)
          <div class="f1r-ses-comp">
            <h3><i class="f1r-cmp f1r-cmp-{{ strtolower($comp) }}">{{ $CL[$comp] }}</i> {{ F::compound($comp) }}</h3>
            @if ($os)
              <p class="f1r-kl">Lap tercepat · {{ count($os) }} pembalap</p>
              <ol class="f1r-ses-mini">
                @foreach (array_slice($os, 0, 5) as $x)
                  <li style="--c: {{ $x['color'] }}"><span>{{ F::last($x['name']) }}</span><b class="num">{{ F::lap($x['best']) }}</b><small class="num">{{ F::gap($x['gap']) }}</small></li>
                @endforeach
              </ol>
            @endif
            @if ($lr)
              <p class="f1r-kl">Long run · {{ count($lr) }} run</p>
              <ol class="f1r-ses-mini">
                @foreach (array_slice($lr, 0, 5) as $x)
                  <li style="--c: {{ $x['color'] }}"><span>{{ F::last($x['name']) }} <small>{{ $x['laps'] }} lap</small></span><b class="num">{{ F::lap($x['median']) }}</b><small class="num">{{ $x['deg'] !== null ? F::gap($x['deg'], 2, '0,00').'/lap' : '' }}</small></li>
                @endforeach
              </ol>
            @endif
          </div>
        @endif
      @endforeach
    </div>
  </section>

  <section class="f1r-card">
    <h2 class="f1r-ses-h">Semua run tiap pembalap</h2>
    <p class="f1r-note">Satu run = satu kali keluar pit sampai masuk lagi. <b>Long run</b>: minimal 6 lap cepat berturut-turut (simulasi balapan), angka = rata-rata. <b>One shot</b>: 1–3 lap cepat yang mendekati lap terbaik pembalap itu (simulasi kualifikasi), angka = lap tercepat. <b>Run pendek</b>: sisanya, biasanya uji setelan, aerodinamika, atau ban bekas.</p>
    @php($byDrv = collect($s['runs'])->groupBy('code'))
    <div class="f1r-ses-scroll">
      <table class="f1r-ses-table f1r-ses-runs">
        <thead><tr><th>Pembalap</th><th>Run (urut waktu)</th></tr></thead>
        <tbody>
          @foreach ($s['classification'] as $x)
            <tr>
              <td><span class="f1r-ses-drv" style="--c: {{ $x['color'] }}"><b>{{ F::last($x['name']) }}</b><small>{{ $x['team'] }}</small></span></td>
              <td>
                <ul class="f1r-ses-chips">
                  @foreach ($byDrv[$x['code']] ?? [] as $r)
                    <li class="f1r-ses-chip is-{{ $r['kind'] }}" title="Lap {{ $r['from'] }}–{{ $r['to'] }}, {{ F::compound($r['compound']) }} {{ $r['fresh'] ? 'baru' : 'bekas' }}">
                      <i class="f1r-cmp f1r-cmp-{{ strtolower($r['compound']) }}">{{ $CL[$r['compound']] ?? '?' }}</i>
                      <span>{{ $runName[$r['kind']] }}@if ($r['kind'] !== 'quali') · {{ $r['laps'] }} lap @endif</span>
                      <b class="num">{{ F::lap($r['kind'] === 'long' ? $r['median'] : $r['best']) }}</b>
                    </li>
                  @endforeach
                </ul>
              </td>
            </tr>
          @endforeach
        </tbody>
      </table>
    </div>
  </section>

  <details class="f1r-card f1r-method f1r-gloss">
    <summary class="f1r-ses-h">Cara analisis ini dibuat</summary>
    <ul>
      <li>Hanya lap di bawah bendera hijau yang dihitung; in-lap, out-lap, dan lap yang dihapus karena track limits dibuang. Lap dengan usaha penuh = paling lambat 110% dari lap tercepat sesi.</li>
      <li>Pace long run = median waktu lap dalam run. Degradasi = kemiringan waktu lap terhadap umur ban, ditambah 0,06 dtk/lap untuk bahan bakar yang terbakar.</li>
      <li>Penyetaraan antar-compound memakai selisih median lapangan kalau ada minimal tiga data, kalau tidak memakai perkiraan umum (Soft sekitar 0,45 dtk lebih cepat dari Medium untuk satu lap).</li>
      <li>Prediksi memakai simulasi Monte Carlo 20.000 kali. Pace dari sesi yang lebih akhir dan sesi yang jamnya mirip kualifikasi (selisih paling lama 1,5 jam) diberi bobot lebih besar. Selisih antar-tim dikecilkan karena muatan bahan bakar dan mode mesin di latihan bebas tidak diketahui. Pembalap yang tidak ikut sebuah sesi (digantikan rookie di FP1) memakai angka rekan setimnya.</li>
      <li>Yang tidak bisa dilihat dari data: muatan bahan bakar sebenarnya, mode mesin, dan perubahan setelan. Bacalah angka-angka ini sebagai petunjuk, bukan kepastian.</li>
    </ul>
  </details>

@else
  {{-- ===================================================== KUALIFIKASI ===================================================== --}}
  <div class="f1r-ses-grid">
    <section class="f1r-card">
      <h2 class="f1r-ses-h">Hasil kualifikasi</h2>
      <p class="f1r-note">Lap ideal = gabungan sektor terbaik pembalap itu sepanjang kualifikasi. "Tersisa" = selisih lap terbaik dengan lap idealnya: makin kecil, makin rapi one shot-nya. Belum termasuk penalti grid.</p>
      <div class="f1r-ses-scroll">
        <table class="f1r-ses-table">
          <thead><tr><th>Pos</th><th>Pembalap</th><th class="r">Q1</th><th class="r">Q2</th><th class="r">Q3</th><th class="r">Selisih</th><th class="r">Tersisa</th></tr></thead>
          <tbody>
            @php($prevOut = null)
            @foreach ($s['results'] as $x)
              @if ($x['out'] !== $prevOut && $x['pos'] > 1)
                <tr class="f1r-ses-cut"><td colspan="7">{{ $x['out'] === 'Q2' ? 'Tersingkir di Q2' : 'Tersingkir di Q1' }}</td></tr>
              @endif
              @php($prevOut = $x['out'])
              <tr>
                <td class="f1r-ses-pos">{{ $x['pos'] }}</td>
                <td><span class="f1r-ses-drv" style="--c: {{ $x['color'] }}"><b>{{ $x['name'] }}</b><small>{{ $x['team'] }}</small></span></td>
                <td class="r num">{{ F::lap($x['q1']) }}</td>
                <td class="r num">{{ $x['q2'] ? F::lap($x['q2']) : '' }}</td>
                <td class="r num">{{ $x['q3'] ? F::lap($x['q3']) : '' }}</td>
                <td class="r num">{{ F::gap($x['gap'], 3, 'pole') }}</td>
                <td class="r num f1r-ses-left {{ ($x['left'] ?? 0) <= 0.03 ? 'is-good' : (($x['left'] ?? 0) >= 0.12 ? 'is-bad' : '') }}">{{ $x['left'] !== null ? F::num($x['left']) : '—' }}</td>
              </tr>
            @endforeach
          </tbody>
        </table>
      </div>
      @if (! empty($s['cut']))
        <p class="f1r-note">
          @foreach ($s['cut'] as $q => $c)
            Batas lolos {{ $q }}: {{ F::lap($c['in']) }} (tersingkir dengan {{ F::lap($c['out']) }}, selisih {{ F::num($c['out'] - $c['in']) }} dtk).
          @endforeach
        </p>
      @endif
    </section>

    <section class="f1r-card">
      <h2 class="f1r-ses-h">Prediksi pemenang balapan</h2>
      <p class="f1r-note">Berdasarkan {{ implode(', ', $s['prediction']['basis']) }}: start dari grid hasil kualifikasi, pace balapan separuh dari kecepatan di kualifikasi dan separuh dari long run di latihan bebas. Simulasi menghitung biaya menyalip dan kemungkinan safety car.</p>
      @php($pb = $s['pred_before'] ?? null)
      <ol class="f1r-ses-bars">
        @foreach ($s['prediction']['race'] as $x)
          <li style="--c: {{ $x['color'] }}">
            <span class="f1r-ses-bar-name">{{ F::last($x['name']) }}</span>
            <span class="f1r-ses-bar"><i style="width: {{ round(100 * $x['p_win'], 1) }}%"></i></span>
            <b class="num">{{ F::pct($x['p_win']) }}</b>
            @if ($pb)
              @php($d = $x['p_win'] - ($pb['win'][$x['code']] ?? 0))
              <small class="f1r-ses-d {{ $d > 0.005 ? 'up' : ($d < -0.005 ? 'down' : '') }}">{{ abs($d) < 0.005 ? '=' : ($d > 0 ? '▲' : '▼').round(abs($d) * 100) }}</small>
            @endif
          </li>
        @endforeach
      </ol>
      <p class="f1r-note">Peluang naik podium:
        {{ collect($s['prediction']['race'])->map(fn ($x) => F::last($x['name']).' '.F::pct($x['p_podium']))->implode(', ') }}.
        @if ($pb) ▲▼ = perubahan dibanding prediksi setelah {{ $pb['label'] }}. @endif
      </p>
      @if (! empty($s['prediction']['why']))<p class="f1r-ses-whylink"><a href="#alasan-prediksi">Kenapa model menjagokan {{ F::last($s['prediction']['race'][0]['name']) }}? ↓</a></p>@endif
      @if ($pb)
        @php($pp = collect($pb['pole'])->sortDesc()->take(3))
        <p class="f1r-note">Sebelum kualifikasi, peluang pole terbesar: {{ $pp->map(fn ($p, $c) => $who($c).' '.F::pct($p))->implode(', ') }}. Pole akhirnya diraih {{ $who($s['results'][0]['code']) }}.</p>
      @endif
      @if ($actual && ! empty($actual['winner']))
        <p class="f1r-ses-actual">Hasil balapan sebenarnya: pemenang <b>{{ $who($actual['winner']) }}</b> · podium {{ implode(', ', array_map($who, $actual['podium'] ?? [])) }}
          @if ($replay) · <a href="{{ route('f1.replay', ['race' => $race]) }}">lihat replay</a>@endif
        </p>
      @endif
    </section>
  </div>

  @if (! empty($s['prediction']['why']))
    @include('f1.partials.session-why', ['w' => $s['prediction']['why'], 'isQ' => true])
  @endif

  @if (! empty($s['sectors']))
    <section class="f1r-card">
      <h2 class="f1r-ses-h">Sektor terbaik tiap tim</h2>
      <p class="f1r-note">Sektor tercepat dari kedua mobil sepanjang kualifikasi, dibanding tim tercepat di sektor itu. Warna makin terang = makin dekat dengan yang tercepat.</p>
      <div class="f1r-ses-scroll">
        <table class="f1r-ses-table f1r-ses-sec">
          <thead><tr><th>Tim</th><th class="r">Sektor 1</th><th class="r">Sektor 2</th><th class="r">Sektor 3</th><th class="r">Lap ideal tim</th></tr></thead>
          <tbody>
            @foreach ($s['sectors'] as $t)
              <tr style="--c: {{ $t['color'] }}">
                <td><span class="f1r-ses-team">{{ $t['team'] }}</span></td>
                @foreach ($t['gaps'] as $i => $g)
                  <td class="r num"><span class="f1r-ses-heat {{ $heat($g, 3) }}" title="{{ F::num($t['bs'][$i]) }} dtk, peringkat {{ $t['rank'][$i] }}">{{ F::gap($g, 3, F::num($t['bs'][$i])) }}</span></td>
                @endforeach
                <td class="r num">{{ F::lap($t['ideal']) }} <small>{{ F::gap($t['ideal_gap']) }}</small></td>
              </tr>
            @endforeach
          </tbody>
        </table>
      </div>
    </section>
  @endif

  @if (! empty($s['corners']['map']))
    @include('f1.partials.session-map', ['ca' => $s['corners'], 'intro' => 'Dari telemetri lap terbaik tiap pembalap di kualifikasi. Lintasan dibagi per tikungan (dari titik pengereman sampai keluar tikungan) dan lintasan lurus di antaranya.'])
  @endif

  @if (! empty($s['corners']))
    @php($ca = $s['corners'])
    <section class="f1r-card">
      <h2 class="f1r-ses-h">Per tikungan: di mana waktu didapat dan hilang</h2>
      <p class="f1r-note">Dari telemetri lap terbaik mobil tercepat tiap tim. Lintasan dibagi per tikungan (dari titik pengereman sampai keluar tikungan) dan lintasan lurus di antaranya. Angka = selisih waktu ke tim tercepat di segmen itu (dtk). Kecepatan apex diambil dari lap pole.</p>
      <div class="f1r-ses-scroll">
        <table class="f1r-ses-table f1r-ses-heatmap">
          <thead>
            <tr>
              <th>Tim</th>
              @foreach ($ca['segments'] as $g)
                <th class="c" title="{{ $kindName[$g['kind']] }}, {{ $g['len'] }} m">{{ $g['label'] === 'Lurus utama' ? 'Lurus' : str_replace('Lurus ', 'L ', $g['label']) }}</th>
              @endforeach
              <th class="r">Lap</th>
            </tr>
            <tr class="f1r-ses-kind">
              <th></th>
              @foreach ($ca['segments'] as $g)
                <th class="c"><span class="k-{{ $g['kind'] }}">{{ $g['kind'] === 'lurus' ? '—' : ($g['apex'] ?? '') }}</span></th>
              @endforeach
              <th></th>
            </tr>
          </thead>
          <tbody>
            @foreach ($ca['teams'] as $z)
              <tr style="--c: {{ $z['color'] }}">
                <td><span class="f1r-ses-team">{{ $z['team'] }} <small>{{ $z['code'] }}</small></span></td>
                @foreach ($z['delta'] as $i => $d)
                  <td class="c num"><span class="f1r-ses-heat {{ $heat($d) }}" title="{{ $ca['segments'][$i]['label'] }}: {{ F::gap($d, 3, 'tercepat') }}">{{ $d < 0.0005 ? '●' : F::num($d, 2) }}</span></td>
                @endforeach
                <td class="r num">{{ F::gap($z['gap'], 3, '—') }}</td>
              </tr>
            @endforeach
          </tbody>
        </table>
      </div>
      <p class="f1r-note">Baris kedua kepala tabel = kecepatan minimum (km/jam) di tiap tikungan pada lap pole. Warna: <span class="k-lambat">lambat (&lt;140)</span>, <span class="k-sedang">sedang (140–220)</span>, <span class="k-cepat">cepat (&gt;220)</span>. ● = tercepat di segmen itu.</p>
    </section>

    <section class="f1r-card">
      <h2 class="f1r-ses-h">Kelebihan dan kelemahan tiap mobil</h2>
      <p class="f1r-note">Untuk tiap tim, ketertinggalan total dibagi rata ke semua segmen menurut lamanya. Yang dihitung adalah sisanya: segmen tempat tim itu kehilangan waktu lebih banyak dari yang wajar (kelemahan) atau lebih sedikit (kelebihan). Dengan begitu tim di belakang pun tetap terlihat kelebihannya.</p>
      <div class="f1r-ses-cars">
        @foreach ($ca['teams'] as $z)
          <article class="f1r-ses-car" style="--c: {{ $z['color'] }}">
            <h3><span class="f1r-ses-team">{{ $z['team'] }}</span> <small>{{ $z['code'] }} · {{ F::gap($z['gap'], 3, 'tercepat') }}</small></h3>
            <dl class="f1r-ses-prof">
              @foreach ($z['profile'] as $k => $v)
                @if ($v !== null)
                  <div>
                    <dt>{{ $kindName[$k] }}</dt>
                    <dd>
                      <span class="f1r-ses-div"><i class="{{ $v < 0 ? 'is-good' : 'is-bad' }}" style="width: {{ min(50, round(abs($v) / 0.4 * 50, 1)) }}%"></i></span>
                      <span class="num {{ $v < -0.02 ? 'up' : ($v > 0.02 ? 'down' : '') }}">{{ F::gap($v, 2, '0,00') }}</span>
                    </dd>
                  </div>
                @endif
              @endforeach
            </dl>
            <p class="f1r-ses-sw">
              @if ($z['strengths'])<span class="up">Kuat:</span> {{ collect($z['strengths'])->map(fn ($w) => $w['label'])->implode(', ') }}@endif
              @if ($z['strengths'] && $z['weaknesses']) · @endif
              @if ($z['weaknesses'])<span class="down">Lemah:</span> {{ collect($z['weaknesses'])->map(fn ($w) => $w['label'])->implode(', ') }}@endif
            </p>
            <p class="f1r-note">Kecepatan puncak {{ $z['vmax'] }} km/jam (peringkat {{ $z['vmax_rank'] }})</p>
          </article>
        @endforeach
      </div>
      <p class="f1r-note">Angka negatif (hijau) = lebih baik dari yang wajar menurut kecepatan keseluruhan tim itu; positif (merah) = lebih buruk. Hanya satu lap per tim, jadi kesalahan kecil pembalap di satu tikungan ikut terbaca.</p>
    </section>
  @endif

  <details class="f1r-card f1r-method f1r-gloss">
    <summary class="f1r-ses-h">Cara analisis ini dibuat</summary>
    <ul>
      <li>Urutan kualifikasi disusun dari lap valid di tiap segmen (Q3, lalu Q2, lalu Q1). Lap yang dihapus karena track limits tidak dihitung.</li>
      <li>Segmen tikungan dimulai paling jauh 250 m sebelum titik tikungan dan berakhir paling jauh 200 m sesudahnya; batasnya tidak melewati titik tengah ke tikungan berikutnya. Jumlah semua segmen sama dengan waktu satu lap.</li>
      <li>Kategori tikungan ditentukan dari kecepatan minimum di lap pole: lambat di bawah 140 km/jam, sedang 140–220, cepat di atas 220.</li>
      <li>Prediksi balapan memakai simulasi Monte Carlo 20.000 kali: pace tiap mobil diberi ketidakpastian, start dari grid, biaya menyalip 0,5 dtk per mobil, dan peluang safety car 50% yang merapatkan jarak. Strategi pit dan degradasi detail ada di model replay balapan.</li>
    </ul>
  </details>
@endif

  <p class="f1r-foot">Data timing dan telemetri: Formula 1 via FastF1 / TracingInsights. Analisis dan prediksi dibuat otomatis, bukan sumber resmi.</p>
</main>
</body>
</html>
