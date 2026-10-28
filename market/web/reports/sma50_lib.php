<?php
// 50 SMA cross trades for one stock: calculation + saved results (tables sma_cross_run / sma_cross_trade).
//
// A trade starts on the bar whose close crosses above the 50 SMA (previous close at or below it) and ends on the
// first later bar that closes below the 50 SMA. Entry and exit are at those bars' closes. A trade with no bearish
// cross yet is "running" and valued at the latest close. Daily, weekly and monthly bars use the stored bars and
// indicators (market bars). Entry conditions are recorded so winners and losers can be compared:
// RSI 14, distance from the SMA, SMA slope over 5 bars, volume vs the previous 20 bars, whether the last completed
// higher-timeframe bar was above its own 50 SMA (no look-ahead) and how many bullish crosses came in the 20 bars before.
declare(strict_types=1);

const SC_TF = ['D' => 'Daily', 'W' => 'Weekly', 'M' => 'Monthly'];
const SC_UNIT = ['D' => 'sessions', 'W' => 'weeks', 'M' => 'months'];

function sc_ensure_tables(): void
{
    if (has_table('sma_cross_run') && has_table('sma_cross_trade')) return;
    $sql = file_get_contents(dirname(__DIR__, 2) . '/db/schema.sql');
    foreach (['sma_cross_run', 'sma_cross_trade'] as $t) {
        if (preg_match('/CREATE TABLE IF NOT EXISTS ' . $t . ' \(.*?\) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4/s', $sql, $m)) db()->exec($m[0]);
    }
}

/** Bars with close, high, low, volume, sma50, rsi14 for one timeframe. */
function sc_bars(int $sid, string $tf): array
{
    [$pt, $it, $k] = match ($tf) {
        'D' => ['price_daily', 'indicator_daily', 'trade_date'],
        'W' => ['price_weekly', 'indicator_weekly', 'week_start'],
        'M' => ['price_monthly', 'indicator_monthly', 'month_start'],
    };
    $extra = $tf === 'D' ? '0 AS is_partial' : 'p.is_partial';
    return q("SELECT p.$k AS d, p.high, p.low, p.close, p.volume, $extra, i.sma50, i.rsi14
              FROM $pt p LEFT JOIN $it i ON i.security_id = p.security_id AND i.$k = p.$k
              WHERE p.security_id = ? ORDER BY p.$k", [$sid]);
}

/** Was the last completed higher-timeframe bar before day $d above its 50 SMA? (null = not enough history) */
function sc_above_before(array $hb, string $periodStart): ?bool
{
    $best = null;
    foreach ($hb as $b) {                    // bars are sorted; take the last one that starts before the period of $d
        if ($b['d'] >= $periodStart) break;
        $best = $b;
    }
    if (!$best || $best['sma50'] === null) return null;
    return (float)$best['close'] > (float)$best['sma50'];
}

function sc_trades(array $bars, string $tf, array $wk, array $mo): array
{
    $n = count($bars);
    $c = array_map(fn($b) => (float)$b['close'], $bars);
    $s = array_map(fn($b) => $b['sma50'] === null ? null : (float)$b['sma50'], $bars);
    $trades = [];
    $crossIdx = [];
    for ($i = 1; $i < $n; $i++) {
        if ($s[$i] === null || $s[$i - 1] === null) continue;
        if (!($c[$i - 1] <= $s[$i - 1] && $c[$i] > $s[$i])) continue;
        $crossIdx[] = $i;
        $j = null;
        for ($k = $i + 1; $k < $n; $k++) {
            if ($s[$k] !== null && $c[$k] < $s[$k]) { $j = $k; break; }
        }
        $end = $j ?? $n - 1;
        $hi = $lo = null;
        for ($k = $i + 1; $k <= $end; $k++) {
            $hi = max($hi ?? -INF, (float)$bars[$k]['high']);
            $lo = min($lo ?? INF, (float)$bars[$k]['low']);
        }
        $entry = $c[$i];
        $last = $c[$end];
        $vols = [];
        for ($k = max(0, $i - 20); $k < $i; $k++) $vols[] = (float)$bars[$k]['volume'];
        $avgv = $vols ? array_sum($vols) / count($vols) : 0;
        $d = $bars[$i]['d'];
        $monday = date('Y-m-d', strtotime($d . ' -' . (date('N', strtotime($d)) - 1) . ' days'));
        $first = date('Y-m-01', strtotime($d));
        $trades[] = [
            'entry_date' => $d, 'entry_price' => $entry,
            'exit_date' => $j === null ? null : $bars[$j]['d'], 'exit_price' => $j === null ? null : $c[$j],
            'last_price' => $last, 'bars' => $end - $i,
            'ret_pct' => ($last / $entry - 1) * 100,
            'max_up_pct' => $hi === null ? null : ($hi / $entry - 1) * 100,
            'max_dn_pct' => $lo === null ? null : ($lo / $entry - 1) * 100,
            'rsi_entry' => $bars[$i]['rsi14'] === null ? null : (float)$bars[$i]['rsi14'],
            'dist_sma_pct' => ($entry / $s[$i] - 1) * 100,
            'sma_slope_pct' => ($i >= 5 && $s[$i - 5]) ? ($s[$i] / $s[$i - 5] - 1) * 100 : null,
            'vol_ratio' => $avgv > 0 ? (float)$bars[$i]['volume'] / $avgv : null,
            'wk_above' => $tf === 'D' ? sc_above_before($wk, $monday) : null,
            'mo_above' => $tf !== 'M' ? sc_above_before($mo, $first) : null,
            'prior_crosses' => count(array_filter($crossIdx, fn($x) => $x < $i && $x >= $i - 20)),
            'partial' => (int)$bars[$end]['is_partial'] === 1 && $j === null,
        ];
    }
    return $trades;
}

/** Totals for one timeframe's trades. */
function sc_summary(array $trades, array $bars): array
{
    $closed = array_filter($trades, fn($t) => $t['exit_date'] !== null);
    $rets = array_map(fn($t) => $t['ret_pct'], $trades);
    $wins = array_filter($trades, fn($t) => $t['ret_pct'] > 0);
    $comp = 1.0;
    foreach ($trades as $t) $comp *= 1 + $t['ret_pct'] / 100;
    $best = null;
    foreach ($trades as $k => $t) if ($best === null || $t['ret_pct'] > $trades[$best]['ret_pct']) $best = $k;
    $firstEntry = $trades ? $trades[0]['entry_price'] : null;
    $lastClose = $bars ? (float)end($bars)['close'] : null;
    return [
        'n' => count($trades), 'closed' => count($closed), 'running' => count($trades) - count($closed),
        'win_rate' => $trades ? 100 * count($wins) / count($trades) : null,
        'avg_ret' => $rets ? array_sum($rets) / count($rets) : null,
        'avg_win' => $wins ? array_sum(array_map(fn($t) => $t['ret_pct'], $wins)) / count($wins) : null,
        'avg_loss' => ($l = array_filter($trades, fn($t) => $t['ret_pct'] <= 0)) ? array_sum(array_map(fn($t) => $t['ret_pct'], $l)) / count($l) : null,
        'avg_bars' => $trades ? array_sum(array_map(fn($t) => $t['bars'], $trades)) / count($trades) : null,
        'compound' => $trades ? ($comp - 1) * 100 : null,
        'buy_hold' => ($firstEntry && $lastClose) ? ($lastClose / $firstEntry - 1) * 100 : null,
        'best' => $best,
        'first_bar' => $bars ? $bars[0]['d'] : null,
    ];
}

/** Compute all three timeframes for a stock and save them (replacing a run for the same data date). */
function sc_compute(int $sid): ?int
{
    sc_ensure_tables();
    $asof = q1('SELECT MAX(trade_date) FROM price_daily WHERE security_id = ?', [$sid]);
    if (!$asof) return null;
    $wk = sc_bars($sid, 'W');
    $mo = sc_bars($sid, 'M');
    $all = [];
    $summary = [];
    foreach (SC_TF as $tf => $_) {
        $bars = $tf === 'W' ? $wk : ($tf === 'M' ? $mo : sc_bars($sid, 'D'));
        $all[$tf] = sc_trades($bars, $tf, $wk, $mo);
        $summary[$tf] = sc_summary($all[$tf], $bars);
    }
    $pdo = db();
    $pdo->beginTransaction();
    $old = q1('SELECT run_id FROM sma_cross_run WHERE security_id = ? AND asof = ?', [$sid, $asof]);
    if ($old) {
        q('DELETE FROM sma_cross_trade WHERE run_id = ?', [$old]);
        q('DELETE FROM sma_cross_run WHERE run_id = ?', [$old]);
    }
    q('INSERT INTO sma_cross_run (security_id, asof, computed_at, summary) VALUES (?, ?, NOW(), ?)', [$sid, $asof, json_encode($summary)]);
    $rid = (int)$pdo->lastInsertId();
    $st = $pdo->prepare('INSERT INTO sma_cross_trade (run_id, tf, seq, entry_date, entry_price, exit_date, exit_price, last_price, bars,
        ret_pct, max_up_pct, max_dn_pct, rsi_entry, dist_sma_pct, sma_slope_pct, vol_ratio, wk_above, mo_above, prior_crosses)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)');
    $r2 = fn($v) => $v === null ? null : round((float)$v, 2);
    $b = fn($v) => $v === null ? null : (int)$v;
    foreach ($all as $tf => $trades) {
        foreach ($trades as $k => $t) {
            $st->execute([$rid, $tf, $k + 1, $t['entry_date'], $t['entry_price'], $t['exit_date'], $t['exit_price'], $t['last_price'],
                min($t['bars'], 65535), $r2($t['ret_pct']), $r2($t['max_up_pct']), $r2($t['max_dn_pct']), $r2($t['rsi_entry']),
                $r2($t['dist_sma_pct']), $r2($t['sma_slope_pct']), $r2($t['vol_ratio']), $b($t['wk_above']), $b($t['mo_above']),
                $t['prior_crosses']]);
        }
    }
    $pdo->commit();
    return $rid;
}

/** Saved run (latest, or a given run id) with its trades grouped by timeframe. */
function sc_load(int $sid, ?int $rid = null): ?array
{
    sc_ensure_tables();
    $run = $rid ? (q('SELECT * FROM sma_cross_run WHERE run_id = ? AND security_id = ?', [$rid, $sid])[0] ?? null)
                : (q('SELECT * FROM sma_cross_run WHERE security_id = ? ORDER BY asof DESC LIMIT 1', [$sid])[0] ?? null);
    if (!$run) return null;
    $run['summary'] = json_decode((string)$run['summary'], true) ?: [];
    $run['trades'] = ['D' => [], 'W' => [], 'M' => []];
    foreach (q('SELECT * FROM sma_cross_trade WHERE run_id = ? ORDER BY tf, seq', [$run['run_id']]) as $t) $run['trades'][$t['tf']][] = $t;
    return $run;
}

/** Entry conditions of the big winners (top quarter by return) vs the rest. */
function sc_compare(array $trades): ?array
{
    if (count($trades) < 4) return null;
    $sorted = $trades;
    usort($sorted, fn($a, $b) => (float)$b['ret_pct'] <=> (float)$a['ret_pct']);
    $k = max(1, (int)round(count($sorted) / 4));
    $top = array_slice($sorted, 0, $k);
    $rest = array_slice($sorted, $k);
    $avg = function (array $xs, string $f): ?float {
        $v = array_values(array_filter(array_map(fn($t) => $t[$f], $xs), fn($x) => $x !== null));
        return $v ? array_sum(array_map('floatval', $v)) / count($v) : null;
    };
    $share = function (array $xs, callable $fn): ?float {
        $v = array_values(array_filter($xs, fn($t) => $fn($t) !== null));
        return $v ? 100 * count(array_filter($v, fn($t) => $fn($t))) / count($v) : null;
    };
    $rows = [];
    foreach ([$top, $rest] as $grp) {
        $rows[] = [
            'n' => count($grp),
            'ret' => $avg($grp, 'ret_pct'), 'bars' => $avg($grp, 'bars'),
            'rsi' => $avg($grp, 'rsi_entry'), 'dist' => $avg($grp, 'dist_sma_pct'),
            'slope_up' => $share($grp, fn($t) => $t['sma_slope_pct'] === null ? null : (float)$t['sma_slope_pct'] > 0),
            'slope' => $avg($grp, 'sma_slope_pct'), 'vol' => $avg($grp, 'vol_ratio'),
            'wk' => $share($grp, fn($t) => $t['wk_above'] === null ? null : (int)$t['wk_above'] === 1),
            'mo' => $share($grp, fn($t) => $t['mo_above'] === null ? null : (int)$t['mo_above'] === 1),
            'chop' => $avg($grp, 'prior_crosses'),
        ];
    }
    return ['top' => $rows[0], 'rest' => $rows[1], 'k' => $k];
}
