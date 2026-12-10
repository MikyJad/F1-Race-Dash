{{-- Peta sirkuit per segmen. $ca = data `corners` sesi (segments, drivers, teams, map). Tanpa JS: warna = tim tercepat. --}}
@php
  $m = $ca['map'];
  $pad = 70;
  // tim tercepat di tiap segmen (delta 0) untuk tampilan awal
  $owner = [];
  foreach ($ca['segments'] as $i => $g) {
      $best = null;
      foreach ($ca['teams'] as $z) {
          if ($best === null || $z['delta'][$i] < $best['delta'][$i]) $best = $z;
      }
      $owner[$i] = $best;
  }
  $mapData = [
      'segments' => collect($ca['segments'])->map(fn ($g) => ['label' => $g['label'], 'kind' => $g['kind'], 'ref' => $g['ref']])->all(),
      'drivers' => collect($ca['drivers'])->map(fn ($d) => collect($d)->only(['code', 'name', 'team', 'color', 'compound', 'seg', 'lap'])->all())->all(),
  ];
@endphp
<section class="f1r-card f1r-ses-map" data-f1="map">
  <h2 class="f1r-ses-h">Peta sirkuit: di mana tiap mobil cepat</h2>
  <p class="f1r-note">{{ $intro }} Pilih tim atau pembalap untuk melihat di segmen mana ia kehilangan atau mendapat waktu, atau bandingkan langsung dengan tim/pembalap lain. Arahkan kursor ke lintasan untuk melihat angkanya.</p>

  <div class="f1r-ses-mapctl" data-f1="map-ctl" hidden>
    <div class="f1r-ses-seg2" role="group" aria-label="Lihat berdasarkan">
      <button type="button" data-mode="team" aria-pressed="true">Tim</button>
      <button type="button" data-mode="driver" aria-pressed="false">Pembalap</button>
    </div>
    <label>Pilih <select data-f1="map-pick"></select></label>
    <label>Bandingkan dengan <select data-f1="map-vs"></select></label>
  </div>

  <div class="f1r-ses-mapwrap">
    <svg class="f1r-ses-trk" viewBox="{{ -$pad }} {{ -$pad }} {{ $m['w'] + 2 * $pad }} {{ $m['h'] + 2 * $pad }}" role="img" aria-label="Layout sirkuit per segmen">
      @foreach ($m['segs'] as $d)<path class="f1r-ses-trk-base" d="{{ $d }}"/>@endforeach
      @foreach ($m['segs'] as $i => $d)
        <path class="f1r-ses-trk-seg" data-i="{{ $i }}" d="{{ $d }}" style="stroke: {{ $owner[$i]['color'] }}"><title>{{ $ca['segments'][$i]['label'] }}: tercepat {{ $owner[$i]['team'] }}</title></path>
      @endforeach
      <circle class="f1r-ses-trk-start" cx="{{ $m['start'][0] }}" cy="{{ $m['start'][1] }}" r="11"/>
      @foreach ($m['corners'] as $c)
        <text class="f1r-ses-trk-lab" x="{{ $c['lx'] }}" y="{{ $c['ly'] }}" text-anchor="middle" dy="0.35em">{{ $c['n'] }}</text>
      @endforeach
    </svg>
    <aside class="f1r-ses-mapinfo" data-f1="map-info" aria-live="polite">
      <p class="f1r-kl">Tercepat di tiap segmen</p>
      <ul class="f1r-ses-maplist">
        @foreach (collect($owner)->groupBy('team') as $team => $segs)
          <li style="--c: {{ $segs[0]['color'] }}"><span class="f1r-ses-team">{{ $team }}</span> <b>{{ count($segs) }} segmen</b></li>
        @endforeach
      </ul>
    </aside>
  </div>
  <p class="f1r-ses-maplegend" data-f1="map-legend"></p>
  <script type="application/json" data-f1="map-data">@json($mapData)</script>
</section>
