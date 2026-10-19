<?php
// Shared helpers for the rcstock market dashboard. Reads DB settings from market/.env.
declare(strict_types=1);

const PERIODS = ['1D' => 1, '1W' => 5, '1M' => 21, '3M' => 63, '1Y' => 252];
const PERIOD_NAMES = ['1D' => '1 day', '1W' => '1 week', '1M' => '1 month', '3M' => '3 months', '1Y' => '1 year'];
// colour scale (% move that gets the strongest tint) per period
const TINT_SCALE = ['1D' => 3, '1W' => 6, '1M' => 12, '3M' => 20, '1Y' => 40];

function env_settings(): array
{
    static $env = null;
    if ($env !== null) return $env;
    $env = [];
    $file = dirname(__DIR__) . DIRECTORY_SEPARATOR . '.env';
    if (is_file($file)) {
        foreach (file($file, FILE_IGNORE_NEW_LINES | FILE_SKIP_EMPTY_LINES) as $line) {
            $line = trim($line);
            if ($line === '' || $line[0] === '#' || !str_contains($line, '=')) continue;
            [$k, $v] = explode('=', $line, 2);
            $env[trim($k)] = trim($v);
        }
    }
    return $env;
}

function db(): PDO
{
    static $pdo = null;
    if ($pdo) return $pdo;
    if (!extension_loaded('pdo_mysql')) {
        fail_page('PHP can\'t talk to MySQL yet',
            'The pdo_mysql extension is not enabled. In php.ini remove the ; in front of <code>extension=pdo_mysql</code>, then restart <code>market web</code>.');
    }
    $e = env_settings();
    $dsn = sprintf('mysql:host=%s;port=%s;dbname=%s;charset=utf8mb4',
        $e['DB_HOST'] ?? 'localhost', $e['DB_PORT'] ?? '3306', $e['DB_NAME'] ?? 'rcstock');
    try {
        $pdo = new PDO($dsn, $e['DB_USER'] ?? 'raxst', $e['DB_PASS'] ?? '', [
            PDO::ATTR_ERRMODE => PDO::ERRMODE_EXCEPTION,
            PDO::ATTR_DEFAULT_FETCH_MODE => PDO::FETCH_ASSOC,
        ]);
    } catch (PDOException $ex) {
        fail_page('Can\'t connect to the rcstock database',
            'MySQL said: ' . h($ex->getMessage()) . '<br>Check DB_HOST, DB_USER and DB_PASS in <code>market/.env</code> and that MySQL is running.');
    }
    return $pdo;
}

function q(string $sql, array $p = []): array
{
    $st = db()->prepare($sql);
    $st->execute($p);
    return $st->fetchAll();
}

function q1(string $sql, array $p = [])
{
    $st = db()->prepare($sql);
    $st->execute($p);
    $v = $st->fetchColumn();
    return $v === false ? null : $v;
}

function h($s): string
{
    return htmlspecialchars((string)$s, ENT_QUOTES, 'UTF-8');
}

function fail_page(string $title, string $html, int $code = 500): void
{
    http_response_code($code);
    echo '<!doctype html><meta charset="utf-8"><link rel="stylesheet" href="assets/style.css">'
        . '<main class="wrap notice"><h1>' . h($title) . '</h1><p>' . $html . '</p></main>';
    exit;
}

// ---------------------------------------------------------------- trading calendar
function latest_date(): ?string
{
    return q1('SELECT MAX(trade_date) FROM price_daily');
}

/** Last trading day on or before $req (or latest if empty/invalid). */
function snap_date(?string $req): ?string
{
    if (!$req || !preg_match('/^\d{4}-\d{2}-\d{2}$/', $req)) return latest_date();
    $d = q1('SELECT MAX(trade_date) FROM price_daily WHERE trade_date <= ?', [$req]);
    return $d ?: q1('SELECT MIN(trade_date) FROM price_daily');
}

/** The trading day $n sessions before $d. */
function sessions_back(string $d, int $n): ?string
{
    $st = db()->prepare('SELECT DISTINCT trade_date FROM price_daily WHERE trade_date < ? ORDER BY trade_date DESC LIMIT 1 OFFSET ' . max(0, $n - 1));
    $st->execute([$d]);
    $v = $st->fetchColumn();
    return $v === false ? null : $v;
}

function next_session(string $d): ?string
{
    return q1('SELECT MIN(trade_date) FROM price_daily WHERE trade_date > ?', [$d]);
}

function nice_date(?string $d, string $fmt = 'D j M Y'): string
{
    return $d ? date($fmt, strtotime($d)) : '';
}

// ---------------------------------------------------------------- data
/** Active indices with membership counts and whether the index has its own prices. */
function indices(): array
{
    return q("SELECT i.index_id, i.code, i.name, i.category, i.security_id, i.members_count,
                     EXISTS(SELECT 1 FROM price_daily p WHERE p.security_id = i.security_id) AS has_price
              FROM index_master i WHERE i.active = 1 ORDER BY i.category, i.name");
}

/** index_id => [security_id => true] for current members. */
function memberships(): array
{
    $m = [];
    foreach (q('SELECT index_id, security_id FROM index_membership WHERE valid_to IS NULL') as $r) {
        $m[(int)$r['index_id']][(int)$r['security_id']] = true;
    }
    return $m;
}

/** Every universe stock on day $d vs base day $b, keyed by security_id. */
function snapshot(string $d, string $b): array
{
    $v20 = sessions_back($d, 20) ?? $b;
    $rows = q("SELECT s.security_id, s.symbol, s.name, s.industry, c.close, b.close AS base_close,
                      (c.close / b.close - 1) * 100 AS chg, c.volume, av.avg_vol,
                      i.rsi14, i.sma50, i.sma200
               FROM (SELECT DISTINCT security_id FROM index_membership WHERE valid_to IS NULL) u
               JOIN security s     ON s.security_id = u.security_id AND s.sec_type = 'EQ'
               JOIN price_daily c  ON c.security_id = s.security_id AND c.trade_date = :d
               JOIN price_daily b  ON b.security_id = s.security_id AND b.trade_date = :b
               LEFT JOIN indicator_daily i ON i.security_id = s.security_id AND i.trade_date = :d
               LEFT JOIN (SELECT security_id, AVG(volume) AS avg_vol FROM price_daily
                          WHERE trade_date >= :v20 AND trade_date < :d GROUP BY security_id) av
                      ON av.security_id = s.security_id",
        ['d' => $d, 'b' => $b, 'v20' => $v20]);
    $out = [];
    foreach ($rows as $r) {
        $r['patterns'] = [];
        $out[(int)$r['security_id']] = $r;
    }
    foreach (q("SELECT security_id, pattern, direction FROM candle_pattern
                WHERE timeframe = 'D' AND bar_date = ? ORDER BY pattern", [$d]) as $p) {
        $sid = (int)$p['security_id'];
        if (isset($out[$sid])) $out[$sid]['patterns'][] = $p;
    }
    return $out;
}

/** security_id => [close, base_close, chg] for index price series. */
function index_prices(string $d, string $b): array
{
    $out = [];
    foreach (q("SELECT c.security_id, c.close, b.close AS base_close, (c.close / b.close - 1) * 100 AS chg
                FROM index_master i
                JOIN price_daily c ON c.security_id = i.security_id AND c.trade_date = :d
                JOIN price_daily b ON b.security_id = i.security_id AND b.trade_date = :b", ['d' => $d, 'b' => $b]) as $r) {
        $out[(int)$r['security_id']] = $r;
    }
    return $out;
}

/** advances / declines / unchanged, % above SMAs, median change for a set of rows. */
function breadth(array $rows): array
{
    $adv = $dec = $unch = $a50 = $n50 = $a200 = $n200 = $bull = $bear = 0;
    $chg = [];
    foreach ($rows as $r) {
        $c = (float)$r['chg'];
        $chg[] = $c;
        if ($c > 0.0001) $adv++; elseif ($c < -0.0001) $dec++; else $unch++;
        if ($r['sma50'] !== null) { $n50++; if ((float)$r['close'] > (float)$r['sma50']) $a50++; }
        if ($r['sma200'] !== null) { $n200++; if ((float)$r['close'] > (float)$r['sma200']) $a200++; }
        foreach ($r['patterns'] as $p) { if ($p['direction'] === 'BULL') $bull++; elseif ($p['direction'] === 'BEAR') $bear++; }
    }
    sort($chg);
    $n = count($chg);
    $median = $n ? ($n % 2 ? $chg[intdiv($n, 2)] : ($chg[$n / 2 - 1] + $chg[$n / 2]) / 2) : null;
    return compact('adv', 'dec', 'unch', 'n', 'median', 'bull', 'bear')
        + ['pct50' => $n50 ? 100 * $a50 / $n50 : null, 'pct200' => $n200 ? 100 * $a200 / $n200 : null];
}

// ---------------------------------------------------------------- formatting
function pct($v, int $dp = 2, bool $sign = true): string
{
    if ($v === null) return '–';
    $v = (float)$v;
    return ($sign && $v > 0 ? '+' : ($v < 0 ? '−' : '')) . number_format(abs($v), $dp) . '%';
}

function num($v, int $dp = 2): string
{
    return $v === null ? '–' : number_format((float)$v, $dp);
}

function vol($v): string
{
    if ($v === null) return '–';
    $v = (float)$v;
    if ($v >= 1e7) return number_format($v / 1e7, 2) . ' Cr';
    if ($v >= 1e5) return number_format($v / 1e5, 2) . ' L';
    return number_format($v);
}

function tone($v): string
{
    if ($v === null) return '';
    return (float)$v > 0.0001 ? 'up' : ((float)$v < -0.0001 ? 'down' : 'flat');
}

/** Tint strength 0-100 for a change, relative to the period's scale. */
function tint($chg, string $period): int
{
    if ($chg === null) return 0;
    return (int)round(min(abs((float)$chg) / TINT_SCALE[$period], 1) * 100);
}

function pattern_label(string $p): string
{
    return ucfirst(strtolower(str_replace('_', ' ', $p)));
}

function url(array $params): string
{
    return '?' . http_build_query(array_filter($params, fn($v) => $v !== null && $v !== ''));
}

// ---------------------------------------------------------------- copy + chart buttons, chart dialog
const ICON_COPY = '<svg viewBox="0 0 16 16" aria-hidden="true"><rect x="5" y="5" width="8.5" height="8.5" rx="1.5"/><path d="M3.5 10.5h-.5A1.5 1.5 0 0 1 1.5 9V3A1.5 1.5 0 0 1 3 1.5h6A1.5 1.5 0 0 1 10.5 3v.5"/></svg>';
const ICON_DONE = '<svg class="ok" viewBox="0 0 16 16" aria-hidden="true"><path d="M3 8.5l3.2 3L13 4.5"/></svg>';
const ICON_CHART = '<svg viewBox="0 0 16 16" aria-hidden="true"><path d="M4 1.5v13M8 3v10M12 1v12"/><rect x="2.6" y="4" width="2.8" height="6" rx=".5"/><rect x="6.6" y="6" width="2.8" height="4.5" rx=".5" class="f"/><rect x="10.6" y="3" width="2.8" height="7" rx=".5"/></svg>';

/** Copy + chart buttons placed next to a symbol. */
function sym_actions(string $sym, ?string $asof = null, ?string $name = null, bool $chart = true): string
{
    $s = h($sym);
    return '<span class="acts">'
        . '<button type="button" class="ico copy" data-copy="' . $s . '" title="Copy ' . $s . '" aria-label="Copy ' . $s . '">' . ICON_COPY . ICON_DONE . '</button>'
        . ($chart ? '<button type="button" class="ico" data-chart="' . $s . '" data-d="' . h($asof ?? '') . '" data-name="' . h($name ?? '') . '"'
        . ' title="Chart ' . $s . '" aria-label="Open chart for ' . $s . '">' . ICON_CHART . '</button>' : '') . '</span>';
}

/** Daily / weekly / monthly tab strip + chart container (used in the dialog and on the stock page). */
function chart_view(string $attrs = ''): string
{
    $tabs = '';
    foreach (['D' => 'Daily', 'W' => 'Weekly', 'M' => 'Monthly'] as $k => $label) {
        $tabs .= '<button type="button" data-tf="' . $k . '" aria-pressed="false" title="' . $label . ' (key ' . $k . ')">' . $label . '</button>';
    }
    return '<div class="cv" ' . $attrs . '><div class="cv-top"><div class="cv-tabs seg" role="group" aria-label="Timeframe">' . $tabs . '</div>'
        . '<div class="cv-smas" role="group" aria-label="Moving averages on the chart"></div>'
        . '<div class="cv-legend" aria-live="off"></div></div>'
        . '<div class="cv-chart"></div><p class="cv-status" role="status"></p></div>';
}

/** Chart dialog markup + scripts; echo once before </body>. */
function page_scripts(): string
{
    return '<dialog id="chartbox" aria-labelledby="cb-title">'
        . '<header class="cb-head"><h2 id="cb-title"><span class="cb-sym"></span></h2><span class="cb-name"></span>'
        . '<button type="button" class="ico copy cb-copy" data-copy="" title="Copy symbol">' . ICON_COPY . ICON_DONE . '</button>'
        . '<a class="cb-page" href="#">Open stock page</a>'
        . '<button type="button" class="cb-close" aria-label="Close chart">Close</button></header>'
        . chart_view()
        . '</dialog>'
        . '<script src="assets/vendor/lightweight-charts.standalone.production.js" defer></script>'
        . '<script src="assets/app.js" defer></script>';
}
