<?php

namespace App\Support;

/**
 * Format angka untuk halaman F1 (desimal koma, gaya Indonesia).
 */
class F1Format
{
    public const COMPOUND = ['SOFT' => 'Soft', 'MEDIUM' => 'Medium', 'HARD' => 'Hard', 'INTERMEDIATE' => 'Intermediate', 'WET' => 'Wet', 'UNKNOWN' => '?'];

    /** 83.077 -> "1:23,077" */
    public static function lap(?float $t, int $d = 3): string
    {
        if ($t === null) {
            return '—';
        }
        $m = intdiv((int) floor($t), 60);
        $s = $t - 60 * $m;

        return $m ? $m.':'.str_pad(number_format($s, $d, ',', ''), $d + 3, '0', STR_PAD_LEFT) : number_format($s, $d, ',', '');
    }

    /** 0.128 -> "+0,128"; 0 -> "—" (yang tercepat) */
    public static function gap(?float $v, int $d = 3, string $zero = '—'): string
    {
        if ($v === null) {
            return '';
        }
        if (abs($v) < 0.0005) {
            return $zero;
        }

        return ($v > 0 ? '+' : '−').number_format(abs($v), $d, ',', '');
    }

    public static function num(?float $v, int $d = 3): string
    {
        return $v === null ? '—' : number_format($v, $d, ',', '.');
    }

    /** 0.5228 -> "52%"; di bawah 1% -> "<1%" */
    public static function pct(?float $p): string
    {
        if ($p === null) {
            return '—';
        }
        if ($p > 0 && $p < 0.005) {
            return '<1%';
        }

        return round($p * 100).'%';
    }

    public static function compound(?string $c): string
    {
        return self::COMPOUND[$c] ?? (string) $c;
    }

    public static function last(string $name): string
    {
        $p = explode(' ', trim($name));

        return end($p) ?: $name;
    }
}
