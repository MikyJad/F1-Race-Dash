<?php

// Tempel ke routes/web.php (atau `require __DIR__.'/f1.php';` dari web.php).

use App\Http\Controllers\F1ReplayController;
use Illuminate\Support\Facades\Route;

// Halaman awal: pilihan semua GP musim ini
Route::get('/', [F1ReplayController::class, 'home'])->name('f1.home');

Route::get('/f1', [F1ReplayController::class, 'index'])->name('f1.replay.index');

Route::get('/f1/{race}', [F1ReplayController::class, 'show'])
    ->where('race', '[a-z0-9-]+')
    ->name('f1.replay');

Route::get('/f1/{race}/data.json', [F1ReplayController::class, 'data'])
    ->where('race', '[a-z0-9-]+')
    ->name('f1.replay.data');

Route::get('/f1/{race}/timing.json', [F1ReplayController::class, 'timing'])
    ->where('race', '[a-z0-9-]+')
    ->name('f1.replay.timing');

// Analisis sesi akhir pekan: fp1, fp2, fp3, kualifikasi (storage/app/f1/{race}-sesi.json)
Route::get('/f1/{race}/sesi/{session}', [F1ReplayController::class, 'session'])
    ->where(['race' => '[a-z0-9-]+', 'session' => 'fp[1-3]|kualifikasi'])
    ->name('f1.session');

// Profil tim (scrollytelling): /tim/red-bull-racing-2026 (storage/app/f1-teams/<tahun>/<tim>.json)
Route::get('/tim/{team}', [F1ReplayController::class, 'team'])
    ->where('team', '[a-z0-9-]+-[0-9]{4}')
    ->name('f1.team');
