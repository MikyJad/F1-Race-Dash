<!DOCTYPE html>
<html lang="id">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>F1 {{ $year }} — Pilih Grand Prix</title>
  <link rel="preconnect" href="https://fonts.googleapis.com">
  <link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
  <link href="https://fonts.googleapis.com/css2?family=Titillium+Web:wght@400;600;700;900&display=swap" rel="stylesheet">
  @vite(['resources/css/f1-replay.css'])
</head>
<body class="f1r-page">
<main class="f1r-season">
  <header class="f1r-head">
    <div class="f1r-topline">
      <span class="f1r-tag"><span class="f1r-flag" aria-hidden="true"></span>Musim {{ $year }}</span>
      <span class="f1r-meta">{{ $ready }} dari {{ count($races) }} balapan sudah bisa diputar ulang</span>
    </div>
    <h1 class="f1r-title">Pilih Grand Prix</h1>
    <p class="f1r-lede">Pilih satu balapan untuk memutarnya ulang lap demi lap. Anda bisa melihat bagaimana peluang menang tiap pembalap naik turun, strategi ban yang dipilih tiap tim, serta siapa yang tercepat di setiap lap dan sektor.</p>
    @if (! empty($teams))
      <p class="f1r-season-teams">Profil tim:
        @foreach ($teams as $slug => $tm)
          <a href="{{ route('f1.team', ['team' => $slug]) }}" style="--c: {{ $tm['color'] }}">{{ $tm['name'] }}</a>
        @endforeach
      </p>
    @endif
  </header>

  @if (! count($races))
    <p class="f1r-note">Data musim ini belum tersedia. Jalankan <code>py tools/build_season.py</code> dari folder proyek untuk membuatnya.</p>
  @endif

  <ol class="f1r-gps">
    @foreach ($races as $r)
      <li>
        {{-- Kartu = div; tautan utama di nama GP dibentangkan menutupi kartu (::after), tombol sesi di atasnya.
             Tidak memakai <a> untuk seluruh kartu karena tautan tidak boleh bersarang. --}}
        <div class="f1r-gp {{ $r['ready'] ? 'is-on' : 'is-off' }}{{ ! empty($r['sessions']) ? ' has-ses' : '' }}" style="--c: {{ $r['color'] }}">
          <div class="f1r-gp-top">
            <span class="f1r-gp-round">{{ isset($r['round']) ? 'Seri '.$r['round'] : '' }}</span>
            <span>{{ $r['date_text'] ?? '' }}</span>
          </div>
          <h2 class="f1r-gp-name">
            @if ($r['ready'])<a class="f1r-gp-link" href="{{ route('f1.replay', ['race' => $r['slug']]) }}">{{ $r['name'] }}</a>@else{{ $r['name'] }}@endif
          </h2>
          <p class="f1r-gp-circuit">{{ $r['circuit'] ?? '' }}@if (! empty($r['laps'])) · {{ $r['laps'] }} lap @endif</p>

          <div class="f1r-gp-track">
            @if (! empty($r['track']))
              @php($t = $r['track'])
              {{-- jari-jari titik start dalam satuan viewBox, supaya di layar ukurannya sama di semua kartu (kotak 4:3) --}}
              @php($dot = round(0.095 * max(($t['w'] + 100) / 4, ($t['h'] + 100) / 3), 1))
              <svg viewBox="-50 -50 {{ $t['w'] + 100 }} {{ $t['h'] + 100 }}" role="img" aria-label="Layout sirkuit {{ $r['circuit'] ?? $r['name'] }}">
                <path class="f1r-gp-trk-base" d="{{ $t['d'] }}"/>
                <path class="f1r-gp-trk" d="{{ $t['d'] }}"/>
                <circle class="f1r-gp-trk-start" cx="{{ $t['start'][0] }}" cy="{{ $t['start'][1] }}" r="{{ $dot }}"/>
              </svg>
            @endif
          </div>

          @if ($r['ready'] && ! empty($r['winner']))
            @php($w = $r['winner'])
            <div class="f1r-gp-win">
              <span class="f1r-gp-photo">
                @if (! empty($w['photo']))
                  <img src="{{ asset(ltrim($w['photo'], '/')) }}" alt="Foto {{ $w['name'] }}" width="64" height="64" loading="lazy">
                @else
                  <b>{{ $w['code'] }}</b>
                @endif
              </span>
              <span class="f1r-gp-who">
                <span class="f1r-kl">Pemenang</span>
                <b>{{ $w['name'] }}</b>
                <span class="f1r-gp-team">{{ $w['team'] }}</span>
              </span>
            </div>
            @if (count($r['podium'] ?? []) > 1)
              <p class="f1r-gp-pod">
                @foreach (array_slice($r['podium'], 1) as $i => $p)
                  <span><small>P{{ $i + 2 }}</small> {{ $p['code'] }}</span>
                @endforeach
              </p>
            @endif
          @elseif (! empty($r['error']))
            <p class="f1r-gp-status">Data balapan ini gagal diproses</p>
          @else
            <p class="f1r-gp-status">Balapan belum digelar. Replay tersedia setelah balapan selesai{{ ! empty($r['sessions']) ? ', tapi analisis latihan bebas dan kualifikasi sudah bisa dibuka' : '' }}.</p>
          @endif

          @if (! empty($r['sessions']))
            <nav class="f1r-gp-ses" aria-label="Analisis sesi {{ $r['name'] }}">
              <span class="f1r-kl">Analisis sesi</span>
              @foreach ($r['sessions'] as $k => $label)
                <a href="{{ route('f1.session', ['race' => $r['slug'], 'session' => $k]) }}">{{ $label }}</a>
              @endforeach
            </nav>
          @endif
        </div>
      </li>
    @endforeach
  </ol>

  <p class="f1r-foot">Data timing: Formula 1 via FastF1 / TracingInsights. Foto pembalap: formula1.com. Prediksi berasal dari model Monte Carlo, bukan sumber resmi.</p>
</main>
</body>
</html>
