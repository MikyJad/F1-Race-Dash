{{-- Panel "Kenapa model menjagokan ...": $w = prediction.why, $isQ = halaman kualifikasi. Teks dari data lewat {{ }}. --}}
@php
  $cell = function ($c) {
      if ($c === null) return '—';
      return ($c['v'] < 0.0005 ? '0' : '+'.number_format($c['v'], 3, ',', '')).($c['mate'] ? '*' : '');
  };
  $rel = fn ($v) => $v === null ? '—' : ($v < 0.0005 ? '0' : '+'.number_format($v, 3, ',', ''));
  $hasMate = false;
@endphp
@if (! $isQ)
  @php($fp = $w['pole_rows'][0])
  @php($fr = $w['race_rows'][0])
  <details class="f1r-card f1r-why f1r-ses-why" id="alasan-prediksi">
    <summary>
      <span>Kenapa model menjagokan <b style="color: {{ $fp['color'] }}">{{ \App\Support\F1Format::last($fp['name']) }}</b> untuk pole
        @if ($fr['code'] !== $fp['code'])
          dan <b style="color: {{ $fr['color'] }}">{{ \App\Support\F1Format::last($fr['name']) }}</b> untuk menang?
        @else
          dan kemenangan?
        @endif
      </span>
      <span class="f1r-why-hint" aria-hidden="true"></span>
    </summary>
    <ol class="f1r-why-steps">
      <li><b>Mengukur kecepatan di tiap sesi.</b> One shot = lap tercepat dari simulasi kualifikasi atau run pendek, disetarakan ke ban Medium. Long run = rata-rata waktu lap dari long run terpanjang. Keduanya dihitung sebagai selisih ke pembalap tercepat di sesi itu.</li>
      <li><b>Menggabungkan sesi.</b> Rata-rata berbobot dengan bobot {{ collect($w['weights'])->map(fn ($x) => $x['label'].' ×'.number_format($x['w'], 2, ',', ''))->implode(', ') }}. Sesi yang jamnya mirip kualifikasi dikali 2, dan sesi yang lebih akhir dikali 1,25 per langkah.</li>
      <li><b>Mengecilkan selisih.</b> Muatan bahan bakar dan mode mesin di latihan bebas tidak diketahui, jadi selisih one shot dikali 0,85, dan pace balapan (separuh long run, separuh one shot) dikali 0,6.</li>
      <li><b>Menyimulasikan akhir pekan {{ number_format(20000, 0, ',', '.') }} kali.</b> Tiap simulasi berisi kualifikasi acak lalu balapan {{ $w['laps'] }} lap dengan variasi pace, biaya menyalip, dan kadang safety car. Peluang = persentase simulasi yang dimenangkan.</li>
    </ol>

    <h3 class="f1r-kl">Pole position</h3>
    <ul class="f1r-why-text">@foreach ($w['pole_text'] as $t)<li>{{ $t }}</li>@endforeach</ul>
    <div class="f1r-ses-scroll">
      <table class="f1r-ses-table f1r-why-tab">
        <thead><tr><th>Pembalap</th>@foreach ($w['sessions'] as $l)<th class="r">One shot {{ $l }}</th>@endforeach<th class="r">Berbobot</th><th class="r">Peluang pole</th></tr></thead>
        <tbody>
          @foreach ($w['pole_rows'] as $r)
            <tr>
              <td><span class="f1r-ses-team" style="--c: {{ $r['color'] }}">{{ \App\Support\F1Format::last($r['name']) }}</span></td>
              @foreach ($r['s'] as $c)@php($hasMate = $hasMate || ($c['mate'] ?? false))<td class="r num">{{ $cell($c) }}</td>@endforeach
              <td class="r num f1r-why-sum">{{ $rel($r['avg']) }}</td>
              <td class="r num">{{ \App\Support\F1Format::pct($r['p']) }}</td>
            </tr>
          @endforeach
        </tbody>
      </table>
    </div>

    <h3 class="f1r-kl">Kemenangan balapan</h3>
    <ul class="f1r-why-text">@foreach ($w['race_text'] as $t)<li>{{ $t }}</li>@endforeach</ul>
    <div class="f1r-ses-scroll">
      <table class="f1r-ses-table f1r-why-tab">
        <thead><tr><th>Pembalap</th>@foreach ($w['sessions'] as $l)<th class="r">Long run {{ $l }}</th>@endforeach<th class="r">Long run berbobot</th><th class="r">One shot berbobot</th><th class="r">Pace balapan</th><th class="r">Peluang menang</th></tr></thead>
        <tbody>
          @foreach ($w['race_rows'] as $r)
            <tr>
              <td><span class="f1r-ses-team" style="--c: {{ $r['color'] }}">{{ \App\Support\F1Format::last($r['name']) }}</span></td>
              @foreach ($r['s'] as $c)@php($hasMate = $hasMate || ($c['mate'] ?? false))<td class="r num">{{ $cell($c) }}</td>@endforeach
              <td class="r num">{{ $rel($r['lr']) }}</td>
              <td class="r num">{{ $rel($r['os']) }}</td>
              <td class="r num f1r-why-sum">{{ $rel($r['pace']) }}</td>
              <td class="r num">{{ \App\Support\F1Format::pct($r['p']) }}</td>
            </tr>
          @endforeach
        </tbody>
      </table>
    </div>
    <p class="f1r-note">Semua angka dalam detik di belakang yang tercepat (0 = tercepat). "Pace balapan" = selisih per lap yang dipakai simulasi, sudah dikecilkan. — = tidak ada data di sesi itu.@if ($hasMate) * = memakai catatan rekan setim karena pembalap itu tidak turun atau tidak punya run yang sesuai.@endif</p>
  </details>
@else
  @php($f = $w['rows'][0])
  <details class="f1r-card f1r-why f1r-ses-why" id="alasan-prediksi">
    <summary>
      <span>Kenapa model menjagokan <b style="color: {{ $f['color'] }}">{{ \App\Support\F1Format::last($f['name']) }}</b> untuk menang?</span>
      <span class="f1r-why-hint" aria-hidden="true"></span>
    </summary>
    <ol class="f1r-why-steps">
      <li><b>Posisi start.</b> Grid diambil dari hasil kualifikasi (belum termasuk penalti grid).</li>
      <li><b>Pace balapan.</b> Separuh dari selisih lap terbaik di kualifikasi (kecepatan murni mobil, tapi tanpa bahan bakar penuh) dan separuh dari long run berbobot di latihan bebas, yang selisihnya dikali 0,6 karena muatan bahan bakarnya tidak diketahui.</li>
      <li><b>Nilai posisi start.</b> Tiap posisi grid bernilai sekitar 0,35 dtk, dan menyalip memakan 0,5 dtk per mobil yang dilewati.</li>
      <li><b>Menyimulasikan balapan {{ number_format(20000, 0, ',', '.') }} kali</b> ({{ $w['laps'] }} lap) dengan variasi pace ±0,22 dtk per lap dan peluang safety car 50% yang merapatkan jarak.</li>
    </ol>
    <h3 class="f1r-kl">Alasannya</h3>
    <ul class="f1r-why-text">@foreach ($w['text'] as $t)<li>{{ $t }}</li>@endforeach</ul>
    <div class="f1r-ses-scroll">
      <table class="f1r-ses-table f1r-why-tab">
        <thead><tr><th>Pembalap</th><th class="r">Start</th><th class="r">Selisih kualifikasi</th><th class="r">Long run FP</th><th class="r">Pace balapan</th><th class="r">Peluang menang</th>@if ($w['before_label'])<th class="r">Setelah {{ $w['before_label'] }}</th>@endif</tr></thead>
        <tbody>
          @foreach ($w['rows'] as $r)
            <tr>
              <td><span class="f1r-ses-team" style="--c: {{ $r['color'] }}">{{ \App\Support\F1Format::last($r['name']) }}</span></td>
              <td class="r num">P{{ $r['grid'] }}</td>
              <td class="r num">{{ $rel($r['q']) }}</td>
              <td class="r num">{{ $rel($r['lr']) }}</td>
              <td class="r num f1r-why-sum">{{ $rel($r['pace']) }}</td>
              <td class="r num">{{ \App\Support\F1Format::pct($r['p']) }}</td>
              @if ($w['before_label'])<td class="r num">{{ $r['before'] !== null ? \App\Support\F1Format::pct($r['before']) : '—' }}</td>@endif
            </tr>
          @endforeach
        </tbody>
      </table>
    </div>
    <p class="f1r-note">Angka dalam detik di belakang yang tercepat (0 = tercepat). "Pace balapan" = selisih per lap yang dipakai simulasi. Kolom terakhir = peluang menang sebelum kualifikasi, untuk melihat seberapa besar hasil kualifikasi mengubah perkiraan.</p>
  </details>
@endif
