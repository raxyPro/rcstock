<?php
// JSON for the candlestick chart: chart.php?s=TCS&tf=D|W|M&d=YYYY-MM-DD
// Bars are built from daily prices up to d, so the weekly / monthly candle that contains d
// looks the way it did on that day (same as-of rule as the scanner).
declare(strict_types=1);
require __DIR__ . '/lib.php';

const TF_SMAS = ['D' => [20, 50, 100, 200], 'W' => [20, 50, 100], 'M' => [20, 50]];

function json_out(array $data, int $code = 200): void
{
    http_response_code($code);
    header('Content-Type: application/json; charset=utf-8');
    header('Cache-Control: no-store');
    echo json_encode($data, JSON_UNESCAPED_SLASHES | JSON_PRESERVE_ZERO_FRACTION);
    exit;
}

function sma_series(array $c, int $n): array
{
    $out = array_fill(0, count($c), null);
    $sum = 0.0;
    foreach ($c as $i => $v) {
        $sum += $v;
        if ($i >= $n) $sum -= $c[$i - $n];
        if ($i >= $n - 1) $out[$i] = round($sum / $n, 2);
    }
    return $out;
}

/** Wilder's RSI, same as analytics/indicators.py */
function rsi_series(array $c, int $n = 14): array
{
    $len = count($c);
    $out = array_fill(0, $len, null);
    if ($len <= $n) return $out;
    $ag = $al = 0.0;
    for ($i = 1; $i <= $n; $i++) {
        $d = $c[$i] - $c[$i - 1];
        $ag += max($d, 0); $al += max(-$d, 0);
    }
    $ag /= $n; $al /= $n;
    $val = fn($g, $l) => $l == 0 ? ($g > 0 ? 100.0 : 50.0) : 100 - 100 / (1 + $g / $l);
    $out[$n] = round($val($ag, $al), 2);
    for ($i = $n + 1; $i < $len; $i++) {
        $d = $c[$i] - $c[$i - 1];
        $ag = ($ag * ($n - 1) + max($d, 0)) / $n;
        $al = ($al * ($n - 1) + max(-$d, 0)) / $n;
        $out[$i] = round($val($ag, $al), 2);
    }
    return $out;
}

$sym = strtoupper(trim($_GET['s'] ?? ''));
$tf = in_array($_GET['tf'] ?? 'D', ['D', 'W', 'M'], true) ? ($_GET['tf'] ?? 'D') : 'D';
$sec = find_security($sym, $_GET['ex'] ?? null);
if (!$sec) json_out(['error' => "No security with symbol $sym"], 404);
$sid = (int)$sec['security_id'];
$d = snap_date($_GET['d'] ?? '');

$daily = q('SELECT trade_date AS t, open AS o, high AS h, low AS l, close AS c, volume AS v
            FROM price_daily WHERE security_id = ? AND trade_date <= ? ORDER BY trade_date', [$sid, $d]);
if (!$daily) json_out(['error' => "No prices for $sym on or before $d"], 404);

// aggregate to the timeframe (key = Monday of the week / 1st of the month)
$bars = [];
foreach ($daily as $r) {
    $ts = strtotime($r['t']);
    $key = match ($tf) {
        'D' => $r['t'],
        'W' => date('Y-m-d', strtotime('-' . (date('N', $ts) - 1) . ' days', $ts)),
        'M' => date('Y-m-01', $ts),
    };
    $o = (float)$r['o']; $h = (float)$r['h']; $l = (float)$r['l']; $c = (float)$r['c']; $v = (int)$r['v'];
    if (!isset($bars[$key])) {
        $bars[$key] = ['t' => $key, 'o' => $o, 'h' => $h, 'l' => $l, 'c' => $c, 'v' => $v, 'last' => $r['t']];
    } else {
        $b = &$bars[$key];
        $b['h'] = max($b['h'], $h); $b['l'] = min($b['l'], $l); $b['c'] = $c; $b['v'] += $v; $b['last'] = $r['t'];
        unset($b);
    }
}
$bars = array_values($bars);
$closes = array_column($bars, 'c');

$sma = [];
foreach (TF_SMAS[$tf] as $n) $sma[$n] = sma_series($closes, $n);
$rsi = rsi_series($closes, 14);

// is the last weekly / monthly bar still running as of d?
$lastBar = end($bars);
$partial = false;
if ($tf !== 'D') {
    $table = $tf === 'W' ? 'price_weekly' : 'price_monthly';
    $key = $tf === 'W' ? 'week_start' : 'month_start';
    $storedLast = q1("SELECT last_trade_date FROM $table WHERE security_id = ? AND $key = ?", [$sid, $lastBar['t']]);
    $partial = $storedLast === null || $storedLast > $lastBar['last'] || (int)q1("SELECT is_partial FROM $table WHERE security_id = ? AND $key = ?", [$sid, $lastBar['t']]) === 1;
}

// stored candle patterns (skip a running bar: its pattern was computed on the finished bar)
$pats = q('SELECT bar_date AS t, pattern AS p, direction AS dir FROM candle_pattern
           WHERE security_id = ? AND timeframe = ? AND bar_date <= ? ORDER BY bar_date', [$sid, $tf, $lastBar['t']]);
if ($partial) $pats = array_values(array_filter($pats, fn($p) => $p['t'] !== $lastBar['t']));
foreach ($pats as &$p) $p['p'] = pattern_label($p['p']);
unset($p);

// main-board listing inside the history (e.g. migrated from NSE SME): marked on the chart
$events = [];
if (has_table('listing')) {
    $ld = q1('SELECT listing_date FROM listing WHERE exchange = ? AND symbol = ?', [$sec['exchange'], $sec['symbol']]);
    if ($ld && $bars[0]['t'] < date('Y-m-d', strtotime($ld . ' -30 days')) && $ld <= $lastBar['last']) {
        foreach ($bars as $b) {
            if ($b['last'] >= $ld) { $events[] = ['t' => $b['t'], 'text' => 'Main board ' . date('j M Y', strtotime($ld))]; break; }
        }
    }
}

foreach ($bars as &$b) unset($b['last']);
unset($b);

json_out([
    'symbol' => $sec['symbol'], 'name' => $sec['name'], 'industry' => $sec['industry'],
    'tf' => $tf, 'asof' => $d, 'partial' => $partial,
    'bars' => $bars, 'sma' => $sma, 'rsi' => $rsi, 'patterns' => $pats, 'events' => $events,
    'screener' => $sec['sec_type'] === 'EQ' ? screener_url($sec['symbol'], $sec['exchange']) : null,
]);
