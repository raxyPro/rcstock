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
    $rows = q("SELECT s.security_id, s.symbol, s.exchange, s.name, s.industry, c.close, b.close AS base_close,
                      (c.close / b.close - 1) * 100 AS chg, c.volume, av.avg_vol,
                      i.rsi14, i.sma50, i.sma200
               FROM (SELECT security_id FROM v_universe WHERE sec_type = 'EQ') u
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
function sym_actions(string $sym, ?string $asof = null, ?string $name = null, bool $chart = true, ?string $ex = null): string
{
    $s = h($sym);
    $exAttr = $ex === 'BSE' ? ' data-ex="BSE"' : '';
    return '<span class="acts">'
        . '<button type="button" class="ico copy" data-copy="' . $s . '" title="Copy ' . $s . '" aria-label="Copy ' . $s . '">' . ICON_COPY . ICON_DONE . '</button>'
        . ($chart ? '<button type="button" class="ico" data-chart="' . $s . '"' . $exAttr . ' data-d="' . h($asof ?? '') . '" data-name="' . h($name ?? '') . '"'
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
        . '<a class="cb-ext" href="#" target="_blank" rel="noopener" title="Fundamentals on screener.in (opens a new tab)">Screener ↗</a>'
        . '<a class="cb-page" href="#">Open stock page</a>'
        . '<button type="button" class="cb-close" aria-label="Close chart">Close</button></header>'
        . chart_view()
        . '</dialog>'
        . '<script src="assets/vendor/lightweight-charts.standalone.production.js" defer></script>'
        . '<script src="assets/app.js" defer></script>';
}

// ---------------------------------------------------------------- universes: indices + watchlists
function has_table(string $t): bool
{
    static $c = [];
    return $c[$t] ??= (bool)q1('SELECT COUNT(*) FROM information_schema.TABLES WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME = ?', [$t]);
}

/** Active watchlists with member counts. */
function watchlists(): array
{
    if (!has_table('watchlist')) return [];
    return q("SELECT l.watchlist_id, l.code, l.name, l.kind, l.ipo_years, l.ipo_sme, l.refreshed_at, l.created_at,
                     COUNT(w.security_id) AS members
              FROM watchlist l LEFT JOIN watchlist_item w ON w.watchlist_id = l.watchlist_id AND w.removed_on IS NULL
              WHERE l.active = 1 GROUP BY l.watchlist_id
              ORDER BY l.code = 'SEARCHED', l.kind = 'IPO' DESC, l.name");
}

/** security_id => true for a watchlist's current stocks. */
function watch_members(int $wid): array
{
    $m = [];
    foreach (q('SELECT security_id FROM watchlist_item WHERE watchlist_id = ? AND removed_on IS NULL', [$wid]) as $r) {
        $m[(int)$r['security_id']] = true;
    }
    return $m;
}

/** Resolve the universe parameter: an index code or wl:CODE. Returns [code, selection, member ids]. */
function universe_pick(array $indices, ?string $req, string $default = 'NIFTY500'): array
{
    $req = (string)$req;
    if ($req === 'ALL') {
        $m = [];
        foreach (q("SELECT security_id FROM v_universe WHERE sec_type = 'EQ'") as $r) $m[(int)$r['security_id']] = true;
        return ['ALL', ['code' => 'ALL', 'name' => 'All stocks', 'category' => 'ALL', 'index_id' => null], $m];
    }
    if ($req === 'FNO') {
        $m = [];
        foreach (fno_members() as $sid => $_) $m[$sid] = true;
        return ['FNO', ['code' => 'FNO', 'name' => 'F&O stocks', 'category' => 'FNO', 'index_id' => null], $m];
    }
    if (str_starts_with($req, 'wl:')) {
        foreach (watchlists() as $l) {
            if ('wl:' . $l['code'] === $req) {
                $sel = ['code' => $req, 'name' => $l['name'], 'category' => 'WATCH', 'index_id' => null,
                        'watchlist_id' => (int)$l['watchlist_id'], 'kind' => $l['kind']];
                return [$req, $sel, watch_members((int)$l['watchlist_id'])];
            }
        }
    }
    $byCode = array_column($indices, null, 'code');
    $u = isset($byCode[$req]) ? $req : $default;
    $sel = $byCode[$u] ?? null;
    return [$u, $sel, $sel ? (memberships()[(int)$sel['index_id']] ?? []) : []];
}

/** security_id => lot size for stocks currently in NSE's F&O segment (fno_stock, refreshed by market master). */
function fno_members(): array
{
    static $m = null;
    if ($m !== null) return $m;
    $m = [];
    if (!has_table('fno_stock')) return $m;
    foreach (q("SELECT s.security_id, f.lot_size FROM fno_stock f
                JOIN security s ON s.exchange = 'NSE' AND s.symbol = f.symbol AND s.sec_type = 'EQ'
                WHERE f.last_seen >= (SELECT MAX(last_seen) FROM fno_stock) - INTERVAL 5 DAY") as $r) {
        $m[(int)$r['security_id']] = $r['lot_size'] === null ? null : (int)$r['lot_size'];
    }
    return $m;
}

/** <select> with indices by category and the watchlists. */
function universe_select(array $indices, string $u): string
{
    $all = (int)q1("SELECT COUNT(*) FROM v_universe WHERE sec_type = 'EQ'");
    $html = '<select name="u" onchange="this.form.submit()">'
        . '<option value="ALL"' . ($u === 'ALL' ? ' selected' : '') . '>All stocks (' . $all . ')</option>';
    $fno = count(fno_members());
    if ($fno) $html .= '<option value="FNO"' . ($u === 'FNO' ? ' selected' : '') . '>F&amp;O stocks (' . $fno . ')</option>';
    foreach (['BROAD' => 'Broad market', 'SECTORAL' => 'Sector', 'THEMATIC' => 'Theme'] as $cat => $label) {
        $opts = array_filter($indices, fn($x) => $x['category'] === $cat);
        if (!$opts) continue;
        $html .= '<optgroup label="' . $label . '">';
        foreach ($opts as $o) {
            $html .= '<option value="' . h($o['code']) . '"' . ($o['code'] === $u ? ' selected' : '') . '>' . h($o['name']) . '</option>';
        }
        $html .= '</optgroup>';
    }
    $lists = watchlists();
    if ($lists) {
        $html .= '<optgroup label="Watchlists">';
        foreach ($lists as $l) {
            $v = 'wl:' . $l['code'];
            $html .= '<option value="' . h($v) . '"' . ($v === $u ? ' selected' : '') . '>' . h($l['name']) . ' (' . (int)$l['members'] . ')</option>';
        }
        $html .= '</optgroup>';
    }
    return $html . '</select>';
}

const ICON_SEARCH = '<svg viewBox="0 0 16 16" aria-hidden="true"><circle cx="7" cy="7" r="4.6"/><path d="M10.4 10.4L14 14"/></svg>';

/** Page links + stock search, used in every page header. */
function main_nav(string $current, array $keep = []): string
{
    $pages = ['market' => ['./', 'Market', ['d' => $keep['d'] ?? null, 'u' => $keep['u'] ?? null]],
              'scans' => ['scans.php', 'Scans', ['d' => $keep['d'] ?? null, 'u' => $keep['u'] ?? null]],
              'watch' => ['watch.php', 'Watchlists', ['d' => $keep['d'] ?? null]],
              'journal' => ['journal.php', 'Journal', []],
              'reports' => ['reports.php', 'Reports', []]];
    $html = '<nav class="main" aria-label="Pages">';
    foreach ($pages as $k => [$href, $label, $params]) {
        $html .= '<a href="' . h($href . url($params)) . '"' . ($k === $current ? ' aria-current="page"' : '') . '>' . $label . '</a>';
    }
    $html .= '</nav>';
    $html .= '<form class="search" action="search.php" method="get" role="search">'
        . '<label class="sr-only" for="q">Search stocks</label>'
        . '<span class="sico">' . ICON_SEARCH . '</span>'
        . '<input id="q" type="search" name="q" placeholder="Any NSE or BSE stock" autocomplete="off" spellcheck="false"'
        . ' value="' . h($_GET['q'] ?? '') . '" aria-autocomplete="list" aria-controls="q-list" aria-expanded="false">'
        . '<ul id="q-list" class="sugg" role="listbox" hidden></ul></form>';
    return $html;
}

/** screener.in page of a stock: NSE symbol, or the BSE scrip code for BSE-only stocks. */
function screener_url(string $sym, string $exchange = 'NSE'): string
{
    $key = $sym;
    if ($exchange === 'BSE' && has_table('listing')) {
        $key = q1("SELECT scrip_code FROM listing WHERE exchange = 'BSE' AND symbol = ?", [$sym]) ?: $sym;
    }
    return 'https://www.screener.in/company/' . rawurlencode($key) . '/';
}

/** Message passed back after an action (?msg=...). */
function flash(): string
{
    $m = trim((string)($_GET['msg'] ?? ''));
    return $m === '' ? '' : '<p class="flash" role="status">' . h(mb_substr($m, 0, 300)) . '</p>';
}

// ---------------------------------------------------------------- search over tracked stocks + every listed stock
/**
 * Stocks matching $q. Tracked ones (in the universe) first within each match quality.
 * Each row: exchange, symbol, name, industry, board, listing_date, tracked (bool), security_id.
 */
function search_stocks(string $q, int $limit = 20): array
{
    $q = trim($q);
    if ($q === '') return [];
    $up = mb_strtoupper($q);
    $like = '%' . str_replace(['\\', '%', '_'], ['\\\\', '\\%', '\\_'], $q) . '%';
    $pre = str_replace(['\\', '%', '_'], ['\\\\', '\\%', '\\_'], $up) . '%';
    $out = [];
    $tracked = [];
    $join = has_table('listing') ? 'LEFT JOIN listing l ON l.exchange = s.exchange AND l.symbol = s.symbol' : '';
    $cols = $join ? 'l.board, l.listing_date' : 'NULL AS board, NULL AS listing_date';
    foreach (q("SELECT s.security_id, s.exchange, s.symbol, s.name, s.industry, s.isin, $cols FROM security s $join
                WHERE s.sec_type = 'EQ' AND (s.symbol LIKE ? OR s.name LIKE ?)
                  AND s.security_id IN (SELECT security_id FROM v_universe)", [$pre, $like]) as $r) {
        $r['tracked'] = true;
        $out[] = $r;
        $tracked[$r['exchange'] . ':' . $r['symbol']] = true;
        if ($r['isin']) $tracked['isin:' . $r['isin']] = true;
    }
    if (has_table('listing')) {
        $rows = q("SELECT l.exchange, l.symbol, l.name, l.industry, l.isin, l.board, l.listing_date, l.scrip_code
                   FROM listing l
                   JOIN (SELECT exchange, board, MAX(last_seen) AS newest FROM listing GROUP BY exchange, board) n
                     ON n.exchange = l.exchange AND n.board = l.board
                   WHERE (l.exchange = 'NSE' OR l.on_nse = 0) AND l.last_seen >= n.newest - INTERVAL 5 DAY
                     AND (l.symbol LIKE ? OR l.name LIKE ? OR l.scrip_code = ?)
                   LIMIT 400", [$pre, $like, $q]);
        foreach ($rows as $r) {
            if (isset($tracked[$r['exchange'] . ':' . $r['symbol']]) || ($r['isin'] && isset($tracked['isin:' . $r['isin']]))) continue;
            $r += ['security_id' => null, 'tracked' => false];
            $out[] = $r;
        }
    }
    $rank = function (array $r) use ($up): int {
        $s = mb_strtoupper($r['symbol']);
        $n = mb_strtoupper((string)$r['name']);
        if ($s === $up || ($r['scrip_code'] ?? null) === $up) return 0;
        if (str_starts_with($s, $up)) return 1;
        if (str_starts_with($n, $up) || str_contains($n, ' ' . $up)) return 2;
        return 3;
    };
    usort($out, fn($a, $b) => [$rank($a), !$a['tracked'], $a['exchange'] !== 'NSE', strlen($a['symbol']), $a['symbol']]
                          <=> [$rank($b), !$b['tracked'], $b['exchange'] !== 'NSE', strlen($b['symbol']), $b['symbol']]);
    return array_slice($out, 0, $limit);
}

/** Link to a stock page (BSE-only stocks carry ex=BSE). */
function stock_url(string $sym, ?string $exchange = null, array $extra = []): string
{
    return 'stock.php' . url(['s' => $sym, 'ex' => $exchange === 'BSE' ? 'BSE' : null] + $extra);
}

/** Security row by symbol; NSE first unless ex=BSE is asked for. */
function find_security(string $sym, ?string $ex = null): ?array
{
    if ($sym === '') return null;
    $rows = q("SELECT * FROM security WHERE symbol = ? ORDER BY exchange = ? DESC, sec_type = 'EQ' DESC, exchange = 'NSE' DESC LIMIT 1",
        [$sym, $ex === 'BSE' ? 'BSE' : 'NSE']);
    return $rows[0] ?? null;
}

// ---------------------------------------------------------------- watchlist writes (Watchlists page, search)
/** security_id for a listed stock; creates the security row if needed. One company = one row (ISIN). */
function security_from_listing(array $l): int
{
    if (!empty($l['isin'])) {
        $sid = q1("SELECT security_id FROM security WHERE isin = ? AND sec_type = 'EQ' ORDER BY exchange = 'NSE' DESC LIMIT 1", [$l['isin']]);
        if ($sid) return (int)$sid;
    }
    $sid = q1("SELECT security_id FROM security WHERE exchange = ? AND symbol = ? AND sec_type = 'EQ'", [$l['exchange'], $l['symbol']]);
    if ($sid) return (int)$sid;
    q("INSERT INTO security (exchange, symbol, isin, name, series, industry, sec_type) VALUES (?, ?, ?, ?, ?, ?, 'EQ')",
        [$l['exchange'], $l['symbol'], $l['isin'] ?: null, $l['name'] ?: null,
         $l['exchange'] === 'NSE' ? ($l['series'] ?? null) : null, $l['industry'] ?? null]);
    return (int)db()->lastInsertId();
}

/** 'TCS', 'NSE:TCS', 'BSE:WPIL' or a BSE scrip code -> [security_id, 'EXCH:SYM'] or null. */
function resolve_stock(string $token): ?array
{
    $t = strtoupper(trim($token));
    $ex = null;
    if (str_contains($t, ':')) {
        [$ex, $t] = array_map('trim', explode(':', $t, 2));
        if (!in_array($ex, ['NSE', 'BSE'], true)) return null;
    }
    if ($t === '') return null;
    foreach ($ex ? [$ex] : ['NSE', 'BSE'] as $e) {
        $sid = q1("SELECT security_id FROM security WHERE exchange = ? AND symbol = ? AND sec_type = 'EQ'", [$e, $t]);
        if ($sid) return [(int)$sid, "$e:$t"];
    }
    if (!has_table('listing')) return null;
    if ($ex !== 'BSE') {
        $l = q("SELECT * FROM listing WHERE exchange = 'NSE' AND symbol = ?", [$t])[0] ?? null;
        if ($l) return [security_from_listing($l), "NSE:$t"];
    }
    if ($ex !== 'NSE') {
        $l = q("SELECT * FROM listing WHERE exchange = 'BSE' AND (symbol = ? OR scrip_code = ?) ORDER BY symbol = ? DESC LIMIT 1", [$t, $t, $t])[0] ?? null;
        if ($l) {
            if ($l['on_nse'] && $l['isin']) {
                $n = q("SELECT * FROM listing WHERE exchange = 'NSE' AND isin = ?", [$l['isin']])[0] ?? null;
                if ($n) return [security_from_listing($n), 'NSE:' . $n['symbol']];
            }
            return [security_from_listing($l), 'BSE:' . $l['symbol']];
        }
    }
    return null;
}

/** Add or re-activate a stock in a list. True if it was not there. */
function wl_put(int $wid, int $sid, string $via, ?string $note = null): bool
{
    $note = ($note !== null && trim($note) !== '') ? mb_substr(trim($note), 0, 255) : null;
    $cur = q('SELECT removed_on FROM watchlist_item WHERE watchlist_id = ? AND security_id = ?', [$wid, $sid]);
    if (!$cur) {
        q('INSERT INTO watchlist_item (watchlist_id, security_id, added_on, added_via, note) VALUES (?, ?, CURDATE(), ?, ?)', [$wid, $sid, $via, $note]);
        return true;
    }
    if ($cur[0]['removed_on'] !== null) {
        q('UPDATE watchlist_item SET removed_on = NULL, added_on = CURDATE(), added_via = ?, note = COALESCE(?, note) WHERE watchlist_id = ? AND security_id = ?',
            [$via, $note, $wid, $sid]);
        return true;
    }
    if ($note !== null) q('UPDATE watchlist_item SET note = ? WHERE watchlist_id = ? AND security_id = ?', [$note, $wid, $sid]);
    return false;
}

/** The automatic "My searches" list. */
function searched_list_id(): int
{
    $id = q1("SELECT watchlist_id FROM watchlist WHERE code = 'SEARCHED'");
    if ($id) {
        q("UPDATE watchlist SET active = 1 WHERE watchlist_id = ?", [$id]);
        return (int)$id;
    }
    q("INSERT INTO watchlist (code, name, kind, notes) VALUES ('SEARCHED', 'My searches', 'MANUAL', 'Stocks found with the search box that were not tracked yet')");
    return (int)db()->lastInsertId();
}

/** Has this security got prices yet? */
function has_prices(int $sid): bool
{
    return (bool)q1('SELECT 1 FROM price_daily WHERE security_id = ? LIMIT 1', [$sid]);
}

const LOAD_HINT = 'Prices load with the next market all, or right away with market watch load.';
