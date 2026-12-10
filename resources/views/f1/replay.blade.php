<!DOCTYPE html>
<html lang="id">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>{{ $title }} — Replay peluang menang</title>
  <link rel="preconnect" href="https://fonts.googleapis.com">
  <link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
  <link href="https://fonts.googleapis.com/css2?family=Titillium+Web:wght@400;600;700;900&display=swap" rel="stylesheet">
  @vite(['resources/css/f1-replay.css', 'resources/js/f1-replay.js'])
</head>
<body class="f1r-page">
  <nav class="f1r-nav" aria-label="Navigasi Grand Prix">
    <a href="{{ route('f1.home') }}">← Semua GP {{ $year ?? '' }}</a>
    @if (! empty($sessions))
      <span class="f1r-nav-ses">Analisis sesi:
        @foreach ($sessions as $k => $label)<a href="{{ route('f1.session', ['race' => $race, 'session' => $k]) }}">{{ $label }}</a>@endforeach
      </span>
    @endif
    <span>
      @if (! empty($prev))<a href="{{ route('f1.replay', ['race' => $prev['slug']]) }}">‹ {{ $prev['name'] }}</a>@endif
      @if (! empty($next))<a href="{{ route('f1.replay', ['race' => $next['slug']]) }}">{{ $next['name'] }} ›</a>@endif
    </span>
  </nav>
  <x-f1-replay :src="route('f1.replay.data', ['race' => $race])" :refresh="$refresh" :timing="$timing ?? null" />
</body>
</html>
