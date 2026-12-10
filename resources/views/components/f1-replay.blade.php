@props(['src', 'refresh' => null, 'timing' => null])
<div {{ $attributes->merge(['class' => 'f1r']) }} data-src="{{ $src }}" @if($refresh) data-refresh="{{ $refresh }}" @endif @if($timing) data-timing="{{ $timing }}" @endif>
  <p class="f1r-loading" data-f1="loading">Memuat data balapan…</p>

  <header class="f1r-head">
    <div class="f1r-topline">
      <span class="f1r-tag"><span class="f1r-flag" data-f1="flag-fallback" aria-hidden="true"></span><img class="f1r-cflag" data-f1="flag" alt="" width="27" height="18" hidden><span data-f1="race">—</span></span>
      <span class="f1r-meta" data-f1="meta">—</span>
      <span class="f1r-live" data-f1="live" hidden>Live</span>
    </div>
    <h1 class="f1r-title" data-f1="title">Replay balapan</h1>
    <p class="f1r-lede">
      Di lap <b data-f1="lap">—</b>, model paling yakin pada <b data-f1="fav-name">—</b>, dengan peluang menang <b data-f1="fav-p">—</b>.
      <span data-f1="lede-done"><b data-f1="win-name">—</b>, yang akhirnya menang, tidak pernah turun di bawah 50% sejak lap <b data-f1="lock">—</b>.</span>
    </p>
  </header>

  <section class="f1r-ctl" aria-label="Kontrol replay">
    <button type="button" class="f1r-play" data-f1="play" aria-label="Putar replay">
      <svg viewBox="0 0 24 24" aria-hidden="true"><path d="M7 4.5v15l13-7.5z"/></svg>
    </button>
    <button type="button" class="f1r-play" data-f1="pause" aria-label="Jeda replay" hidden>
      <svg viewBox="0 0 24 24" aria-hidden="true"><path d="M6 4h4.5v16H6zM13.5 4H18v16h-4.5z"/></svg>
    </button>
    <div class="f1r-lapbox">
      <span class="f1r-lapl">Lap</span><span class="f1r-lapn" data-f1="lap">—</span><span class="f1r-lapt">/ <span data-f1="total">—</span></span>
    </div>
    <div class="f1r-strip">
      <svg data-f1="strip" aria-hidden="true"></svg>
      <input type="range" class="f1r-range" data-f1="range" min="1" max="60" step="1" value="1" aria-label="Pilih lap">
    </div>
    <div class="f1r-step">
      <button type="button" data-f1="prev" aria-label="Lap sebelumnya">‹</button>
      <button type="button" data-f1="next" aria-label="Lap berikutnya">›</button>
    </div>
  </section>

  <div class="f1r-main">
    <section class="f1r-card f1r-tower" aria-label="Klasemen">
      <div class="f1r-tower-head">
        <h2>Klasemen <span>lap <span data-f1="lap">—</span></span></h2>
        <div class="f1r-seg" role="group" aria-label="Jenis jarak">
          <button type="button" data-f1="mode-int" aria-pressed="true">Interval</button>
          <button type="button" data-f1="mode-gap" aria-pressed="false">Ke pemimpin</button>
        </div>
      </div>
      <div class="f1r-tcols" aria-hidden="true"><span>Pos</span><span></span><span>Pembalap</span><span class="r">Jarak</span><span>Ban</span><span class="r">Menang</span></div>
      <ol class="f1r-tbody" data-f1="tower"></ol>
    </section>

    <div class="f1r-right">
      <section class="f1r-card f1r-fav" aria-label="Favorit model">
        <div>
          <p class="f1r-kl">Favorit model</p>
          <p class="f1r-favbig" data-f1="fav-p">—</p>
          <p class="f1r-favname" data-f1="fav-name">—</p>
          <p class="f1r-favteam" data-f1="fav-team">—</p>
          <p class="f1r-delta" data-f1="fav-delta">—</p>
        </div>
        <dl class="f1r-stats">
          <div><dt>Pemimpin di lintasan</dt><dd><span data-f1="lead-name">—</span> <small data-f1="lead-gap"></small></dd></div>
          <div><dt>Status lintasan</dt><dd><span class="f1r-flagstate" data-f1="track">—</span></dd></div>
          <div><dt>Sisa lap</dt><dd data-f1="left">—</dd></div>
          <div><dt>Sisa pit stop favorit</dt><dd data-f1="fav-stops">—</dd></div>
        </dl>
      </section>

      <details class="f1r-card f1r-why" id="cara-menebak">
        <summary>
          <span>Kenapa model menjagokan <b data-f1="why-name">—</b> di lap <span data-f1="lap">—</span>?</span>
          <span class="f1r-why-hint" aria-hidden="true"></span>
        </summary>
        <ol class="f1r-why-steps">
          <li><b>Mengukur pace.</b> Model hanya memakai lap bersih, yaitu lap di bawah bendera hijau yang bukan lap masuk atau keluar pit. Tiap lap dibandingkan dengan lawan di lap yang sama, lalu dikoreksi untuk efek bahan bakar dan umur ban.</li>
          <li><b>Menghitung sisa pit stop.</b> Tiap pembalap wajib memakai dua jenis ban kering. Di luar kewajiban itu, model hanya menambah pit stop kalau ban baru menghemat lebih banyak waktu daripada biaya pit-nya, sekitar <span data-f1="why-pit">—</span> dtk per stop. Batas stint: <span data-f1="maxstint">—</span>.</li>
          <li><b>Memproyeksikan sisa balapan.</b> Mulai dari jarak saat ini, lalu ditambah selisih pace dikali sisa lap, degradasi ban, waktu pit, dan waktu yang hilang saat menyalip.</li>
          <li><b>Menyimulasikan balapan <span data-f1="sims">—</span> kali.</b> Setiap simulasi diberi variasi acak pada pace dan pit stop, kadang juga safety car. Peluang menang adalah persentase simulasi yang dimenangkan pembalap itu.</li>
        </ol>
        <h3 class="f1r-kl">Di lap ini</h3>
        <ul class="f1r-why-text" data-f1="why-text"></ul>
        <h3 class="f1r-kl">Hitungan kasar terhadap <span data-f1="why-name">—</span></h3>
        <div class="f1r-why-wrap"><table class="f1r-fltab f1r-why-tab" data-f1="why-table"></table></div>
        <p class="f1r-note">Angka positif berarti pembalap itu diperkirakan finish di belakang <span data-f1="why-name">—</span>. Tabel ini hanya hitungan sederhana. Model yang sebenarnya juga memperhitungkan degradasi ban, safety car, biaya menyalip, dan ketidakpastian, jadi peluang menangnya bisa berbeda dari urutan di tabel.</p>
      </details>

      <section class="f1r-card">
        <div class="f1r-card-head">
          <h2>Peluang menang per lap</h2>
          <ul class="f1r-legend" data-f1="legend"></ul>
        </div>
        <div class="f1r-fig" data-f1="chart"><svg role="img" aria-label="Grafik garis peluang menang tiap pembalap per lap"></svg><div class="f1r-tip"></div></div>
        <p class="f1r-note">Garis putus-putus untuk pembalap kedua dari tim yang sama, lingkaran menandai pit stop, dan pita kuning menandai Safety Car atau VSC. Klik di mana saja pada grafik untuk melompat ke lap itu.</p>
      </section>
    </div>
  </div>

  <section class="f1r-card" aria-label="Momen kunci">
    <h2>Momen kunci</h2>
    <p class="f1r-note">Peristiwa yang mengubah jalannya balapan atau pandangan model. Klik salah satu untuk melompat ke lap tersebut.</p>
    <ol class="f1r-moments" data-f1="moments"></ol>
  </section>

  <section class="f1r-card" aria-label="Strategi ban">
    <div class="f1r-card-head">
      <h2>Strategi ban</h2>
      <ul class="f1r-tyrekey">
        <li><i style="--c:#DA291C"></i>Soft</li>
        <li><i style="--c:#FFD12E"></i>Medium</li>
        <li><i style="--c:#EDEDED"></i>Hard</li>
      </ul>
    </div>
    <div class="f1r-fig f1r-stratfig" data-f1="strat"><svg role="img" aria-label="Strategi ban tiap pembalap per lap"></svg><div class="f1r-tip"></div></div>
  </section>

  <section class="f1r-card" id="lap-tercepat" aria-label="Lap dan sektor tercepat" data-f1="needs-timing" hidden>
    <div class="f1r-card-head">
      <h2>Lap &amp; sektor tercepat <span>lap <span data-f1="lap">—</span></span></h2>
      <ul class="f1r-tyrekey">
        <li><i class="f1r-sq" style="--c:#b44dff"></i>Rekor balapan baru</li>
        <li><i class="f1r-sq" style="--c:#6b7380"></i>Warna tim: tercepat di lap itu</li>
      </ul>
    </div>
    <div class="f1r-fl">
      <div class="f1r-trackfig" data-f1="trackmap">
        <svg role="img" aria-label="Peta sirkuit: warna sektor menunjukkan tim tercepat di lap ini, titik menunjukkan posisi mobil"></svg>
        <div class="f1r-tip"></div>
      </div>
      <div class="f1r-fl-side">
        <div data-f1="fl-table"></div>
        <p class="f1r-note" data-f1="fl-ideal"></p>
        <h3 class="f1r-kl">5 lap tercepat sejauh ini</h3>
        <ol class="f1r-fltop" data-f1="fl-top"></ol>
      </div>
    </div>
    <h3 class="f1r-kl f1r-gridhead">Tercepat di tiap lap</h3>
    <div class="f1r-fig f1r-gridfig" data-f1="flgrid"><svg role="img" aria-label="Pembalap tercepat untuk lap dan tiap sektor, lap demi lap"></svg><div class="f1r-tip"></div></div>
    <p class="f1r-note">Titik di peta menunjukkan posisi tiap mobil saat pemimpin melintasi garis finish, diperkirakan dari selisih waktunya. Lingkaran S1–S3 diberi warna tim yang tercepat di sektor itu, atau ungu bila tercipta rekor baru. Klik grid untuk melompat ke lap itu.</p>
  </section>

  <section class="f1r-card" id="strategi-tim" aria-label="Analisis strategi tim" data-f1="needs-timing" hidden>
    <div class="f1r-card-head">
      <h2>Analisis strategi tim <span>sampai lap <span data-f1="lap">—</span></span></h2>
      <ul class="f1r-tyrekey">
        <li><i style="--c:#DA291C"></i>Soft</li>
        <li><i style="--c:#FFD12E"></i>Medium</li>
        <li><i style="--c:#EDEDED"></i>Hard</li>
      </ul>
    </div>
    <div class="f1r-teams" data-f1="teams"></div>
    <h3 class="f1r-kl f1r-gridhead">Duel strategi pit</h3>
    <p class="f1r-note">Duel terjadi ketika dua mobil yang berjarak tidak lebih dari 3,5 dtk masuk pit dalam rentang 8 lap. Pemenangnya dilihat dari siapa yang di depan setelah keduanya keluar pit. Klik untuk melompat ke lap itu.</p>
    <ol class="f1r-moments f1r-duels" data-f1="duels"></ol>
    <p class="f1r-note">Degradasi adalah tambahan waktu per lap untuk setiap lap umur ban, sudah dikoreksi untuk efek bahan bakar (<span data-f1="fuel">—</span>, diukur dari lap bersih semua pembalap). Selama data stint sebuah tim masih sedikit, angkanya ditarik ke rata-rata semua tim. Tempo adalah median lap bersih kedua pembalap dalam 10 lap terakhir. Bagian bilah stint yang kosong adalah sisa balapan.</p>
  </section>

  <details class="f1r-card f1r-method">
    <summary>Cara kerja model dan batasannya</summary>
    <ul>
      <li><b>Data:</b> waktu tiap lap, posisi, ban, dan pit stop berasal dari data timing resmi F1, diolah dengan FastF1 dan dipublikasikan oleh TracingInsights.</li>
      <li><b>Pace dan degradasi:</b> waktu lap diregresikan terhadap nomor lap (untuk efek bahan bakar) dan umur ban per compound. Yang dipakai hanya lap bersih sampai lap yang sedang diputar. Pace tiap pembalap dibandingkan dengan lawan di lap yang sama, supaya lintasan yang mengering atau makin cepat tidak membuat perbandingan timpang.</li>
      <li><b>Sisa balapan:</b> tiap pembalap diproyeksikan dengan pace-nya, degradasi ban, dan sisa pit stop. Jumlah pit stop dipilih yang menghasilkan waktu tercepat, minimal sesuai aturan. Setelah pit, semua dianggap bebas memilih ban yang sama. Kehilangan waktu per pit stop: <span data-f1="pitnote">—</span>. Batas stint: <span data-f1="maxstint">—</span>.</li>
      <li><b>Menyalip:</b> setiap kali melewati mobil yang sisa pit stop-nya tidak lebih banyak, pembalap kehilangan sekitar 0,5 dtk.</li>
      <li><b>Ketidakpastian:</b> pace sebenarnya bisa meleset ±0,12 dtk/lap, tiap lap bervariasi 0,4 dtk, eksekusi pit ±1,5 dtk, dan peluang safety car <span data-f1="psc">—</span> per lap. Setiap lap disimulasikan <span data-f1="sims">—</span> kali.</li>
      <li><b>Batasan:</b> dirty air, perintah tim, kerusakan mobil, dan perubahan cuaca belum diperhitungkan. Pit stop oportunis saat Safety Car hanya masuk lewat peluang SC di simulasi. Di lap 1, yang dihitung baru jarak antarmobil.</li>
    </ul>
  </details>

  <details class="f1r-card f1r-method f1r-gloss" id="istilah">
    <summary>Daftar istilah</summary>
    <p class="f1r-note">Penjelasan singkat untuk istilah teknis yang muncul di halaman ini.</p>
    <div class="f1r-gloss-grid">
      <section>
        <h3 class="f1r-kl">Balapan dan lintasan</h3>
        <dl>
          <dt>Lap</dt><dd>Satu putaran penuh sirkuit, dihitung setiap kali mobil melintasi garis finish.</dd>
          <dt>Pemimpin</dt><dd>Mobil terdepan di lintasan saat ini. Belum tentu sama dengan favorit model.</dd>
          <dt>Bendera hijau</dt><dd>Kondisi balapan normal. Semua mobil boleh melaju dan menyalip.</dd>
          <dt>Safety Car (SC)</dt><dd>Mobil pengaman masuk ke lintasan setelah insiden. Semua mobil berbaris di belakangnya tanpa boleh menyalip, sehingga jarak antarmobil merapat. Pit stop saat SC jauh lebih murah karena lawan juga melaju pelan.</dd>
          <dt>Virtual Safety Car (VSC)</dt><dd>Seperti Safety Car tetapi tanpa mobil pengaman. Setiap pembalap wajib melambat ke batas waktu tertentu, jadi jarak antarmobil kurang lebih tetap.</dd>
          <dt>+N lap</dt><dd>Mobil yang tertinggal satu putaran penuh atau lebih dari pemimpin. Mobil ini tetap finish dan diklasifikasikan.</dd>
          <dt>DNF</dt><dd><i>Did not finish</i>: mobil berhenti sebelum balapan selesai, misalnya karena kecelakaan atau kerusakan.</dd>
          <dt>Restart</dt><dd>Saat balapan kembali ke bendera hijau setelah SC. Mobil di belakang bisa langsung menyerang karena jaraknya sudah rapat.</dd>
        </dl>
      </section>
      <section>
        <h3 class="f1r-kl">Jarak dan waktu</h3>
        <dl>
          <dt>Interval</dt><dd>Jarak dalam detik ke mobil tepat di depannya.</dd>
          <dt>Ke pemimpin (gap)</dt><dd>Jarak dalam detik ke mobil terdepan.</dd>
          <dt>Sektor (S1, S2, S3)</dt><dd>Sirkuit dibagi menjadi tiga bagian yang masing-masing diukur waktunya. Dari sini terlihat di bagian mana seorang pembalap unggul.</dd>
          <dt>Lap tercepat</dt><dd>Waktu satu putaran terbaik sejauh ini dalam balapan.</dd>
          <dt>Rekor balapan (ungu)</dt><dd>Warna ungu menandai waktu lap atau sektor yang menjadi yang tercepat di balapan pada saat itu.</dd>
          <dt>Lap ideal</dt><dd>Gabungan sektor 1, 2, dan 3 terbaik, meski dicatat oleh pembalap atau lap yang berbeda. Menunjukkan batas kecepatan yang secara teori bisa dicapai.</dd>
          <dt>Tempo</dt><dd>Median waktu lap bersih dalam 10 lap terakhir. Lebih stabil daripada satu lap tercepat.</dd>
        </dl>
      </section>
      <section>
        <h3 class="f1r-kl">Ban</h3>
        <dl>
          <dt>Compound</dt><dd>Jenis campuran karet ban. <b>Soft</b> (merah) paling cepat tetapi paling cepat aus, <b>Medium</b> (kuning) di tengah, dan <b>Hard</b> (putih) paling awet tetapi paling lambat. <b>Intermediate</b> (hijau) dan <b>Wet</b> (biru) dipakai saat lintasan basah.</dd>
          <dt>Umur ban</dt><dd>Jumlah lap yang sudah ditempuh satu set ban. Angka di sebelah ikon ban pada klasemen.</dd>
          <dt>Ban bekas</dt><dd>Set ban yang sudah pernah dipakai, misalnya saat kualifikasi, sehingga umurnya tidak mulai dari nol.</dd>
          <dt>Degradasi</dt><dd>Penurunan performa ban seiring pemakaian, dinyatakan sebagai tambahan detik per lap untuk setiap lap umur ban. Degradasi 0,05 dtk/lap berarti ban berumur 20 lap kira-kira 1 detik lebih lambat dibanding ban baru.</dd>
          <dt>Stint</dt><dd>Rangkaian lap dengan satu set ban, dari keluar pit sampai pit berikutnya atau finish.</dd>
          <dt>Batas stint</dt><dd>Jumlah lap maksimal satu set ban sebelum dianggap terlalu aus atau tidak aman. Di beberapa GP Pirelli menetapkannya secara resmi.</dd>
          <dt>Aturan dua compound</dt><dd>Pada balapan kering, setiap pembalap wajib memakai setidaknya dua jenis compound. Artinya minimal satu pit stop.</dd>
        </dl>
      </section>
      <section>
        <h3 class="f1r-kl">Pit stop dan strategi</h3>
        <dl>
          <dt>Pit stop</dt><dd>Mobil masuk ke pit lane untuk mengganti ban. Yang hilang bukan hanya waktu berhentinya, tetapi juga waktu melaju pelan di pit lane.</dd>
          <dt>Kehilangan waktu pit (pit loss)</dt><dd>Total waktu yang hilang karena satu pit stop dibanding tetap di lintasan, biasanya 20 sampai 30 detik tergantung sirkuit. Model mengukurnya dari pit stop saat bendera hijau di balapan itu.</dd>
          <dt>Pit lane</dt><dd>Jalur khusus menuju garasi tim, dengan batas kecepatan. Angka "pit lane" di kartu tim adalah waktu dari masuk sampai keluar jalur ini.</dd>
          <dt>In-lap dan out-lap</dt><dd>Lap saat masuk pit dan lap pertama setelah keluar pit. Keduanya lebih lambat dari biasanya, jadi tidak dipakai untuk mengukur pace.</dd>
          <dt>Undercut</dt><dd>Pit lebih dulu dari lawan untuk memanfaatkan ban baru yang lebih cepat, berharap keluar di depan setelah lawan ikut pit.</dd>
          <dt>Overcut</dt><dd>Kebalikan undercut: bertahan lebih lama di lintasan, lalu pit belakangan dan keluar di depan lawan.</dd>
          <dt>Posisi aman (cover)</dt><dd>Mobil yang di depan pit lebih dulu untuk menangkal undercut, dan tetap di depan.</dd>
          <dt>Duel pit</dt><dd>Dua mobil yang berdekatan dan pit dalam waktu berdekatan. Hasilnya dinilai dari siapa yang di depan setelah keduanya keluar pit.</dd>
          <dt>Strategi 1-stop / 2-stop</dt><dd>Jumlah pit stop yang direncanakan selama balapan. Lebih sedikit pit berarti lebih sedikit waktu hilang, tetapi ban harus bertahan lebih lama.</dd>
          <dt>Dirty air</dt><dd>Udara bergolak di belakang mobil lain yang mengurangi daya cengkeram, sehingga sulit mengikuti dari dekat dan menyalip.</dd>
        </dl>
      </section>
      <section>
        <h3 class="f1r-kl">Model prediksi</h3>
        <dl>
          <dt>Pace</dt><dd>Kecepatan dasar seorang pembalap per lap, setelah dikoreksi untuk bahan bakar dan umur ban. Makin kecil angkanya, makin cepat.</dd>
          <dt>Lap bersih</dt><dd>Lap di bawah bendera hijau yang bukan in-lap atau out-lap dan tidak terlalu lambat. Hanya lap seperti ini yang dipakai untuk mengukur pace.</dd>
          <dt>Efek bahan bakar</dt><dd>Mobil makin ringan saat bahan bakarnya terbakar, sehingga lap makin cepat sekitar beberapa perseratus detik setiap lap.</dd>
          <dt>Favorit model</dt><dd>Pembalap dengan peluang menang tertinggi menurut model pada lap yang sedang diputar.</dd>
          <dt>Peluang menang / podium</dt><dd>Persentase simulasi di mana pembalap itu finish pertama, atau di tiga besar.</dd>
          <dt>Simulasi Monte Carlo</dt><dd>Sisa balapan dimainkan ribuan kali dengan variasi acak pada pace, pit stop, dan kemungkinan safety car. Hasilnya dihitung sebagai frekuensi.</dd>
          <dt>Biaya menyalip</dt><dd>Waktu yang diasumsikan hilang setiap kali menyalip mobil di lintasan, sekitar 0,5 detik per mobil.</dd>
          <dt>Hitungan kasar</dt><dd>Perkiraan sederhana di panel "Kenapa model menjagokan…": jarak + selisih pit stop + selisih pace × sisa lap. Tujuannya membantu membaca hasil simulasi, bukan menggantikannya.</dd>
        </dl>
      </section>
    </div>
  </details>

  <p class="f1r-foot">Data timing: Formula 1 via FastF1 / TracingInsights. Prediksi berasal dari model Monte Carlo, bukan sumber resmi.</p>
</div>
