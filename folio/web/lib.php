<?php
// rcstock folio: shared helpers. Sits on the market module:
//   - database, formatting, stock search and the chart come from market/web/lib.php (same rcstock DB)
//   - prices, bars, indicators, patterns and scans are read from market's tables, never written
//   - held stocks are put in market's FOLIO watchlist so `market all` keeps their data fresh
declare(strict_types=1);

const MARKET_WEB = __DIR__ . '/../../market/web';
if (!is_file(MARKET_WEB . '/lib.php')) {
    http_response_code(500);
    exit('folio needs the market module next to it (rcstock/market/web/lib.php not found).');
}
require_once MARKET_WEB . '/lib.php';

const VERDICTS = ['HOLD' => 'Hold', 'ADD' => 'Add', 'TRIM' => 'Trim', 'EXIT' => 'Exit', 'WATCH' => 'Watch'];
const RELATIONS = ['SELF' => 'Self', 'FAMILY' => 'Family', 'CLIENT' => 'Client'];

/** folio/.env (mail, links, report text). Database settings stay in market/.env. */
function fenv(string $key, ?string $default = null): ?string
{
    static $env = null;
    if ($env === null) {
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
    }
    $v = $env[$key] ?? '';
    return $v === '' ? $default : $v;
}

function folio_ready(): void
{
    if (!has_table('folio_client')) {
        fail_page('folio tables are missing', 'Run <code>folio init-db</code> once to create them in the rcstock database, then reload this page.');
    }
}

function money($v, int $dp = 0): string
{
    if ($v === null) return '–';
    $v = (float)$v;
    $neg = $v < 0;
    $s = number_format(abs($v), $dp, '.', '');
    [$int, $frac] = array_pad(explode('.', $s), 2, null);
    if (strlen($int) > 3) {                    // Indian grouping: 12,34,567
        $last = substr($int, -3);
        $rest = substr($int, 0, -3);
        $rest = preg_replace('/\B(?=(\d{2})+(?!\d))/', ',', $rest);
        $int = $rest . ',' . $last;
    }
    return ($neg ? '−' : '') . '₹' . $int . ($frac !== null ? '.' . $frac : '');
}

function qtyfmt($v): string
{
    $v = (float)$v;
    return abs($v - round($v)) < 0.00005 ? number_format($v, 0) : rtrim(rtrim(number_format($v, 4), '0'), '.');
}

function inlist(array $ids): string
{
    $ids = array_values(array_unique(array_map('intval', $ids)));
    return $ids ? implode(',', $ids) : '0';
}

/** As-of date: the trading day on/before ?d (default latest). */
function asof(): string
{
    return snap_date($_GET['d'] ?? '') ?? date('Y-m-d');
}

function is_today_view(string $d): bool
{
    return $d === latest_date();
}

// ---------------------------------------------------------------- pages
function folio_head(string $title): string
{
    return '<!doctype html><html lang="en"><head><meta charset="utf-8">'
        . '<meta name="viewport" content="width=device-width, initial-scale=1">'
        . '<title>' . h($title) . ' | folio</title>'
        . '<link rel="preconnect" href="https://fonts.googleapis.com"><link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>'
        . '<link href="https://fonts.googleapis.com/css2?family=Archivo:wdth,wght@62..125,300..800&display=swap" rel="stylesheet">'
        . '<link rel="stylesheet" href="asset.php?f=style.css"><link rel="stylesheet" href="assets/folio.css"></head><body>';
}

function folio_nav(string $current, array $crumbs = []): string
{
    $mk = rtrim(fenv('MARKET_URL', 'http://localhost:8085'), '/') . '/';
    $html = '<header class="bar wrap"><a class="brand" href="./">rcstock folio</a><nav class="main" aria-label="Pages">'
        . '<a href="./"' . ($current === 'clients' ? ' aria-current="page"' : '') . '>Clients</a>'
        . '<a href="reports.php"' . ($current === 'reports' ? ' aria-current="page"' : '') . '>Reports</a>'
        . '<a href="mf.php"' . ($current === 'mf' ? ' aria-current="page"' : '') . '>Funds</a>'
        . '<a href="' . h($mk) . '">Market ↗</a></nav></header>';
    if ($crumbs) {
        $parts = [];
        foreach ($crumbs as $label => $href) $parts[] = $href ? '<a href="' . h($href) . '">' . h($label) . '</a>' : '<span>' . h($label) . '</span>';
        $html .= '<nav class="crumbs wrap" aria-label="You are here">' . implode('<span class="sep">/</span>', $parts) . '</nav>';
    }
    return $html;
}

/** Chart dialog + market's app.js (served through asset.php) + folio.js. */
function folio_scripts(): string
{
    $s = page_scripts();
    $s = str_replace(['assets/vendor/lightweight-charts.standalone.production.js', 'assets/app.js'],
                     ['asset.php?f=vendor/lightweight-charts.standalone.production.js', 'asset.php?f=app.js'], $s);
    return $s . '<script src="assets/folio.js" defer></script></body></html>';
}

function date_form(string $d, array $keep): string
{
    $html = '<form class="asof" method="get">';
    foreach ($keep as $k => $v) if ($v !== null && $v !== '') $html .= '<input type="hidden" name="' . h($k) . '" value="' . h($v) . '">';
    $latest = latest_date();
    $html .= '<label>Values as of <input type="date" name="d" value="' . h($d) . '" max="' . h($latest ?? '') . '" onchange="this.form.submit()"></label>';
    if ($latest && $d !== $latest) $html .= ' <a href="' . h(url($keep)) . '">latest (' . h(nice_date($latest, 'j M')) . ')</a>';
    return $html . '</form>';
}

function back_to(string $fallback): string
{
    $r = (string)($_POST['back'] ?? $_GET['back'] ?? '');
    return ($r !== '' && !preg_match('~^[a-z]+:|^//~i', $r)) ? $r : $fallback;
}

function redirect(string $to, ?string $msg = null): void
{
    if ($msg !== null) $to .= (str_contains($to, '?') ? '&' : '?') . 'msg=' . rawurlencode($msg);
    header('Location: ' . $to, true, 303);
    exit;
}

// ---------------------------------------------------------------- lookups
function client(int $id): ?array
{
    return q('SELECT * FROM folio_client WHERE client_id = ?', [$id])[0] ?? null;
}

function portfolio(int $id): ?array
{
    return q('SELECT p.*, c.name AS client_name FROM folio_portfolio p JOIN folio_client c USING (client_id) WHERE p.portfolio_id = ?', [$id])[0] ?? null;
}

function portfolios_of(int $cid): array
{
    return q('SELECT * FROM folio_portfolio WHERE client_id = ? AND active = 1 ORDER BY name', [$cid]);
}

function benchmark(): ?array
{
    static $b = false;
    if ($b !== false) return $b;
    $code = fenv('BENCHMARK', 'NIFTY50');
    $b = q("SELECT i.code, i.name, i.security_id FROM index_master i WHERE i.code = ? AND i.security_id IS NOT NULL", [$code])[0] ?? null;
    return $b;
}

// ---------------------------------------------------------------- watchlist link to market
function folio_list_id(): int
{
    $id = q1("SELECT watchlist_id FROM watchlist WHERE code = 'FOLIO'");
    if ($id) {
        q('UPDATE watchlist SET active = 1 WHERE watchlist_id = ?', [$id]);
        return (int)$id;
    }
    q("INSERT INTO watchlist (code, name, kind, notes) VALUES ('FOLIO', 'Portfolio holdings', 'MANUAL', 'Filled by folio: every stock held in a portfolio')");
    return (int)db()->lastInsertId();
}

/** Keep one stock's FOLIO membership in line with whether any portfolio holds it. */
function folio_list_sync(int $sid): void
{
    $wid = folio_list_id();
    $held = (bool)q1("SELECT 1 FROM folio_holding WHERE asset_type = 'EQ' AND security_id = ? LIMIT 1", [$sid]);
    if ($held) wl_put($wid, $sid, 'rule');
    else q('UPDATE watchlist_item SET removed_on = CURDATE() WHERE watchlist_id = ? AND security_id = ? AND removed_on IS NULL', [$wid, $sid]);
}

function next_lot(int $pid, string $type, int $assetId): int
{
    $col = $type === 'MF' ? 'scheme_code' : 'security_id';
    return 1 + (int)q1("SELECT COALESCE(MAX(lot_no), 0) FROM folio_holding WHERE portfolio_id = ? AND asset_type = ? AND $col = ?", [$pid, $type, $assetId]);
}

// ---------------------------------------------------------------- valuation
/**
 * Lots of the given portfolios bought on or before $d, valued on $d, plus per-asset totals.
 * Returns ['lots' => [...], 'assets' => [key => [...]], 'tot' => [...], 'd' => $d]
 */
function valuation(array $pids, string $d): array
{
    $in = inlist($pids);
    $lots = q("SELECT h.*, p.name AS pf_name, s.symbol, s.exchange, s.name AS sec_name, s.industry,
                      m.name AS mf_name, m.category AS mf_category, m.amc
               FROM folio_holding h
               JOIN folio_portfolio p ON p.portfolio_id = h.portfolio_id
               LEFT JOIN security s ON s.security_id = h.security_id
               LEFT JOIN folio_mf_scheme m ON m.scheme_code = h.scheme_code
               WHERE h.portfolio_id IN ($in) AND h.buy_date <= ?
               ORDER BY h.asset_type, COALESCE(s.symbol, m.name), h.lot_no", [$d]);
    $sids = $codes = [];
    foreach ($lots as $l) {
        if ($l['asset_type'] === 'EQ') $sids[] = (int)$l['security_id']; else $codes[] = (int)$l['scheme_code'];
    }
    // last close on/before d, and the session before it (for the day's move)
    $px = [];
    if ($sids) {
        foreach (q("SELECT p.security_id, p.trade_date, p.close,
                           (SELECT p2.close FROM price_daily p2 WHERE p2.security_id = p.security_id AND p2.trade_date < p.trade_date
                            ORDER BY p2.trade_date DESC LIMIT 1) AS prev_close
                    FROM price_daily p
                    JOIN (SELECT security_id, MAX(trade_date) AS md FROM price_daily
                          WHERE security_id IN (" . inlist($sids) . ") AND trade_date <= ? GROUP BY security_id) x
                      ON x.security_id = p.security_id AND x.md = p.trade_date", [$d]) as $r) {
            $px['EQ:' . $r['security_id']] = ['price' => (float)$r['close'], 'date' => $r['trade_date'],
                                              'prev' => $r['prev_close'] !== null ? (float)$r['prev_close'] : null];
        }
    }
    if ($codes) {
        foreach (q("SELECT n.scheme_code, n.nav_date, n.nav,
                           (SELECT n2.nav FROM folio_mf_nav n2 WHERE n2.scheme_code = n.scheme_code AND n2.nav_date < n.nav_date
                            ORDER BY n2.nav_date DESC LIMIT 1) AS prev_nav
                    FROM folio_mf_nav n
                    JOIN (SELECT scheme_code, MAX(nav_date) AS md FROM folio_mf_nav
                          WHERE scheme_code IN (" . inlist($codes) . ") AND nav_date <= ? GROUP BY scheme_code) x
                      ON x.scheme_code = n.scheme_code AND x.md = n.nav_date", [$d]) as $r) {
            $px['MF:' . $r['scheme_code']] = ['price' => (float)$r['nav'], 'date' => $r['nav_date'],
                                              'prev' => $r['prev_nav'] !== null ? (float)$r['prev_nav'] : null];
        }
        // scheme list's latest NAV when no history row is there yet
        foreach (q("SELECT scheme_code, last_nav, last_nav_date FROM folio_mf_scheme
                    WHERE scheme_code IN (" . inlist($codes) . ") AND last_nav IS NOT NULL AND last_nav_date <= ?", [$d]) as $r) {
            $k = 'MF:' . $r['scheme_code'];
            if (!isset($px[$k]) || $px[$k]['date'] < $r['last_nav_date']) $px[$k] = ['price' => (float)$r['last_nav'], 'date' => $r['last_nav_date'], 'prev' => null];
        }
    }
    // benchmark: the same money put in the index on each buy date
    $bench = benchmark();
    $bser = [];
    if ($bench && $lots) {
        $minBuy = min(array_column($lots, 'buy_date'));
        foreach (q('SELECT trade_date, close FROM price_daily WHERE security_id = ? AND trade_date BETWEEN ? - INTERVAL 15 DAY AND ? ORDER BY trade_date',
                   [$bench['security_id'], $minBuy, $d]) as $r) $bser[$r['trade_date']] = (float)$r['close'];
    }
    $bAt = function (string $day) use ($bser): ?float {
        $v = null;
        foreach ($bser as $dt => $c) { if ($dt > $day) break; $v = $c; }
        return $v;
    };
    $bNow = $bser ? end($bser) : null;

    $assets = [];
    $tot = ['invested' => 0.0, 'value' => 0.0, 'priced_invested' => 0.0, 'day' => 0.0, 'bench_value' => 0.0, 'bench_ok' => true,
            'flows' => [], 'bench_flows' => [], 'unpriced' => 0, 'lots' => count($lots), 'first_buy' => null];
    foreach ($lots as &$l) {
        $key = $l['asset_type'] . ':' . ($l['asset_type'] === 'EQ' ? $l['security_id'] : $l['scheme_code']);
        $l['key'] = $key;
        $qty = (float)$l['qty'];
        $cost = $qty * (float)$l['price'];
        $p = $px[$key] ?? null;
        $l['cost'] = $cost;
        $l['ltp'] = $p['price'] ?? null;
        $l['value'] = $p ? $qty * $p['price'] : null;
        $l['pnl'] = $p ? $l['value'] - $cost : null;
        $l['pnl_pct'] = ($p && $cost > 0) ? ($l['value'] / $cost - 1) * 100 : null;
        $l['days'] = (int)((strtotime($d) - strtotime($l['buy_date'])) / 86400);
        $l['cagr'] = ($p && $cost > 0 && $l['days'] >= 365) ? (pow($l['value'] / $cost, 365 / $l['days']) - 1) * 100 : null;
        $bb = $bAt($l['buy_date']);
        $l['bench_value'] = ($bb && $bNow) ? $cost * $bNow / $bb : null;

        $tot['invested'] += $cost;
        $tot['first_buy'] = $tot['first_buy'] === null ? $l['buy_date'] : min($tot['first_buy'], $l['buy_date']);
        if ($p) {
            $tot['value'] += $l['value'];
            $tot['priced_invested'] += $cost;
            $tot['flows'][] = [$l['buy_date'], -$cost];
            if ($p['prev'] !== null && $p['date'] === $d) $tot['day'] += $qty * ($p['price'] - $p['prev']);
            if ($l['bench_value'] !== null) { $tot['bench_value'] += $l['bench_value']; $tot['bench_flows'][] = [$l['buy_date'], -$cost]; }
            else $tot['bench_ok'] = false;
        } else {
            $tot['unpriced']++;
        }

        if (!isset($assets[$key])) {
            $isEq = $l['asset_type'] === 'EQ';
            $assets[$key] = [
                'key' => $key, 'type' => $l['asset_type'], 'security_id' => $l['security_id'], 'scheme_code' => $l['scheme_code'],
                'symbol' => $isEq ? $l['symbol'] : null, 'exchange' => $l['exchange'],
                'name' => $isEq ? $l['sec_name'] : ($l['mf_name'] ?? 'Scheme ' . $l['scheme_code']),
                'group' => $isEq ? ($l['industry'] ?: 'Other / unclassified') : ('Mutual fund: ' . mf_bucket($l['mf_category'])),
                'mf_category' => $l['mf_category'], 'amc' => $l['amc'],
                'qty' => 0.0, 'invested' => 0.0, 'value' => $p ? 0.0 : null, 'ltp' => $p['price'] ?? null, 'px_date' => $p['date'] ?? null,
                'prev' => $p['prev'] ?? null, 'bench_value' => 0.0, 'lots' => [], 'first_buy' => $l['buy_date'], 'portfolios' => [],
            ];
        }
        $a = &$assets[$key];
        $a['qty'] += $qty;
        $a['invested'] += $cost;
        if ($p) $a['value'] += $l['value'];
        if ($l['bench_value'] !== null) $a['bench_value'] += $l['bench_value'];
        $a['lots'][] = &$l;
        $a['first_buy'] = min($a['first_buy'], $l['buy_date']);
        $a['portfolios'][$l['portfolio_id']] = $l['pf_name'];
        unset($a);
    }
    unset($l);
    foreach ($assets as &$a) {
        $a['avg'] = $a['qty'] > 0 ? $a['invested'] / $a['qty'] : null;
        $a['pnl'] = $a['value'] !== null ? $a['value'] - $a['invested'] : null;
        $a['pnl_pct'] = ($a['value'] !== null && $a['invested'] > 0) ? ($a['value'] / $a['invested'] - 1) * 100 : null;
        $a['weight'] = ($a['value'] !== null && $tot['value'] > 0) ? 100 * $a['value'] / $tot['value'] : null;
        $a['day_pct'] = ($a['prev'] && $a['ltp'] && $a['px_date'] === $d) ? ($a['ltp'] / $a['prev'] - 1) * 100 : null;
        $a['xirr'] = null;
        if ($a['value'] !== null && (strtotime($d) - strtotime($a['first_buy'])) >= 90 * 86400) {
            $a['xirr'] = xirr(array_merge(array_map(fn($x) => [$x['buy_date'], -$x['cost']], $a['lots']), [[$d, $a['value']]]));
        }
    }
    unset($a);
    uasort($assets, fn($x, $y) => [$x['type'], -($x['value'] ?? -1)] <=> [$y['type'], -($y['value'] ?? -1)]);

    $tot['pnl'] = $tot['value'] - $tot['priced_invested'];
    $tot['pnl_pct'] = $tot['priced_invested'] > 0 ? ($tot['value'] / $tot['priced_invested'] - 1) * 100 : null;
    $prevValue = $tot['value'] - $tot['day'];
    $tot['day_pct'] = $prevValue > 0 && $tot['day'] != 0.0 ? 100 * $tot['day'] / $prevValue : null;
    $longEnough = $tot['first_buy'] && (strtotime($d) - strtotime($tot['first_buy'])) >= 90 * 86400;
    $tot['xirr'] = ($longEnough && $tot['flows']) ? xirr(array_merge($tot['flows'], [[$d, $tot['value']]])) : null;
    $tot['bench_ok'] = $tot['bench_ok'] && $bench && $tot['bench_flows'];
    $tot['bench_xirr'] = ($longEnough && $tot['bench_ok']) ? xirr(array_merge($tot['bench_flows'], [[$d, $tot['bench_value']]])) : null;
    $tot['bench_pnl_pct'] = ($tot['bench_ok'] && $tot['priced_invested'] > 0) ? ($tot['bench_value'] / $tot['priced_invested'] - 1) * 100 : null;
    $tot['bench'] = $bench;
    return ['lots' => $lots, 'assets' => $assets, 'tot' => $tot, 'd' => $d];
}

function mf_bucket(?string $cat): string
{
    if (!$cat) return 'unclassified';
    $c = preg_replace('/^(Open|Close|Interval) Ended Schemes?\s*/i', '', $cat);
    return trim(preg_replace('/\s+Scheme\b/i', '', $c)) ?: $cat;
}

/** Annualised return (% a year) for dated cash flows [[Y-m-d, amount], ...]; null if it can't be solved. */
function xirr(array $flows): ?float
{
    if (count($flows) < 2) return null;
    $t0 = strtotime(min(array_column($flows, 0)));
    $f = function (float $r) use ($flows, $t0): float {
        $s = 0.0;
        foreach ($flows as [$dt, $amt]) $s += $amt / pow(1 + $r, (strtotime($dt) - $t0) / 86400 / 365);
        return $s;
    };
    $lo = -0.9999; $hi = 10.0;
    $flo = $f($lo); $fhi = $f($hi);
    if ($flo * $fhi > 0) return null;
    for ($i = 0; $i < 200; $i++) {
        $mid = ($lo + $hi) / 2;
        $fm = $f($mid);
        if (abs($fm) < 1e-7) break;
        if ($flo * $fm < 0) { $hi = $mid; } else { $lo = $mid; $flo = $fm; }
    }
    return 100 * ($lo + $hi) / 2;
}

/** Allocation by a field of the asset rows: [label => [value, pct, count]] biggest first. */
function allocation(array $assets, callable $by): array
{
    $out = [];
    $total = 0.0;
    foreach ($assets as $a) {
        if ($a['value'] === null) continue;
        $k = $by($a);
        $out[$k] ??= ['value' => 0.0, 'count' => 0];
        $out[$k]['value'] += $a['value'];
        $out[$k]['count']++;
        $total += $a['value'];
    }
    foreach ($out as &$o) $o['pct'] = $total > 0 ? 100 * $o['value'] / $total : 0;
    unset($o);
    uasort($out, fn($x, $y) => $y['value'] <=> $x['value']);
    return $out;
}

/** Market-cap bucket from current index membership (Nifty 500 = large 100 + mid 150 + small 250). */
function cap_buckets(array $sids): array
{
    if (!$sids) return [];
    $m = [];
    foreach (q("SELECT m.security_id, i.code FROM index_membership m JOIN index_master i USING (index_id)
                WHERE m.valid_to IS NULL AND i.code IN ('NIFTY50','NIFTY500','NIFTYMIDCAP150','NIFTYSMLCAP250','NIFTYMICROCAP250')
                  AND m.security_id IN (" . inlist($sids) . ")") as $r) $m[(int)$r['security_id']][$r['code']] = true;
    $out = [];
    foreach ($sids as $sid) {
        $c = $m[$sid] ?? [];
        $out[$sid] = isset($c['NIFTYMIDCAP150']) ? 'Mid cap' : (isset($c['NIFTYSMLCAP250']) ? 'Small cap'
            : (isset($c['NIFTY50']) || isset($c['NIFTY500']) ? 'Large cap' : (isset($c['NIFTYMICROCAP250']) ? 'Micro cap' : 'Outside Nifty 500')));
    }
    return $out;
}

// ---------------------------------------------------------------- technical review (market's indicators)
/**
 * Health check for stocks as of $d, from market's tables only.
 * security_id => [close, date, d (daily ind), w, m, hi52, lo52, from_hi, pats[D|W|M], scans, trend[D50,W50,M50,D200], score, label, alerts]
 */
function health(array $sids, string $d, array $assets = []): array
{
    $sids = array_values(array_unique(array_map('intval', array_filter($sids))));
    if (!$sids) return [];
    $in = inlist($sids);
    $out = [];
    foreach (q("SELECT v.* FROM v_daily_ind v JOIN (SELECT security_id, MAX(trade_date) AS md FROM price_daily
                WHERE security_id IN ($in) AND trade_date <= ? GROUP BY security_id) x
                ON x.security_id = v.security_id AND x.md = v.trade_date", [$d]) as $r) {
        $out[(int)$r['security_id']] = ['close' => (float)$r['close'], 'date' => $r['trade_date'], 'D' => $r, 'W' => null, 'M' => null,
                                        'pats' => ['D' => [], 'W' => [], 'M' => []], 'scans' => []];
    }
    foreach (q("SELECT v.* FROM v_weekly_ind v JOIN (SELECT security_id, MAX(week_start) AS mw FROM price_weekly
                WHERE security_id IN ($in) AND week_start <= ? GROUP BY security_id) x
                ON x.security_id = v.security_id AND x.mw = v.week_start", [$d]) as $r) {
        if (isset($out[(int)$r['security_id']])) $out[(int)$r['security_id']]['W'] = $r;
    }
    foreach (q("SELECT v.* FROM v_monthly_ind v JOIN (SELECT security_id, MAX(month_start) AS mm FROM price_monthly
                WHERE security_id IN ($in) AND month_start <= ? GROUP BY security_id) x
                ON x.security_id = v.security_id AND x.mm = v.month_start", [$d]) as $r) {
        if (isset($out[(int)$r['security_id']])) $out[(int)$r['security_id']]['M'] = $r;
    }
    foreach (q("SELECT security_id, MAX(high) AS hi, MIN(low) AS lo FROM price_daily
                WHERE security_id IN ($in) AND trade_date > ? - INTERVAL 365 DAY AND trade_date <= ? GROUP BY security_id", [$d, $d]) as $r) {
        $sid = (int)$r['security_id'];
        if (!isset($out[$sid])) continue;
        $out[$sid]['hi52'] = (float)$r['hi'];
        $out[$sid]['lo52'] = (float)$r['lo'];
    }
    $minBar = date('Y-m-01', strtotime($d . ' -1 month'));
    foreach (q("SELECT security_id, timeframe, bar_date, pattern, direction FROM candle_pattern
                WHERE security_id IN ($in) AND bar_date >= ? AND bar_date <= ?", [$minBar, $d]) as $p) {
        $sid = (int)$p['security_id'];
        if (!isset($out[$sid])) continue;
        $bar = ['D' => $out[$sid]['date'], 'W' => $out[$sid]['W']['week_start'] ?? null, 'M' => $out[$sid]['M']['month_start'] ?? null][$p['timeframe']] ?? null;
        if ($bar && $p['bar_date'] === $bar) $out[$sid]['pats'][$p['timeframe']][] = $p;
    }
    if (has_table('scan_result')) {
        $from = sessions_back($d, 10) ?? $d;
        foreach (q("SELECT r.security_id, r.scan_date, r.scan_code, d.priority, d.name FROM scan_result r JOIN scan_definition d USING (scan_code)
                    WHERE r.security_id IN ($in) AND r.scan_date > ? AND r.scan_date <= ?
                    ORDER BY r.scan_date DESC, d.sort_order", [$from, $d]) as $s) {
            $sid = (int)$s['security_id'];
            if (isset($out[$sid])) $out[$sid]['scans'][] = $s;
        }
    }
    $lossAlert = (float)fenv('LOSS_ALERT_PCT', '15');
    $bySid = [];
    foreach ($assets as $a) if ($a['type'] === 'EQ') $bySid[(int)$a['security_id']] = $a;
    foreach ($out as $sid => &$h) {
        $c = $h['close'];
        $above = fn($sma) => $sma === null ? null : $c > (float)$sma;
        $h['trend'] = ['D50' => $above($h['D']['sma50']), 'W50' => $above($h['W']['sma50'] ?? null),
                       'M50' => $above($h['M']['sma50'] ?? null), 'D200' => $above($h['D']['sma200'])];
        $known = array_filter($h['trend'], fn($v) => $v !== null);
        $h['score'] = count(array_filter($known));
        $h['known'] = count($known);
        $h['label'] = !$h['known'] ? 'Not enough history'
            : [4 => 'Strong uptrend', 3 => 'Uptrend', 2 => 'Mixed', 1 => 'Weak', 0 => 'Downtrend'][(int)round($h['score'] * 4 / $h['known'])];
        $h['from_hi'] = isset($h['hi52']) && $h['hi52'] > 0 ? ($c / $h['hi52'] - 1) * 100 : null;
        $h['from_lo'] = isset($h['lo52']) && $h['lo52'] > 0 ? ($c / $h['lo52'] - 1) * 100 : null;
        $al = [];
        $rd = $h['D']['rsi14'] !== null ? (float)$h['D']['rsi14'] : null;
        if ($rd !== null && $rd >= 70) $al[] = ['warn', 'Daily RSI ' . num($rd, 0) . ' – overbought'];
        if ($rd !== null && $rd <= 30) $al[] = ['warn', 'Daily RSI ' . num($rd, 0) . ' – oversold'];
        if ($h['trend']['W50'] === false && $h['trend']['M50'] === false) $al[] = ['bad', 'Below weekly and monthly 50 SMA'];
        if ($h['from_hi'] !== null && $h['from_hi'] <= -30) $al[] = ['bad', pct($h['from_hi'], 0) . ' from 52-week high'];
        if ($h['from_hi'] !== null && $h['from_hi'] >= -2) $al[] = ['good', 'At / near 52-week high'];
        $a = $bySid[$sid] ?? null;
        if ($a && $a['pnl_pct'] !== null && $a['pnl_pct'] <= -$lossAlert) $al[] = ['bad', 'Down ' . pct(-$a['pnl_pct'], 1, false) . ' on cost'];
        foreach (['D', 'W', 'M'] as $tf) foreach ($h['pats'][$tf] as $p) {
            if ($p['direction'] !== 'NEUTRAL' && $tf !== 'D') $al[] = [$p['direction'] === 'BULL' ? 'good' : 'warn',
                ['W' => 'Weekly', 'M' => 'Monthly'][$tf] . ' ' . strtolower(pattern_label($p['pattern']))];
        }
        $h['alerts'] = $al;
    }
    unset($h);
    return $out;
}

function trend_dots(?array $h): string
{
    $names = ['D50' => ['D', 'Daily 50 SMA'], 'W50' => ['W', 'Weekly 50 SMA'], 'M50' => ['M', 'Monthly 50 SMA'], 'D200' => ['200', 'Daily 200 SMA']];
    $html = '';
    foreach ($names as $k => [$lbl, $title]) {
        $v = $h['trend'][$k] ?? null;
        $html .= '<span class="tdot ' . ($v === null ? 'na' : ($v ? 'yes' : 'no')) . ($k === 'D200' ? ' wide' : '') . '" title="'
            . $title . ': ' . ($v === null ? 'not enough history' : ($v ? 'price above' : 'price below')) . '">' . $lbl . '</span>';
    }
    return $html;
}

function label_tone(string $label): string
{
    return ['Strong uptrend' => 'up', 'Uptrend' => 'up', 'Mixed' => 'flat', 'Weak' => 'down', 'Downtrend' => 'down'][$label] ?? 'flat';
}

// ---------------------------------------------------------------- notes
/** Notes for a client; filter by portfolio ids (null = all) and date. Keyed lists: client / portfolio / asset. */
function notes_for(int $cid, ?array $pids = null, ?string $since = null, bool $reportOnly = false): array
{
    $w = ['n.client_id = ?'];
    $p = [$cid];
    if ($pids !== null) $w[] = '(n.portfolio_id IS NULL OR n.portfolio_id IN (' . inlist($pids) . '))';
    if ($since) { $w[] = 'n.note_date >= ?'; $p[] = $since; }
    if ($reportOnly) $w[] = 'n.in_report = 1';
    return q('SELECT n.*, s.symbol, s.exchange, m.name AS mf_name, f.name AS pf_name FROM folio_note n
              LEFT JOIN security s ON s.security_id = n.security_id
              LEFT JOIN folio_mf_scheme m ON m.scheme_code = n.scheme_code
              LEFT JOIN folio_portfolio f ON f.portfolio_id = n.portfolio_id
              WHERE ' . implode(' AND ', $w) . ' ORDER BY n.note_date DESC, n.note_id DESC', $p);
}

function note_key(array $n): string
{
    if ($n['asset_type'] === 'EQ' && $n['security_id']) return 'EQ:' . $n['security_id'];
    if ($n['asset_type'] === 'MF' && $n['scheme_code']) return 'MF:' . $n['scheme_code'];
    return $n['portfolio_id'] ? 'PF' : 'CLIENT';
}

function note_subject(array $n): string
{
    if ($n['symbol']) return $n['symbol'];
    if ($n['mf_name']) return $n['mf_name'];
    return $n['pf_name'] ? $n['pf_name'] : 'General';
}

function verdict_chip(?string $v): string
{
    if (!$v) return '';
    $tone = ['ADD' => 'bull', 'HOLD' => 'neutral', 'WATCH' => 'neutral', 'TRIM' => 'bear', 'EXIT' => 'bear'][$v] ?? 'neutral';
    return '<span class="chip ' . $tone . ' verdict">' . h(VERDICTS[$v] ?? $v) . '</span>';
}

function nl(string $s): string
{
    return nl2br(h($s), false);
}

/** Edit / delete controls under a note. */
function note_edit(array $n, string $back): string
{
    $v = '';
    if ($n['asset_type']) {
        $v = '<select name="verdict" aria-label="Verdict"><option value="">No verdict</option>';
        foreach (VERDICTS as $k => $lbl) $v .= '<option value="' . $k . '"' . ($n['verdict'] === $k ? ' selected' : '') . '>' . $lbl . '</option>';
        $v .= '</select>';
    }
    return '<details class="edit"><summary>Edit</summary>'
        . '<form class="noteform" method="post" action="act.php"><input type="hidden" name="act" value="note_save">'
        . '<input type="hidden" name="note_id" value="' . (int)$n['note_id'] . '"><input type="hidden" name="back" value="' . h($back) . '">'
        . '<textarea name="body" rows="3" required>' . h($n['body']) . '</textarea><div class="row">' . $v
        . '<input type="date" name="note_date" value="' . h($n['note_date']) . '" aria-label="Note date">'
        . '<label class="chk"><input type="checkbox" name="in_report" value="1"' . ($n['in_report'] ? ' checked' : '') . '> In client report</label>'
        . '<button class="btn primary" type="submit">Save</button></div></form>'
        . '<form method="post" action="act.php" class="del"><input type="hidden" name="act" value="note_delete">'
        . '<input type="hidden" name="note_id" value="' . (int)$n['note_id'] . '"><input type="hidden" name="back" value="' . h($back) . '">'
        . '<button class="btn warn" type="submit" data-confirm="Delete this note?">Delete note</button></form></details>';
}

/** Small note form (client / portfolio / holding). */
function note_form(int $cid, ?int $pid, ?string $type, ?int $assetId, string $back, bool $verdict = false, string $label = 'Add note'): string
{
    $html = '<form class="noteform" method="post" action="act.php"><input type="hidden" name="act" value="note_add">'
        . '<input type="hidden" name="client_id" value="' . $cid . '"><input type="hidden" name="back" value="' . h($back) . '">'
        . ($pid ? '<input type="hidden" name="portfolio_id" value="' . $pid . '">' : '')
        . ($type ? '<input type="hidden" name="asset_type" value="' . h($type) . '"><input type="hidden" name="asset_id" value="' . (int)$assetId . '">' : '')
        . '<textarea name="body" rows="3" required placeholder="Your note"></textarea><div class="row">';
    if ($verdict) {
        $html .= '<select name="verdict" aria-label="Verdict"><option value="">No verdict</option>';
        foreach (VERDICTS as $k => $v) $html .= '<option value="' . $k . '">' . $v . '</option>';
        $html .= '</select>';
    }
    return $html . '<input type="date" name="note_date" value="' . date('Y-m-d') . '" aria-label="Note date">'
        . '<label class="chk"><input type="checkbox" name="in_report" value="1" checked> In client report</label>'
        . '<button class="btn primary" type="submit">' . h($label) . '</button></div></form>';
}
