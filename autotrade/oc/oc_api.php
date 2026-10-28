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
        exit_dt    DATE         NULL,
        exit_px    DECIMAL(12,2) NULL,
        KEY ix_ocbt_leg (trade_id)
    ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='legs of oc_bt_trade'");
}

// ------------------------------------------------------------------ market data
function fo(): string
{
    return oc_table('tblfo');
}

function trading_dates(): array
{
    $t = oc_table('tblfodates', false);
    $dates = [];
    if ($t) {
        $dates = oc_q("SELECT DISTINCT dt FROM $t WHERE dt IS NOT NULL ORDER BY dt");
        $dates = array_map(static fn($r) => substr((string)$r['dt'], 0, 10), $dates);
    }
    if (count($dates) < 2) {                                   // tblfodates empty / missing: read tblfo itself
        $dates = array_map(static fn($r) => substr((string)$r['dt'], 0, 10), oc_q('SELECT DISTINCT dt FROM ' . fo() . ' ORDER BY dt'));
    }
    return $dates;
}

/** Price of one contract on a day: [price, as_of_date, flag]  flag: '' | 'stale' | 'expired' | 'none' */
function price_on(string $sym, string $expdt, float $stk, string $opt, string $dt, string $since = '0000-00-00'): array
{
    $b = basis();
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

// ------------------------------------------------------------------ trades with P&L
function leg_value(array $L, string $sym, string $dt): array
{
    $sign = $L['side'] === 'buy' ? 1 : -1;
    $qty = (int)$L['lots'] * (int)$L['lot'];
    $entry = (float)$L['entry_px'];
    $out = ['id' => (int)$L['id'], 'side' => $L['side'], 'expdt' => substr((string)$L['expdt'], 0, 10), 'stk' => (float)$L['stk'],
        'opt' => $L['opt'], 'lots' => (int)$L['lots'], 'lot' => (int)$L['lot'], 'qty' => $qty,
        'entry_dt' => substr((string)$L['entry_dt'], 0, 10), 'entry_px' => $entry,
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
        out(['sym' => $sym, 'dt' => $dt, 'spot' => $spot, 'basis' => $b, 'futures' => $fut, 'expiries' => $list]);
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
            [$px, $asOf, $flag] = price_on($sym, $exp, $stk, $opt, $dt);
            if ($px === null) fail("leg $n: no price for $sym $exp " . ($opt === 'XX' ? 'FUT' : "$stk $opt") . " on $dt");
            $given = isset($L['px']) && $L['px'] !== '' && $L['px'] !== null ? (float)$L['px'] : $px;
            if ($given <= 0) fail("leg $n: price must be > 0");
            $lot = lot_on($sym, $exp, $dt) ?: 1;
            $clean[] = [$side, $exp, $stk, $opt, $lots, $lot, $dt, $given];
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
        $st = $main->prepare('INSERT INTO ' . bt('oc_bt_leg') . ' (trade_id, side, expdt, stk, opt, lots, lot, entry_dt, entry_px) VALUES (?,?,?,?,?,?,?,?,?)');
        foreach ($clean as $c) $st->execute(array_merge([$tid], $c));
        $main->commit();
        out(['trade_id' => $tid, 'legs' => count($clean)]);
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
