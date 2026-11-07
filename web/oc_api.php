<?php
/**
 * JSON API for the option-chain backtester (oc.php).
 *
 *   GET  ?a=meta                                   trading dates, where the tables are
 *   GET  ?a=symbols&dt=YYYY-MM-DD                  symbols with options on that day
 *   GET  ?a=chain&sym=NIFTY&dt=YYYY-MM-DD          spot, futures and the chain of EVERY expiry on that day
 *   GET  ?a=trades&dt=YYYY-MM-DD[&sym=NIFTY]       backtest trades valued on that day
 *   GET  ?a=path&trade=ID&to=YYYY-MM-DD            the trade's P&L on each day from entry to `to`
 *   POST ?a=place      {name, sym, dt, trade_id?, legs:[{side, expdt, stk, opt, lots, px}]}
 *   POST ?a=close_leg  {leg_id, dt}        POST ?a=close_trade {trade_id, dt}
 *   POST ?a=reopen_leg {leg_id}            POST ?a=delete_trade {trade_id}     POST ?a=delete_leg {leg_id}
 *   POST ?a=rename     {trade_id, name, note}
 *
 * Prices are NSE bhavcopy closing prices (tblfo.cls) unless &basis=lst (last traded) is given.
 * A leg past its expiry is valued at its price on the expiry day (the settlement); a contract with no row on a
 * day is valued at its last earlier price and flagged "stale".
 */
declare(strict_types=1);
require __DIR__ . '/oc_lib.php';

header('Content-Type: application/json; charset=utf-8');
header('Cache-Control: no-store');

function out($data, int $code = 200): void
{
    http_response_code($code);
    echo json_encode(['ok' => $code < 400, 'data' => $data], JSON_UNESCAPED_SLASHES | JSON_PRESERVE_ZERO_FRACTION);
    exit;
}

function fail(string $msg, int $code = 400): void
{
    http_response_code($code);
    echo json_encode(['ok' => false, 'error' => $msg], JSON_UNESCAPED_SLASHES);
    exit;
}

function body(): array
{
    $j = json_decode((string)file_get_contents('php://input'), true);
    return is_array($j) ? $j : $_POST;
}

function want_date($v, string $what = 'dt'): string
{
    $v = trim((string)$v);
    if (!preg_match('/^\d{4}-\d{2}-\d{2}$/', $v)) {
        fail("$what must be a date YYYY-MM-DD");
    }
    return $v;
}

const CE_SET = "('CE','C','CALL')";
const PE_SET = "('PE','P','PUT')";

function opt_sql(string $opt): string
{
    $opt = strtoupper($opt);
    if ($opt === 'CE') return 'UPPER(opt) IN ' . CE_SET;
    if ($opt === 'PE') return 'UPPER(opt) IN ' . PE_SET;
    return "UPPER(opt) IN ('XX','FUT','')";                     // futures rows
}

function basis(): string
{
    return (($_GET['basis'] ?? '') === 'lst') ? 'lst' : 'cls';
}

// ------------------------------------------------------------------ backtest tables (in the main DB, rcstock)
function bt(string $t): string
{
    return '`' . str_replace('`', '', oc_main_db()) . "`.`$t`";
}

/** Does oc_bt_leg have the entry_fill column? (read from information_schema, cached; $refresh re-reads) */
function has_fill_col(bool $refresh = false): bool
{
    static $has = null;
    if ($has === null || $refresh) {
        $has = (bool)oc_q1('SELECT COUNT(*) FROM information_schema.columns WHERE table_schema = ? AND table_name = ? AND column_name = ?',
            [oc_main_db(), 'oc_bt_leg', 'entry_fill'], false);
    }
    return $has;
}

function ensure_schema(): void
{
    static $done = false;
    if ($done) return;
    $done = true;
    $pdo = oc_pdo(false);
    $pdo->exec('CREATE TABLE IF NOT EXISTS ' . bt('oc_bt_trade') . " (
        id         INT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
        name       VARCHAR(60)  NOT NULL,
        sym        VARCHAR(30)  NOT NULL,
        entry_dt   DATE         NOT NULL COMMENT 'day the first leg was entered',
        note       VARCHAR(300) NULL,
        created_at DATETIME     DEFAULT CURRENT_TIMESTAMP,
        KEY ix_ocbt_sym (sym)
    ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='option-chain backtest trades (oc.php)'");
    $pdo->exec('CREATE TABLE IF NOT EXISTS ' . bt('oc_bt_leg') . " (
        id         INT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
        trade_id   INT UNSIGNED NOT NULL,
        side       VARCHAR(4)   NOT NULL COMMENT 'buy | sell',
        expdt      DATE         NOT NULL,
        stk        DECIMAL(12,2) NOT NULL DEFAULT 0 COMMENT '0 for a future',
        opt        VARCHAR(2)   NOT NULL COMMENT 'CE | PE | XX (future)',
        lots       INT          NOT NULL,
        lot        INT          NOT NULL COMMENT 'lot size on the entry day',
        entry_dt   DATE         NOT NULL,
        entry_px   DECIMAL(12,2) NOT NULL,
        entry_fill VARCHAR(6)   NULL COMMENT 'opn | cls | custom - which price the entry used',
        exit_dt    DATE         NULL,
        exit_px    DECIMAL(12,2) NULL,
        KEY ix_ocbt_leg (trade_id)
    ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='legs of oc_bt_trade'");
    // oc_bt_leg made by the first version has no entry_fill column: add it; if that is not allowed, run without it
    if (!has_fill_col()) {
        foreach (["ADD COLUMN entry_fill VARCHAR(6) NULL AFTER entry_px", "ADD COLUMN IF NOT EXISTS entry_fill VARCHAR(6) NULL"] as $alter) {
            try {
                $pdo->exec('ALTER TABLE ' . bt('oc_bt_leg') . ' ' . $alter);
                break;
            } catch (Throwable $e) {
                $GLOBALS['fill_col_error'] = $e->getMessage();
            }
        }
        has_fill_col(true);
    }
}

// ------------------------------------------------------------------ market data
function fo(): string
{
    return oc_table('tblfo');
}

/** Trading dates for the date picker. tblfodates is used only when it covers the same span as tblfo
 *  (same first and last day); otherwise the dates are read from tblfo itself, cached until tblfo gets a newer day. */
function trading_dates(): array
{
    $span = oc_q('SELECT MIN(dt) AS lo, MAX(dt) AS hi FROM ' . fo());
    $lo = substr((string)($span[0]['lo'] ?? ''), 0, 10);
    $hi = substr((string)($span[0]['hi'] ?? ''), 0, 10);
    $t = oc_table('tblfodates', false);
    if ($t) {
        $dates = array_map(static fn($r) => substr((string)$r['dt'], 0, 10),
            oc_q("SELECT DISTINCT dt FROM $t WHERE dt IS NOT NULL ORDER BY dt"));
        if (count($dates) >= 2 && $dates[0] <= $lo && end($dates) >= $hi) {
            return $dates;
        }
    }
    $dir = rtrim(sys_get_temp_dir(), '/\\') . DIRECTORY_SEPARATOR . 'oc_cache';
    $file = $dir . DIRECTORY_SEPARATOR . 'dates_' . md5(fo() . $lo . $hi) . '.json';
    if (is_file($file)) {
        $j = json_decode((string)file_get_contents($file), true);
        if (is_array($j) && $j) return $j;
    }
    $dates = array_map(static fn($r) => substr((string)$r['dt'], 0, 10), oc_q('SELECT DISTINCT dt FROM ' . fo() . ' ORDER BY dt'));
    if (!is_dir($dir)) @mkdir($dir, 0777, true);
    @file_put_contents($file, json_encode($dates));
    return $dates;
}

/** Price of one contract on a day: [price, as_of_date, flag]  flag: '' | 'stale' | 'expired' | 'none' */
function price_on(string $sym, string $expdt, float $stk, string $opt, string $dt, string $since = '0000-00-00', string $col = ''): array
{
    $b = in_array($col, ['opn', 'cls', 'lst'], true) ? $col : basis();
    $useDt = $dt > $expdt ? $expdt : $dt;
    $flag = $dt > $expdt ? 'expired' : '';
    $strike = strtoupper($opt) === 'XX' ? '' : ' AND stk = :stk';
    $p = [':sym' => $sym, ':exp' => $expdt, ':dt' => $useDt];
    if ($strike) $p[':stk'] = $stk;
    $row = oc_q('SELECT dt, ' . $b . ' AS px, cls, cash FROM ' . fo() . " WHERE dt = :dt AND sym = :sym AND expdt = :exp$strike AND "
        . opt_sql($opt) . ' LIMIT 1', $p);
    if (!$row || $row[0]['px'] === null) {
        $p[':since'] = $since;
        $row = oc_q('SELECT dt, ' . $b . ' AS px, cls, cash FROM ' . fo() . " WHERE dt <= :dt AND dt >= :since AND sym = :sym AND expdt = :exp$strike AND "
            . opt_sql($opt) . ' ORDER BY dt DESC LIMIT 1', $p);
        if (!$row) {
            return [null, null, 'none'];
        }
        if ($flag === '') $flag = 'stale';
    }
    $px = $row[0]['px'] !== null ? (float)$row[0]['px'] : (float)$row[0]['cls'];
    return [$px, substr((string)$row[0]['dt'], 0, 10), $flag];
}

function lot_on(string $sym, string $expdt, string $dt): int
{
    $v = oc_q1('SELECT MAX(lot) FROM ' . fo() . ' WHERE dt = ? AND sym = ? AND expdt = ?', [$dt, $sym, $expdt]);
    return (int)($v ?: 0);
}

/** Every expiry of a symbol in tblfo with its first / last day, number of days and whether it has a future (monthly).
 *  One pass over the symbol's rows, so the answer is cached in the temp folder until tblfo gets a newer day. */
function sym_expiries(string $sym, bool $fresh = false): array
{
    $latest = (string)oc_q1('SELECT MAX(dt) FROM ' . fo());
    $dir = rtrim(sys_get_temp_dir(), '/\\') . DIRECTORY_SEPARATOR . 'oc_cache';
    $file = $dir . DIRECTORY_SEPARATOR . 'exp_' . preg_replace('/[^A-Z0-9_-]/', '_', $sym) . '_' . md5(fo() . $latest) . '.json';
    if (!$fresh && is_file($file)) {
        $j = json_decode((string)file_get_contents($file), true);
        if (is_array($j)) return $j;
    }
    $rows = oc_q('SELECT expdt, MIN(dt) AS first, MAX(dt) AS last, COUNT(DISTINCT dt) AS days,
                         MAX(CASE WHEN UPPER(opt) IN (\'XX\',\'FUT\') THEN 1 ELSE 0 END) AS fut,
                         MAX(CASE WHEN UPPER(opt) IN ' . CE_SET . ' THEN 1 ELSE 0 END) AS opt
                  FROM ' . fo() . ' WHERE sym = ? GROUP BY expdt ORDER BY expdt', [$sym]);
    $out = [];
    foreach ($rows as $r) {
        if (!(int)$r['opt']) continue;                         // futures-only expiry
        $out[] = ['expdt' => substr((string)$r['expdt'], 0, 10), 'first' => substr((string)$r['first'], 0, 10),
            'last' => substr((string)$r['last'], 0, 10), 'days' => (int)$r['days'], 'monthly' => (bool)(int)$r['fut'],
            'live' => substr((string)$r['expdt'], 0, 10) > substr($latest, 0, 10)];
    }
    if (!is_dir($dir)) @mkdir($dir, 0777, true);
    @file_put_contents($file, json_encode($out));
    return $out;
}

// ------------------------------------------------------------------ trades with P&L
function leg_value(array $L, string $sym, string $dt): array
{
    $sign = $L['side'] === 'buy' ? 1 : -1;
    $qty = (int)$L['lots'] * (int)$L['lot'];
    $entry = (float)$L['entry_px'];
    $out = ['id' => (int)$L['id'], 'side' => $L['side'], 'expdt' => substr((string)$L['expdt'], 0, 10), 'stk' => (float)$L['stk'],
        'opt' => $L['opt'], 'lots' => (int)$L['lots'], 'lot' => (int)$L['lot'], 'qty' => $qty,
        'entry_dt' => substr((string)$L['entry_dt'], 0, 10), 'entry_px' => $entry, 'entry_fill' => $L['entry_fill'] ?? null,
        'exit_dt' => $L['exit_dt'] ? substr((string)$L['exit_dt'], 0, 10) : null,
        'exit_px' => $L['exit_px'] !== null ? (float)$L['exit_px'] : null];
    if ($out['entry_dt'] > $dt) {                               // entered after the day being viewed
        $out += ['status' => 'later', 'px' => null, 'pnl' => 0.0, 'flag' => ''];
        return $out;
    }
    if ($out['exit_dt'] !== null && $out['exit_dt'] <= $dt) {    // closed on or before the day being viewed
        $out += ['status' => 'closed', 'px' => $out['exit_px'], 'pnl' => round($sign * ($out['exit_px'] - $entry) * $qty, 2), 'flag' => ''];
        return $out;
    }
    [$px, $asOf, $flag] = price_on($sym, $out['expdt'], $out['stk'], $out['opt'], $dt, $out['entry_dt']);
    $out['status'] = $flag === 'expired' ? 'expired' : 'open';
    $out['px'] = $px;
    $out['px_dt'] = $asOf;
    $out['flag'] = $flag;
    $out['pnl'] = $px === null ? 0.0 : round($sign * ($px - $entry) * $qty, 2);
    return $out;
}

function trades_on(string $dt, string $sym = ''): array
{
    ensure_schema();
    $where = $sym !== '' ? 'WHERE t.sym = :sym' : '';
    $trades = oc_q('SELECT * FROM ' . bt('oc_bt_trade') . " t $where ORDER BY t.entry_dt DESC, t.id DESC", $sym !== '' ? [':sym' => $sym] : [], false);
    if (!$trades) return [];
    $ids = array_map(static fn($t) => (int)$t['id'], $trades);
    $legs = oc_q('SELECT * FROM ' . bt('oc_bt_leg') . ' WHERE trade_id IN (' . implode(',', $ids) . ') ORDER BY id', [], false);
    $by = [];
    foreach ($legs as $L) $by[(int)$L['trade_id']][] = $L;
    $out = [];
    foreach ($trades as $t) {
        $tid = (int)$t['id'];
        $lv = array_map(static fn($L) => leg_value($L, $t['sym'], $dt), $by[$tid] ?? []);
        $active = array_filter($lv, static fn($x) => $x['status'] !== 'later');
        $open = array_filter($lv, static fn($x) => $x['status'] === 'open');
        $realised = array_sum(array_map(static fn($x) => $x['status'] === 'closed' ? $x['pnl'] : 0, $lv));
        $unreal = array_sum(array_map(static fn($x) => in_array($x['status'], ['open', 'expired'], true) ? $x['pnl'] : 0, $lv));
        $entryVal = array_sum(array_map(static fn($x) => ($x['side'] === 'buy' ? -1 : 1) * $x['entry_px'] * $x['qty'], $active));
        $state = substr((string)$t['entry_dt'], 0, 10) > $dt ? 'later' : (!$active ? 'later' : ($open ? 'open'
            : (array_filter($lv, static fn($x) => $x['status'] === 'expired') ? 'expired' : 'closed')));
        $out[] = ['id' => $tid, 'name' => $t['name'], 'sym' => $t['sym'], 'entry_dt' => substr((string)$t['entry_dt'], 0, 10),
            'note' => $t['note'], 'state' => $state, 'legs' => $lv,
            'days' => (int)round((strtotime($dt) - strtotime((string)$t['entry_dt'])) / 86400),
            'entry_value' => round($entryVal, 2), 'realised' => round($realised, 2), 'unrealised' => round($unreal, 2),
            'pnl' => round($realised + $unreal, 2)];
    }
    return $out;
}

// ------------------------------------------------------------------ router
try {
    $a = (string)($_GET['a'] ?? '');
    $method = $_SERVER['REQUEST_METHOD'] ?? 'GET';

    if ($a === 'meta') {
        $dates = trading_dates();
        out(['dates' => $dates, 'fo_table' => fo(), 'trade_db' => oc_main_db(),
            'basis' => basis(), 'latest' => end($dates) ?: null]);
    }

    if ($a === 'symbols') {
        $dt = want_date($_GET['dt'] ?? '');
        $syms = array_map(static fn($r) => (string)$r['sym'], oc_q('SELECT DISTINCT sym FROM ' . fo()
            . ' WHERE dt = ? AND UPPER(opt) IN ' . CE_SET . ' ORDER BY sym', [$dt]));
        $pin = ['NIFTY', 'BANKNIFTY', 'FINNIFTY', 'MIDCPNIFTY', 'NIFTYNXT50'];
        usort($syms, static function ($x, $y) use ($pin) {
            $px = array_search($x, $pin, true);
            $py = array_search($y, $pin, true);
            $px = $px === false ? 99 : $px;
            $py = $py === false ? 99 : $py;
            return $px === $py ? strcmp($x, $y) : $px <=> $py;
        });
        out($syms);
    }

    if ($a === 'chain') {
        $dt = want_date($_GET['dt'] ?? '');
        $sym = strtoupper(trim((string)($_GET['sym'] ?? '')));
        if ($sym === '') fail('sym missing');
        $b = basis();
        $rows = oc_q("SELECT expdt, stk, UPPER(opt) AS opt, lot, opn, hgh, low, cls, lst, oi, chg_oi, tvol, cash
                      FROM " . fo() . ' WHERE dt = ? AND sym = ? ORDER BY expdt, stk', [$dt, $sym]);
        if (!$rows) fail("no F&O data for $sym on $dt", 404);
        $spot = null;
        $fut = [];
        $exp = [];
        foreach ($rows as $r) {
            $e = substr((string)$r['expdt'], 0, 10);
            if ($r['cash'] !== null && (float)$r['cash'] > 0) $spot = (float)$r['cash'];
            $o = in_array($r['opt'], ['CE', 'C', 'CALL'], true) ? 'ce' : (in_array($r['opt'], ['PE', 'P', 'PUT'], true) ? 'pe' : 'fut');
            $num = static fn($v) => $v === null ? null : (float)$v;
            $cell = ['px' => $num($r[$b]) ?? $num($r['cls']), 'cls' => $num($r['cls']), 'lst' => $num($r['lst']), 'opn' => $num($r['opn']),
                'hgh' => $num($r['hgh']), 'low' => $num($r['low']), 'oi' => $num($r['oi']), 'chg_oi' => $num($r['chg_oi']), 'vol' => $num($r['tvol'])];
            if ($o === 'fut') {
                $fut[] = ['expdt' => $e, 'lot' => (int)$r['lot']] + $cell;
                continue;
            }
            if (!isset($exp[$e])) $exp[$e] = ['expdt' => $e, 'lot' => (int)$r['lot'], 'rows' => []];
            $k = (string)(float)$r['stk'];
            if (!isset($exp[$e]['rows'][$k])) $exp[$e]['rows'][$k] = ['stk' => (float)$r['stk'], 'ce' => null, 'pe' => null];
            $exp[$e]['rows'][$k][$o] = $cell;
        }
        // spot: the tblcm (cash bhavcopy) close if it has the day, else the F&O underlying price
        $foSpot = $spot;
        $cm = oc_cash($sym, $dt, $dt)[$dt] ?? null;
        if ($cm !== null) $spot = $cm['cls'];
        $spotInfo = ['spot_src' => $cm !== null ? $cm['src'] : ($foSpot !== null ? 'fo' : null), 'spot_ss' => $cm['ss'] ?? null,
            'spot_open' => $cm['opn'] ?? null,
            'fo_spot' => $foSpot, 'cm_table' => oc_spot_table($sym) !== null,
            'spot_table' => in_array($sym, OC_INDEX, true) ? 'tblyahoo' : 'tblcm'];
        $list = [];
        foreach ($exp as $e => $x) {
            $x['rows'] = array_values($x['rows']);
            $x['dte'] = (int)round((strtotime($e) - strtotime($dt)) / 86400);
            $atm = null;
            if ($spot !== null) {
                foreach ($x['rows'] as $r) {
                    if ($atm === null || abs($r['stk'] - $spot) < abs($atm - $spot)) $atm = $r['stk'];
                }
            }
            $x['atm'] = $atm;
            $x['ce_oi'] = array_sum(array_map(static fn($r) => $r['ce']['oi'] ?? 0, $x['rows']));
            $x['pe_oi'] = array_sum(array_map(static fn($r) => $r['pe']['oi'] ?? 0, $x['rows']));
            $list[] = $x;
        }
        out(['sym' => $sym, 'dt' => $dt, 'spot' => $spot] + $spotInfo + ['basis' => $b, 'futures' => $fut, 'expiries' => $list]);
    }

    if ($a === 'trades') {
        $dt = want_date($_GET['dt'] ?? '');
        out(trades_on($dt, strtoupper(trim((string)($_GET['sym'] ?? '')))));
    }

    if ($a === 'path') {
        ensure_schema();
        $tid = (int)($_GET['trade'] ?? 0);
        $to = want_date($_GET['to'] ?? '', 'to');
        $t = oc_q('SELECT * FROM ' . bt('oc_bt_trade') . ' WHERE id = ?', [$tid], false);
        if (!$t) fail('trade not found', 404);
        $t = $t[0];
        $legs = oc_q('SELECT * FROM ' . bt('oc_bt_leg') . ' WHERE trade_id = ?', [$tid], false);
        $from = substr((string)$t['entry_dt'], 0, 10);
        $days = array_values(array_filter(trading_dates(), static fn($d) => $d >= $from && $d <= $to));
        $b = basis();
        // one range read per leg, then walk the days (carry the last price forward; settle at expiry)
        $series = [];
        foreach ($legs as $L) {
            $exp = substr((string)$L['expdt'], 0, 10);
            $strike = strtoupper((string)$L['opt']) === 'XX' ? '' : ' AND stk = :stk';
            $p = [':sym' => $t['sym'], ':exp' => $exp, ':a' => substr((string)$L['entry_dt'], 0, 10), ':b' => min($to, $exp)];
            if ($strike) $p[':stk'] = (float)$L['stk'];
            $px = [];
            foreach (oc_q("SELECT dt, $b AS px, cls FROM " . fo() . " WHERE dt BETWEEN :a AND :b AND sym = :sym AND expdt = :exp$strike AND "
                . opt_sql((string)$L['opt']), $p) as $r) {
                $px[substr((string)$r['dt'], 0, 10)] = $r['px'] !== null ? (float)$r['px'] : (float)$r['cls'];
            }
            $series[] = [$L, $px];
        }
        $outRows = [];
        $last = [];
        foreach ($days as $d) {
            $tot = 0.0;
            $legPx = [];
            foreach ($series as $i => [$L, $px]) {
                $ed = substr((string)$L['entry_dt'], 0, 10);
                if ($ed > $d) { $legPx[] = null; continue; }
                $sign = $L['side'] === 'buy' ? 1 : -1;
                $qty = (int)$L['lots'] * (int)$L['lot'];
                if ($L['exit_dt'] && substr((string)$L['exit_dt'], 0, 10) <= $d) {
                    $v = (float)$L['exit_px'];
                } else {
                    if (isset($px[$d])) $last[$i] = $px[$d];
                    $v = $last[$i] ?? (float)$L['entry_px'];
                }
                $legPx[] = $v;
                $tot += $sign * ($v - (float)$L['entry_px']) * $qty;
            }
            $outRows[] = ['dt' => $d, 'pnl' => round($tot, 2), 'px' => $legPx];
        }
        out(['trade' => $tid, 'rows' => $outRows]);
    }

    // ---------------------------------------------------------------- strategy test: sell at the open, buy back at the close
    // GET ?a=expiries&sym=NIFTY        every expiry of the symbol in the data: first / last day traded, days, monthly (has a future)
    if ($a === 'expiries') {
        $sym = strtoupper(trim((string)($_GET['sym'] ?? '')));
        if ($sym === '') fail('sym missing');
        out(sym_expiries($sym, ($_GET['fresh'] ?? '') === '1'));
    }

    // GET ?a=strat&sym=NIFTY&exps=2026-11-25,2026-12-30&offsets=5&atm=parity|prev|close&lots=1&cost=0&mindte=0[&basis=lst]
    // every day each chosen expiry traded: sell CE at ATM+k and PE at ATM-k at the open, buy back at the close
    if ($a === 'strat') {
        $sym = strtoupper(trim((string)($_GET['sym'] ?? '')));
        if ($sym === '') fail('sym missing');
        $want = array_values(array_unique(array_filter(array_map('trim', explode(',', (string)($_GET['exps'] ?? ''))),
            static fn($e) => (bool)preg_match('/^\d{4}-\d{2}-\d{2}$/', $e))));
        if (!$want) fail('choose at least one expiry');
        sort($want);
        $info = [];
        foreach (sym_expiries($sym) as $e) $info[$e['expdt']] = $e;
        $missing = array_values(array_diff($want, array_keys($info)));
        if ($missing) fail("$sym has no options expiring " . implode(', ', $missing));
        $maxOff = max(0, min(15, (int)($_GET['offsets'] ?? 5)));
        $atmMode = in_array($_GET['atm'] ?? '', ['parity', 'prev', 'close'], true) ? $_GET['atm'] : 'parity';
        $lots = max(1, (int)($_GET['lots'] ?? 1));
        $cost = max(0.0, (float)($_GET['cost'] ?? 0));          // rupees per leg, round trip
        $minDte = max(0, (int)($_GET['mindte'] ?? 0));
        $exitCol = basis();                                    // cls (close) or lst (LTP)
        $from = min(array_map(static fn($e) => $info[$e]['first'], $want));
        $to = max(array_map(static fn($e) => $info[$e]['last'], $want));
        $all = trading_dates();
        $i0 = array_search($from, $all, true);
        $prevDay = ($i0 !== false && $i0 > 0) ? $all[$i0 - 1] : $from;
        $prevOf = [];
        foreach ($all as $i => $d) $prevOf[$d] = $i > 0 ? $all[$i - 1] : null;
        $dte = static fn(string $e, string $d) => (int)round((strtotime($e) - strtotime($d)) / 86400);

        // 1. the days each chosen expiry traded
        $in = implode(',', array_fill(0, count($want), '?'));
        $pairs = [];
        foreach (oc_q('SELECT dt, expdt FROM ' . fo() . " WHERE sym = ? AND dt BETWEEN ? AND ? AND expdt IN ($in) AND UPPER(opt) IN " . CE_SET
            . ' GROUP BY dt, expdt ORDER BY dt, expdt', array_merge([$sym, $from, $to], $want)) as $r) {
            $d = substr((string)$r['dt'], 0, 10);
            $e = substr((string)$r['expdt'], 0, 10);
            if ($dte($e, $d) >= $minDte) $pairs[] = [$d, $e];
        }
        if (count($pairs) > 4000) fail('that is ' . count($pairs) . ' expiry-days - choose fewer expiries (at most 4000 per run)');

        // 2. their chains, and the spot of every day (for the previous close)
        $rows = [];
        foreach (array_chunk($pairs, 150) as $chunk) {
            $q = implode(',', array_fill(0, count($chunk), '(?,?)'));
            $args = [$sym, $chunk[0][0], end($chunk)[0]];
            foreach ($chunk as [$d, $e]) { $args[] = $d; $args[] = $e; }
            foreach (oc_q("SELECT dt, expdt, stk, UPPER(opt) AS opt, lot, opn, cls, lst, cash FROM " . fo()
                . " WHERE sym = ? AND dt BETWEEN ? AND ? AND (dt, expdt) IN ($q) AND (UPPER(opt) IN " . CE_SET . ' OR UPPER(opt) IN ' . PE_SET . ')',
                $args) as $r) {
                $key = substr((string)$r['dt'], 0, 10) . '|' . substr((string)$r['expdt'], 0, 10);
                $o = in_array($r['opt'], ['CE', 'C', 'CALL'], true) ? 'ce' : 'pe';
                $rows[$key]['lot'] = (int)$r['lot'];
                if ($r['cash'] !== null && (float)$r['cash'] > 0) $rows[$key]['spot'] = (float)$r['cash'];
                $rows[$key]['k'][(string)(float)$r['stk']][$o] = ['opn' => (float)$r['opn'], 'ex' => $r[$exitCol] !== null ? (float)$r[$exitCol] : (float)$r['cls']];
            }
        }
        $spotOf = [];
        foreach (oc_q('SELECT dt, MAX(cash) AS cash FROM ' . fo() . ' WHERE sym = ? AND dt BETWEEN ? AND ? GROUP BY dt', [$sym, $prevDay, $to]) as $r) {
            $spotOf[substr((string)$r['dt'], 0, 10)] = $r['cash'] !== null ? (float)$r['cash'] : null;
        }
        foreach (oc_cash($sym, $prevDay, $to) as $cd => $cx) $spotOf[$cd] = $cx['cls'];   // tblcm close first

        // 3. each expiry-day: ATM at the open, sell CE at ATM+k and PE at ATM-k at the open, buy back at the close
        $out = [];
        $skipped = [];
        foreach ($pairs as [$d, $e]) {
            $key = "$d|$e";
            if (empty($rows[$key]['k'])) { $skipped[] = [$d, $e, 'no chain']; continue; }
            $chain = $rows[$key]['k'];
            $stks = array_map('floatval', array_keys($chain));
            sort($stks);
            $prevSpot = $prevOf[$d] !== null ? ($spotOf[$prevOf[$d]] ?? null) : null;
            $spot = $spotOf[$d] ?? ($rows[$key]['spot'] ?? null);
            $atm = null;
            $how = $atmMode;
            if ($atmMode === 'parity') {                           // strike where call and put opened closest to each other
                $best = null;
                foreach ($stks as $k) {
                    if ($prevSpot && abs($k - $prevSpot) > 0.05 * $prevSpot) continue;   // only strikes near the market
                    $c = $chain[(string)$k]['ce']['opn'] ?? 0;
                    $p = $chain[(string)$k]['pe']['opn'] ?? 0;
                    if ($c > 0 && $p > 0 && ($best === null || abs($c - $p) < $best)) { $best = abs($c - $p); $atm = $k; }
                }
                if ($atm === null) $how = 'prev';
            }
            if ($atm === null) {
                $ref = $how === 'close' ? $spot : ($prevSpot ?? $spot);
                if ($ref === null) { $skipped[] = [$d, $e, 'no spot price']; continue; }
                foreach ($stks as $k) if ($atm === null || abs($k - $ref) < abs($atm - $ref)) $atm = $k;
            }
            $ai = array_search($atm, $stks, true);
            $lot = $rows[$key]['lot'] ?: 1;
            $qty = $lot * $lots;
            $offs = [];
            for ($o = 0; $o <= $maxOff; $o++) {
                $leg = static function (?float $k, string $side) use ($chain, $qty, $cost) {
                    if ($k === null) return null;
                    $x = $chain[(string)$k][$side] ?? null;
                    if (!$x || !($x['opn'] > 0) || $x['ex'] === null) return ['stk' => $k, 'opn' => $x['opn'] ?? null, 'ex' => $x['ex'] ?? null, 'pnl' => null];
                    return ['stk' => $k, 'opn' => $x['opn'], 'ex' => $x['ex'], 'pnl' => round(($x['opn'] - $x['ex']) * $qty - $cost, 2)];
                };
                $offs[] = ['ce' => $leg($stks[$ai + $o] ?? null, 'ce'), 'pe' => $leg($stks[$ai - $o] ?? null, 'pe')];
            }
            $out[] = ['dt' => $d, 'expdt' => $e, 'dte' => $dte($e, $d), 'spot' => $spot, 'prev_spot' => $prevSpot,
                'atm' => $atm, 'atm_by' => $how, 'lot' => $lot, 'qty' => $qty, 'offsets' => $offs];
        }
        usort($out, static fn($x, $y) => [$x['dt'], $x['expdt']] <=> [$y['dt'], $y['expdt']]);
        out(['sym' => $sym, 'exps' => $want, 'expiry_info' => array_map(static fn($e) => $info[$e], $want), 'atm' => $atmMode,
            'lots' => $lots, 'cost' => $cost, 'mindte' => $minDte, 'exit' => $exitCol, 'max_offset' => $maxOff,
            'from' => $from, 'to' => $to, 'days' => $out, 'skipped' => $skipped]);
    }

    // ---------------------------------------------------------------- writes
    if ($method !== 'POST') fail("unknown action '$a'", 404);
    ensure_schema();
    $in = body();
    $main = oc_pdo(false);

    if ($a === 'place') {
        $dt = want_date($in['dt'] ?? '');
        $sym = strtoupper(trim((string)($in['sym'] ?? '')));
        $legs = is_array($in['legs'] ?? null) ? $in['legs'] : [];
        if ($sym === '' || !$legs) fail('sym and at least one leg are needed');
        $clean = [];
        foreach ($legs as $i => $L) {
            $n = $i + 1;
            $side = strtolower((string)($L['side'] ?? ''));
            $opt = strtoupper((string)($L['opt'] ?? ''));
            $exp = want_date($L['expdt'] ?? '', "leg $n expiry");
            $lots = (int)($L['lots'] ?? 0);
            if (!in_array($side, ['buy', 'sell'], true)) fail("leg $n: side must be buy or sell");
            if (!in_array($opt, ['CE', 'PE', 'XX'], true)) fail("leg $n: opt must be CE, PE or XX");
            if ($lots <= 0) fail("leg $n: lots must be 1 or more");
            if ($exp < $dt) fail("leg $n: expiry $exp is before the entry day $dt");
            $stk = $opt === 'XX' ? 0.0 : (float)($L['stk'] ?? 0);
            $fill = in_array($L['fill'] ?? '', ['opn', 'cls', 'custom'], true) ? $L['fill'] : 'cls';
            [$px, $asOf, $flag] = price_on($sym, $exp, $stk, $opt, $dt, '0000-00-00', $fill === 'opn' ? 'opn' : '');
            if ($fill === 'opn' && !($px > 0)) {                  // no trade at the open: the close
                [$px, $asOf, $flag] = price_on($sym, $exp, $stk, $opt, $dt);
            }
            if ($px === null) fail("leg $n: no price for $sym $exp " . ($opt === 'XX' ? 'FUT' : "$stk $opt") . " on $dt");
            $given = isset($L['px']) && $L['px'] !== '' && $L['px'] !== null ? (float)$L['px'] : $px;
            if ($given <= 0) fail("leg $n: price must be > 0");
            $lot = lot_on($sym, $exp, $dt) ?: 1;
            $clean[] = [$side, $exp, $stk, $opt, $lots, $lot, $dt, $given, $fill];
        }
        $main->beginTransaction();
        $tid = (int)($in['trade_id'] ?? 0);
        if ($tid > 0) {                                           // add legs to an existing trade (e.g. a roll)
            $t = oc_q('SELECT id, sym FROM ' . bt('oc_bt_trade') . ' WHERE id = ?', [$tid], false);
            if (!$t || $t[0]['sym'] !== $sym) { $main->rollBack(); fail('that trade is not a ' . $sym . ' trade'); }
        } else {
            $name = trim((string)($in['name'] ?? '')) ?: ($sym . ' ' . $dt);
            $st = $main->prepare('INSERT INTO ' . bt('oc_bt_trade') . ' (name, sym, entry_dt, note) VALUES (?,?,?,?)');
            $st->execute([mb_substr($name, 0, 60), $sym, $dt, mb_substr((string)($in['note'] ?? ''), 0, 300) ?: null]);
            $tid = (int)$main->lastInsertId();
        }
        if (has_fill_col()) {
            $st = $main->prepare('INSERT INTO ' . bt('oc_bt_leg') . ' (trade_id, side, expdt, stk, opt, lots, lot, entry_dt, entry_px, entry_fill) VALUES (?,?,?,?,?,?,?,?,?,?)');
            foreach ($clean as $c) $st->execute(array_merge([$tid], $c));
        } else {                                                  // could not add the column: everything works, the O / C tag is not kept
            $st = $main->prepare('INSERT INTO ' . bt('oc_bt_leg') . ' (trade_id, side, expdt, stk, opt, lots, lot, entry_dt, entry_px) VALUES (?,?,?,?,?,?,?,?,?)');
            foreach ($clean as $c) $st->execute(array_merge([$tid], array_slice($c, 0, 8)));
        }
        $main->commit();
        out(['trade_id' => $tid, 'legs' => count($clean), 'fill_saved' => has_fill_col(),
            'fill_note' => has_fill_col() ? null : 'could not add column entry_fill to oc_bt_leg (' . ($GLOBALS['fill_col_error'] ?? 'no ALTER right') . ')']);
    }

    if ($a === 'close_leg' || $a === 'close_trade') {
        $dt = want_date($in['dt'] ?? '');
        $sql = 'SELECT l.*, t.sym FROM ' . bt('oc_bt_leg') . ' l JOIN ' . bt('oc_bt_trade') . ' t ON t.id = l.trade_id WHERE l.exit_dt IS NULL AND '
            . ($a === 'close_leg' ? 'l.id = ?' : 'l.trade_id = ?');
        $legs = oc_q($sql, [(int)($in[$a === 'close_leg' ? 'leg_id' : 'trade_id'] ?? 0)], false);
        if (!$legs) fail('nothing open to close');
        $done = 0;
        $skipped = [];
        $st = $main->prepare('UPDATE ' . bt('oc_bt_leg') . ' SET exit_dt = ?, exit_px = ? WHERE id = ?');
        foreach ($legs as $L) {
            if (substr((string)$L['entry_dt'], 0, 10) > $dt) { $skipped[] = (int)$L['id']; continue; }
            [$px, $asOf, $flag] = price_on($L['sym'], substr((string)$L['expdt'], 0, 10), (float)$L['stk'], (string)$L['opt'], $dt,
                substr((string)$L['entry_dt'], 0, 10));
            if ($px === null) { $skipped[] = (int)$L['id']; continue; }
            $exitDt = $flag === 'expired' ? substr((string)$L['expdt'], 0, 10) : $dt;   // an expired leg settles on its expiry day
            $st->execute([$exitDt, $px, (int)$L['id']]);
            $done++;
        }
        out(['closed' => $done, 'skipped' => $skipped]);
    }

    if ($a === 'reopen_leg') {
        $main->prepare('UPDATE ' . bt('oc_bt_leg') . ' SET exit_dt = NULL, exit_px = NULL WHERE id = ?')->execute([(int)($in['leg_id'] ?? 0)]);
        out(['reopened' => true]);
    }

    if ($a === 'delete_leg') {
        $id = (int)($in['leg_id'] ?? 0);
        $tid = (int)oc_q1('SELECT trade_id FROM ' . bt('oc_bt_leg') . ' WHERE id = ?', [$id], false);
        $main->prepare('DELETE FROM ' . bt('oc_bt_leg') . ' WHERE id = ?')->execute([$id]);
        if ($tid && !(int)oc_q1('SELECT COUNT(*) FROM ' . bt('oc_bt_leg') . ' WHERE trade_id = ?', [$tid], false)) {
            $main->prepare('DELETE FROM ' . bt('oc_bt_trade') . ' WHERE id = ?')->execute([$tid]);
        }
        out(['deleted' => true]);
    }

    if ($a === 'delete_trade') {
        $tid = (int)($in['trade_id'] ?? 0);
        $main->prepare('DELETE FROM ' . bt('oc_bt_leg') . ' WHERE trade_id = ?')->execute([$tid]);
        $main->prepare('DELETE FROM ' . bt('oc_bt_trade') . ' WHERE id = ?')->execute([$tid]);
        out(['deleted' => true]);
    }

    if ($a === 'rename') {
        $main->prepare('UPDATE ' . bt('oc_bt_trade') . ' SET name = ?, note = ? WHERE id = ?')
            ->execute([mb_substr(trim((string)($in['name'] ?? '')) ?: 'trade', 0, 60), mb_substr((string)($in['note'] ?? ''), 0, 300) ?: null,
                (int)($in['trade_id'] ?? 0)]);
        out(['renamed' => true]);
    }

    fail("unknown action '$a'", 404);
} catch (OcDbError $e) {
    fail($e->getMessage(), 500);
} catch (Throwable $e) {
    fail(get_class($e) . ': ' . $e->getMessage(), 500);
}
