<?php

namespace App\Http\Controllers;

use Illuminate\Http\JsonResponse;
use Illuminate\Http\Response;
use Illuminate\Support\Str;
use Illuminate\View\View;

class F1ReplayController extends Controller
{
    private const YEAR = 2026;

    /**
     * Folder JSON, satu pasang file per balapan:
     *   storage/app/f1/{race}.json         hasil tools/export_data.py (model peluang menang)
     *   storage/app/f1/{race}-timing.json  hasil tools/export_timing.py (lap, sektor, pit, peta sirkuit), opsional
     *   storage/app/f1/{race}-sesi.json    hasil tools/export_sessions.py (analisis FP dan kualifikasi), opsional
     * Ringkasan musim untuk halaman pilihan GP: storage/app/f1-season/{tahun}.json (tools/build_season.py).
     */
    private function path(string $race, string $suffix = ''): string
    {
        return storage_path("app/f1/{$race}{$suffix}.json");
    }

    /**
     * Daftar GP satu musim. `ready` = data replay-nya ada dan bisa dibuka.
     *
     * @return array<int, array<string, mixed>>
     */
    private function races(int $year = self::YEAR): array
    {
        $file = storage_path("app/f1-season/{$year}.json");
        $season = is_file($file) ? json_decode(file_get_contents($file), true) : null;

        return collect($season['races'] ?? [])
            ->map(function (array $r) {
                $r['ready'] = ($r['available'] ?? false) && empty($r['error']) && is_file($this->path($r['slug']));
                // warna dipakai di atribut style: hanya terima #hex
                $color = $r['winner']['color'] ?? '';
                $r['color'] = preg_match('/^#[0-9a-fA-F]{3,8}$/', $color) ? $color : '#e10600';
                $r['sessions'] = $this->sessionTabs($r['slug']);

                return $r;
            })
            ->values()
            ->all();
    }

    public function home(): View
    {
        $races = $this->races();

        return view('f1.season', [
            'year' => self::YEAR,
            'races' => $races,
            'ready' => count(array_filter($races, fn (array $r) => $r['ready'])),
            'teams' => $this->teams(),
        ]);
    }

    public function index(): JsonResponse
    {
        $races = collect(glob(storage_path('app/f1/*.json')) ?: [])
            ->map(fn (string $file) => basename($file, '.json'))
            ->reject(fn (string $name) => str_ends_with($name, '-timing') || str_ends_with($name, '-sesi'))
            ->values();

        return response()->json(['races' => $races]);
    }

    public function show(string $race = 'qatar-2026'): View
    {
        $path = $this->path($race);
        abort_unless(is_file($path), 404);

        $meta = json_decode(file_get_contents($path), true)['meta'] ?? [];

        // GP sebelum/sesudahnya (yang bisa dibuka) untuk navigasi di atas halaman
        $ready = array_values(array_filter($this->races(), fn (array $r) => $r['ready']));
        $i = array_search($race, array_column($ready, 'slug'), true);

        return view('f1.replay', [
            'race' => $race,
            'title' => $meta['title'] ?? Str::headline($race),
            // Isi angka (detik) kalau file JSON-nya diperbarui terus selama balapan live.
            'refresh' => ($meta['live'] ?? false) ? 10 : null,
            'timing' => is_file($this->path($race, '-timing'))
                ? route('f1.replay.timing', ['race' => $race])
                : null,
            'year' => self::YEAR,
            'prev' => $i !== false && $i > 0 ? $ready[$i - 1] : null,
            'next' => $i !== false && $i < count($ready) - 1 ? $ready[$i + 1] : null,
            'sessions' => $this->sessionTabs($race),
        ]);
    }

    /**
     * Analisis satu sesi akhir pekan (fp1, fp2, fp3, kualifikasi). Halaman dirender di server, tanpa JS.
     */
    public function session(string $race, string $session): View
    {
        $file = $this->path($race, '-sesi');
        abort_unless(is_file($file), 404);
        $all = json_decode(file_get_contents($file), true);
        abort_unless(isset($all['sessions'][$session]), 404);

        // info resmi dari data balapan; kalau balapannya belum ada (mis. belum digelar), dari data musim
        $meta = is_file($this->path($race))
            ? (json_decode(file_get_contents($this->path($race)), true)['meta'] ?? [])
            : [];
        $card = collect($this->races())->firstWhere('slug', $race) ?? [];
        $meta += array_filter([
            'title' => $card['title'] ?? null,
            'official_name' => $card['official_name'] ?? null,
            'circuit_name' => $card['circuit_name'] ?? null,
            'flag' => $card['flag'] ?? null,
        ]);
        $flag = $meta['flag'] ?? null;

        return view('f1.session', [
            'race' => $race,
            'year' => self::YEAR,
            'title' => $meta['title'] ?? Str::headline($race),
            'official' => $meta['official_name'] ?? ($meta['title'] ?? Str::headline($race)),
            'circuit' => $meta['circuit_name'] ?? '',
            'flag' => is_string($flag) && preg_match('#^/[\w/.-]+\.svg$#', $flag) ? $flag : null,
            'replay' => is_file($this->path($race)),
            'tabs' => $this->sessionTabs($race),
            'key' => $session,
            's' => $this->safeColors($all['sessions'][$session]),
            'all' => $this->safeColors($all['sessions']),
            'actual' => $all['actual'] ?? null,
            'meta' => $all['meta'] ?? [],
        ]);
    }

    /**
     * Tab sesi yang tersedia untuk sebuah GP: [kunci => label]. Kosong kalau belum ada analisis sesi.
     *
     * @return array<string, string>
     */
    private function sessionTabs(string $race): array
    {
        $file = $this->path($race, '-sesi');
        if (! is_file($file)) {
            return [];
        }
        $all = json_decode(file_get_contents($file), true);

        return collect($all['order'] ?? [])
            ->filter(fn ($k) => isset($all['sessions'][$k]))
            ->mapWithKeys(fn ($k) => [$k => $all['sessions'][$k]['label'] ?? $k])
            ->all();
    }

    /**
     * Semua kunci `color` dipakai di atribut style: ganti yang bukan #hex dengan abu-abu.
     */
    private function safeColors(mixed $v): mixed
    {
        if (! is_array($v)) {
            return $v;
        }
        foreach ($v as $k => $item) {
            $v[$k] = $k === 'color'
                ? (is_string($item) && preg_match('/^#[0-9a-fA-F]{3,8}$/', $item) ? $item : '#888888')
                : $this->safeColors($item);
        }

        return $v;
    }

    /**
     * Profil tim (scrollytelling). Slug = <tim>-<tahun>, data dari storage/app/f1-teams/<tahun>/<tim>.json
     * (tools/build_team.py).
     */
    public function team(string $team): View
    {
        abort_unless(preg_match('/^([a-z0-9-]+)-(\d{4})$/', $team, $m), 404);
        $file = storage_path("app/f1-teams/{$m[2]}/{$m[1]}.json");
        abort_unless(is_file($file), 404);
        $t = $this->safeColors(json_decode(file_get_contents($file), true));
        $model = $t['model'] ?? null;
        // hanya embed Sketchfab dengan id heksadesimal (dipakai di atribut src iframe)
        if (! is_array($model) || ($model['provider'] ?? '') !== 'sketchfab' || ! preg_match('/^[0-9a-f]{32}$/', $model['id'] ?? '')) {
            $model = null;
        }
        foreach (['url', 'author_url'] as $k) {
            if ($model && ! str_starts_with($model[$k] ?? '', 'https://sketchfab.com/')) {
                $model[$k] = null;
            }
        }
        if ($model) {
            // pembingkaian kamera (lihat f1-team.js): zoom = jarak relatif terhadap bingkai fokus Sketchfab
            // (1 = bingkai bawaan, aman untuk model apa pun), aspect = panjang:tinggi mobil yang tampak
            $z = $model['zoom'] ?? null;
            $a = $model['aspect'] ?? null;
            $model['zoom'] = is_numeric($z) ? max(0.2, min(3.0, (float) $z)) : 1.0;
            $model['aspect'] = is_numeric($a) ? max(0.5, min(5.0, (float) $a)) : 2.0;
        }
        $t['model'] = $model;
        // kredit foto principal (Wikimedia Commons): tautan hanya ke Commons / Creative Commons
        if (! empty($t['principal']['credit']) && is_array($t['principal']['credit'])) {
            $cr = $t['principal']['credit'];
            if (! preg_match('#^https://commons\.wikimedia\.org/#', $cr['source'] ?? '')) {
                $cr['source'] = null;
            }
            if (! preg_match('#^https?://creativecommons\.org/#', $cr['license_url'] ?? '')) {
                $cr['license_url'] = null;
            }
            $t['principal']['credit'] = $cr;
        }

        return view('f1.team', ['t' => $t, 'year' => (int) $m[2], 'teams' => $this->teams((int) $m[2])]);
    }

    /**
     * Tim yang punya halaman profil: [slug halaman => [nama, warna]].
     *
     * @return array<string, array{name: string, color: string}>
     */
    private function teams(int $year = self::YEAR): array
    {
        return collect(glob(storage_path("app/f1-teams/{$year}/*.json")) ?: [])
            ->mapWithKeys(function (string $f) use ($year) {
                $t = json_decode(file_get_contents($f), true) ?: [];
                $color = $t['color'] ?? '';

                return [basename($f, '.json')."-{$year}" => [
                    'name' => $t['team'] ?? basename($f, '.json'),
                    'color' => preg_match('/^#[0-9a-fA-F]{3,8}$/', $color) ? $color : '#888888',
                ]];
            })
            ->all();
    }

    public function data(string $race): Response
    {
        return $this->json($this->path($race));
    }

    public function timing(string $race): Response
    {
        return $this->json($this->path($race, '-timing'));
    }

    private function json(string $path): Response
    {
        abort_unless(is_file($path), 404);

        return response(file_get_contents($path), 200, [
            'Content-Type' => 'application/json; charset=utf-8',
            'Cache-Control' => 'public, max-age=60',
        ]);
    }
}
