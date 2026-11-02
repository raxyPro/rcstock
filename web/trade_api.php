<?php
/**
 * Trade log API (JSON) for trade.php.   GET/POST ?a=<action>
 *   meta | list | get | csv | export | insights | notes
 *   save_trade | delete_trade | save_leg | close_leg | reopen_leg | delete_leg | day_remark | rebuild
 *   fo_syms | expiries | chain | quote | cash_search
 */
declare(strict_types=1);

require __DIR__ . DIRECTORY_SEPARATOR . 'trade_lib.php';

function out($data): void
{
    header('Content-Type: application/json; charset=utf-8');
    header('Cache-Control: no-store');
    echo json_encode(['ok' => true, 'data' => $data], JSON_UNESCAPED_UNICODE | JSON_PARTIAL_OUTPUT_ON_ERROR);
    exit;
}

function fail(string $msg, int $code = 400): void
{
    http_response_code($code);
    header('Content-Type: application/json; charset=utf-8');
    echo json_encode(['ok' => false, 'error' => $msg], JSON_UNESCAPED_UNICODE);
    exit;
}

$IN = $_GET;
if ($_SERVER['REQUEST_METHOD'] === 'POST') {
    $body = json_decode((string)file_get_contents('php://input'), true);
    if (is_array($body)) $IN = array_merge($IN, $body);
}
function arg(string $k, $d = '') { global $IN; $v = $IN[$k] ?? $d; return is_string($v) ? trim($v) : $v; }
function has_arg(string $k): bool { global $IN; return array_key_exists($k, $IN); }
function date_arg(string $k): ?string
{
    $v = (string)arg($k);
    if ($v === '') return null;
    if (!preg_match('/^\d{4}-\d{2}-\d{2}$/', $v)) fail("$k must be a date (YYYY-MM-DD)");
    return $v;
}
function num_arg(string $k): ?float { $v = arg($k, ''); return ($v === '' || $v === null) ? null : (float)str_replace(',', '', (string)$v); }

function trade_row(int $id): array
{
    $r = oc_q('SELECT * FROM ' . tl_t('tbltradelog') . ' WHERE id = ?', [$id], false);
    if (!$r) fail('Trade not found', 404);
    return $r[0];
}

function days_held(?string $a, ?string $b): ?int
{
    if (!$a) return null;
    return (int)round((strtotime($b ?: date('Y-m-d')) - strtotime($a)) / 86400);
}

/** WHERE for the list / insights filters. */
function trade_where(array &$p): string
{
    $w = [];
    if (($s = (string)arg('status')) !== '' && $s !== 'ALL') { $w[] = 't.status = :st'; $p[':st'] = $s; }
    if (($s = (string)arg('strategy')) !== '') { $w[] = 't.strategy = :sg'; $p[':sg'] = $s; }
    if (($s = (string)arg('broker')) !== '') { $w[] = 't.broker = :br'; $p[':br'] = $s; }
    if (($s = (string)arg('tag')) !== '') { $w[] = "CONCAT(',', REPLACE(t.tags, ', ', ','), ',') LIKE :tg"; $p[':tg'] = '%,' . $s . ',%'; }
    if (($s = (string)arg('q')) !== '') {
        $w[] = '(t.name LIKE :q1 OR t.description LIKE :q2 OR t.lesson LIKE :q3 OR t.tags LIKE :q4 OR EXISTS (SELECT 1 FROM '
            . tl_t('tbltradelog_leg') . ' l WHERE l.trade_id = t.id AND l.sym LIKE :q5))';
        foreach ([1, 2, 3, 4, 5] as $i) $p[":q$i"] = "%$s%";
    }
    if ($d = date_arg('start_from')) { $w[] = 't.start_dt >= :sf'; $p[':sf'] = $d; }
    if ($d = date_arg('start_to')) { $w[] = 't.start_dt <= :sto'; $p[':sto'] = $d; }
    if ($d = date_arg('end_from')) { $w[] = 't.end_dt >= :ef'; $p[':ef'] = $d; }
    if ($d = date_arg('end_to')) { $w[] = 't.end_dt <= :eto'; $p[':eto'] = $d; }
    return $w ? 'WHERE ' . implode(' AND ', $w) : '';
}

function list_trades(): array
{
    $p = [];
    $where = trade_where($p);
    $LG = tl_t('tbltradelog_leg'); $DY = tl_t('tbltradelog_day');
    $rows = oc_q("SELECT t.*, (SELECT COUNT(*) FROM $LG l WHERE l.trade_id = t.id) AS legs,
        (SELECT COUNT(*) FROM $LG l WHERE l.trade_id = t.id AND l.exit_dt IS NULL) AS open_legs,
        (SELECT GROUP_CONCAT(DISTINCT l.sym ORDER BY l.sym SEPARATOR ', ') FROM $LG l WHERE l.trade_id = t.id) AS syms,
        (SELECT d.my_remark FROM $DY d WHERE d.trade_id = t.id AND d.my_remark <> '' ORDER BY d.dt DESC LIMIT 1) AS last_note,
        (SELECT d.day_pl FROM $DY d WHERE d.trade_id = t.id AND d.close_pl IS NOT NULL ORDER BY d.dt DESC LIMIT 1) AS day_pl
        FROM " . tl_t('tbltradelog') . " t $where ORDER BY t.status = 'OPEN' DESC, COALESCE(t.end_dt, t.start_dt, DATE(t.created_at)) DESC, t.id DESC", $p, false);
    foreach ($rows as &$r) {
        $r['days'] = days_held($r['start_dt'], $r['end_dt'] ?: ($r['data_dt'] ?: null));
        $r['ret'] = ($r['capital'] && (float)$r['capital'] > 0 && $r['pl'] !== null) ? round((float)$r['pl'] / (float)$r['capital'] * 100, 2) : null;
    }
    return $rows;
}

function summarize(array $rows): array
{
    $closed = array_values(array_filter($rows, static fn($r) => $r['status'] === 'CLOSED'));
    $open = array_values(array_filter($rows, static fn($r) => $r['status'] === 'OPEN'));
    $wins = array_filter($closed, static fn($r) => (float)$r['pl'] > 0);
    $loss = array_filter($closed, static fn($r) => (float)$r['pl'] < 0);
    $sum = static fn($a) => array_sum(array_map(static fn($r) => (float)$r['pl'], $a));
    $gw = $sum($wins); $gl = -$sum($loss);
    $days = array_filter(array_map(static fn($r) => $r['days'] ?? days_held($r['start_dt'], $r['end_dt']), $closed), static fn($v) => $v !== null);
    $gave = array_map(static fn($r) => max(0.0, (float)$r['pl_high'] - (float)$r['pl']), array_filter($closed, static fn($r) => $r['pl_high'] !== null));
    return [
        'trades' => count($rows), 'open' => count($open), 'closed' => count($closed),
        'open_pl' => round($sum($open), 2), 'booked' => round($sum($closed), 2),
        'wins' => count($wins), 'losses' => count($loss),
        'win_rate' => $closed ? round(count($wins) / count($closed) * 100, 1) : null,
        'avg_pl' => $closed ? round($sum($closed) / count($closed), 2) : null,
        'avg_win' => $wins ? round($gw / count($wins), 2) : null,
        'avg_loss' => $loss ? round(-$gl / count($loss), 2) : null,
        'profit_factor' => $gl > 0 ? round($gw / $gl, 2) : null,
        'best' => $closed ? max(array_map(static fn($r) => (float)$r['pl'], $closed)) : null,
        'worst' => $closed ? min(array_map(static fn($r) => (float)$r['pl'], $closed)) : null,
        'avg_days' => $days ? round(array_sum($days) / count($days), 1) : null,
        'avg_gave_back' => $gave ? round(array_sum($gave) / count($gave), 2) : null,
    ];
}

function group_by(array $rows, callable $key): array
{
    $g = [];
    foreach ($rows as $r) {
        $keys = (array)$key($r);
        if (!$keys) $keys = [''];
        foreach ($keys as $k) {
            $k = trim((string)$k);
            if ($k === '') $k = '(none)';
            $g[$k][] = $r;
        }
    }
    $out = [];
    foreach ($g as $k => $rs) $out[] = ['key' => (string)$k] + summarize($rs);
    usort($out, static fn($a, $b) => ($b['booked'] + $b['open_pl']) <=> ($a['booked'] + $a['open_pl']));
    return $out;
}

function leg_from_input(): array
{
    $kind = strtoupper((string)arg('kind'));
    if (!in_array($kind, ['CASH', 'FUT', 'OPT'], true)) fail('Leg type must be Cash, Future or Option');
    $side = strtoupper((string)arg('side'));
    if (!in_array($side, ['B', 'S'], true)) fail('Side must be Buy or Sell');
    $sym = strtoupper((string)arg('sym'));
    if ($sym === '') fail('Symbol is required');
    $entry = date_arg('entry_dt');
    if (!$entry) fail('Entry date is required');
    $px = num_arg('entry_px');
    if ($px === null || $px < 0) fail('Entry price is required');
    $expdt = null; $stk = null; $opt = null; $lot = 1; $lots = null;
    if ($kind === 'CASH') {
        $qty = num_arg('qty');
        if (!$qty || $qty <= 0) fail('Quantity (shares) is required');
        if (!tl_security_id($sym)) fail("$sym is not in the market module's stock list");
    } else {
        $expdt = date_arg('expdt');
        if (!$expdt) fail('Expiry is required');
        if ($kind === 'OPT') {
            $stk = num_arg('stk');
            $opt = strtoupper((string)arg('opt'));
            if (!$stk) fail('Strike is required');
            if (!in_array($opt, ['CE', 'PE'], true)) fail('Option must be CE or PE');
        } else {
            $opt = 'XX';
        }
        $lots = num_arg('lots');
        if (!$lots || $lots <= 0) fail('Number of lots is required');
        $lot = (int)(num_arg('lot') ?: 0);
        if ($lot <= 0) {
            $lot = (int)(oc_q1('SELECT MAX(lot) FROM ' . tl_fo() . ' WHERE sym = ? AND expdt = ? AND dt <= ?', [$sym, $expdt, tl_fo_day($entry) ?? $entry]) ?: 1);
        }
        $qty = $lots * $lot;
    }
    return compact('kind', 'side', 'sym', 'expdt', 'stk', 'opt', 'lot', 'lots', 'qty') + ['entry_dt' => $entry, 'entry_px' => $px,
        'remark' => mb_substr((string)arg('remark'), 0, 500)];
}

/** One instrument's bar on the day, or the next trading day ($dir='next') / the last one before ($dir='prev'). */
function quote(string $kind, string $sym, ?string $expdt, ?float $stk, ?string $opt, string $dt, string $dir): ?array
{
    $cmp = $dir === 'next' ? '>=' : '<=';
    $ord = $dir === 'next' ? 'ASC' : 'DESC';
    if ($kind === 'CASH') {
        $sid = tl_security_id($sym);
        if (!$sid) return null;
        $r = oc_q('SELECT trade_date AS dt, open AS o, high AS h, low AS l, close AS c FROM ' . tl_mkt('price_daily')
            . " WHERE security_id = ? AND trade_date $cmp ? ORDER BY trade_date $ord LIMIT 1", [$sid, $dt]);
        if (!$r) return null;
        $r = $r[0];
        return ['dt' => substr((string)$r['dt'], 0, 10), 'o' => (float)$r['o'], 'h' => (float)$r['h'], 'l' => (float)$r['l'], 'c' => (float)$r['c'], 'lot' => 1, 'u' => (float)$r['c']];
    }
    $o = $kind === 'FUT' ? 'XX' : strtoupper((string)$opt);
    $p = [$sym, $expdt, $dt];
    $sk = '';
    if ($o !== 'XX') { $sk = ' AND stk = ?'; $p[] = $stk; }
    $r = oc_q('SELECT dt, opn, hgh, low, cls, lot, cash FROM ' . tl_fo() . " WHERE sym = ? AND expdt = ? AND dt $cmp ?$sk AND " . tl_opt_sql($o)
        . " ORDER BY dt $ord LIMIT 1", $p);
    if (!$r) return null;
    $r = $r[0];
    $c = (float)$r['cls'];
    return ['dt' => substr((string)$r['dt'], 0, 10), 'o' => (float)($r['opn'] ?: $c), 'h' => (float)($r['hgh'] ?: $c), 'l' => (float)($r['low'] ?: $c),
        'c' => $c, 'lot' => (int)$r['lot'], 'u' => (float)$r['cash']];
}

/** [':k' => v] for a field list. */
function binds(array $f): array
{
    return array_combine(array_map(static fn($k) => ":$k", array_keys($f)), array_values($f));
}

try {
    tl_setup();
    $a = (string)arg('a', 'meta');
    $T = tl_t('tbltradelog'); $LG = tl_t('tbltradelog_leg'); $DY = tl_t('tbltradelog_day');
    $pdo = oc_pdo(false);

    switch ($a) {
    case 'meta':
        $col = static fn($c) => array_map(static fn($r) => $r['v'], oc_q("SELECT DISTINCT $c AS v FROM $T WHERE $c <> '' ORDER BY $c", [], false));
        $tags = [];
        foreach (oc_q("SELECT tags FROM $T WHERE tags <> ''", [], false) as $r) {
            foreach (explode(',', (string)$r['tags']) as $t) if (trim($t) !== '') $tags[trim($t)] = true;
        }
        ksort($tags);
        out(['latest' => tl_latest(), 'fo_latest' => tl_fo_latest(), 'strategies' => $col('strategy'), 'brokers' => $col('broker'),
            'tags' => array_map('strval', array_keys($tags)), 'cash_ok' => tl_mkt('price_daily') !== null && tl_mkt('security') !== null]);

    case 'list':
        $n = tl_refresh_open();
        $rows = list_trades();
        out(['rows' => $rows, 'summary' => summarize($rows), 'refreshed' => $n, 'latest' => tl_latest()]);

    case 'csv':
        tl_refresh_open();
        $rows = list_trades();
        header('Content-Type: text/csv; charset=utf-8');
        header('Content-Disposition: attachment; filename="tradelog_' . date('Ymd') . '.csv"');
        $f = fopen('php://output', 'w');
        fputcsv($f, ['Trade', 'Broker', 'Strategy', 'Tags', 'Status', 'Start', 'End', 'Days', 'Legs', 'Symbols', 'P&L', 'Peak P&L', 'Worst P&L', 'Capital', 'Return %', 'Followed plan', 'Rating', 'Lesson', 'Description']);
        foreach ($rows as $r) {
            fputcsv($f, [$r['name'], $r['broker'], $r['strategy'], $r['tags'], $r['status'], $r['start_dt'], $r['end_dt'], $r['days'], $r['legs'], $r['syms'],
                $r['pl'], $r['pl_high'], $r['pl_low'], $r['capital'], $r['ret'], $r['followed_plan'] === null ? '' : ($r['followed_plan'] ? 'yes' : 'no'), $r['rating'], $r['lesson'], $r['description']]);
        }
        exit;

    case 'export':
        // one click: trades + legs + daily journal for the trades in the current filter, as a zip of 3 CSVs
        // (one combined CSV with three sections if PHP's zip extension is off)
        tl_refresh_open();
        $rows = list_trades();
        $ids = array_map(static fn($r) => (int)$r['id'], $rows);
        $in = $ids ? implode(',', $ids) : '0';
        $names = array_column($rows, 'name', 'id');
        $legs = oc_q("SELECT * FROM $LG WHERE trade_id IN ($in) ORDER BY trade_id, entry_dt, id", [], false);
        $days = oc_q("SELECT * FROM $DY WHERE trade_id IN ($in) ORDER BY trade_id, dt", [], false);
        $yn = static fn($v) => $v === null ? '' : ((int)$v ? 'yes' : 'no');
        $sheets = [
            'trades' => [['Trade ID', 'Trade', 'Broker', 'Strategy', 'Tags', 'Status', 'Start', 'End', 'Days', 'Legs', 'Open legs', 'Symbols',
                'P&L', 'Peak P&L', 'Worst P&L', 'Capital', 'Return %', 'Max loss', 'Target', 'Followed plan', 'Rating', 'Lesson', 'Description', 'Created']],
            'legs' => [['Trade ID', 'Trade', 'Leg ID', 'Leg', 'Type', 'Side', 'Symbol', 'Expiry', 'Strike', 'Option', 'Lots', 'Lot size', 'Qty',
                'Entry date', 'Entry price', 'Exit date', 'Exit price', 'Last date', 'Last price', 'P&L', 'Status', 'Remark']],
            'daily' => [['Trade ID', 'Trade', 'Date', 'Open P&L', 'High P&L', 'Low P&L', 'Close P&L', 'Day P&L', 'Best leg', 'Weakest leg', 'Underlying', 'Auto remark', 'My remark']],
        ];
        foreach ($rows as $r) {
            $sheets['trades'][] = [$r['id'], $r['name'], $r['broker'], $r['strategy'], $r['tags'], $r['status'], $r['start_dt'], $r['end_dt'], $r['days'],
                $r['legs'], $r['open_legs'], $r['syms'], $r['pl'], $r['pl_high'], $r['pl_low'], $r['capital'], $r['ret'], $r['max_loss'], $r['target'],
                $yn($r['followed_plan']), $r['rating'], $r['lesson'], $r['description'], $r['created_at']];
        }
        foreach ($legs as $L) {
            $sheets['legs'][] = [$L['trade_id'], $names[$L['trade_id']] ?? '', $L['id'], substr(tl_leg_label($L), 2), ['CASH' => 'Cash', 'FUT' => 'Future', 'OPT' => 'Option'][$L['kind']],
                $L['side'] === 'B' ? 'Buy' : 'Sell', $L['sym'], $L['expdt'], $L['stk'], $L['kind'] === 'OPT' ? $L['opt'] : '', $L['lots'], $L['lot'], $L['qty'],
                $L['entry_dt'], $L['entry_px'], $L['exit_dt'], $L['exit_px'], $L['last_dt'], $L['last_px'], $L['pl'], $L['exit_dt'] ? 'Closed' : 'Open', $L['remark']];
        }
        foreach ($days as $d) {
            $sheets['daily'][] = [$d['trade_id'], $names[$d['trade_id']] ?? '', $d['dt'], $d['open_pl'], $d['high_pl'], $d['low_pl'], $d['close_pl'], $d['day_pl'],
                $d['best_leg'], $d['worst_leg'], $d['underlying'], $d['auto_remark'], $d['my_remark']];
        }
        $csv = static function (array $data): string {
            $f = fopen('php://temp', 'w+');
            fwrite($f, "\xEF\xBB\xBF");                                     // BOM so Excel shows ₹ and names correctly
            foreach ($data as $row) fputcsv($f, $row);
            rewind($f);
            $s = stream_get_contents($f);
            fclose($f);
            return $s;
        };
        $stamp = date('Ymd_His');
        if (class_exists('ZipArchive')) {
            $tmp = tempnam(sys_get_temp_dir(), 'tlx');
            $z = new ZipArchive();
            $z->open($tmp, ZipArchive::OVERWRITE);
            foreach ($sheets as $n => $data) $z->addFromString("tradelog_{$n}_$stamp.csv", $csv($data));
            $z->close();
            header('Content-Type: application/zip');
            header("Content-Disposition: attachment; filename=\"tradelog_export_$stamp.zip\"");
            header('Content-Length: ' . filesize($tmp));
            readfile($tmp);
            unlink($tmp);
        } else {
            header('Content-Type: text/csv; charset=utf-8');
            header("Content-Disposition: attachment; filename=\"tradelog_export_$stamp.csv\"");
            $out = "\xEF\xBB\xBF";
            foreach ($sheets as $n => $data) $out .= '### ' . strtoupper($n) . "\n" . substr($csv($data), 3) . "\n";
            echo $out;
        }
        exit;

    case 'get':
        $id = (int)arg('id');
        $t = trade_row($id);
        if ($t['status'] === 'OPEN' || arg('force') === '1' || $t['data_dt'] === null) { tl_rebuild($id); $t = trade_row($id); }
        $legs = oc_q("SELECT * FROM $LG WHERE trade_id = ? ORDER BY entry_dt, id", [$id], false);
        foreach ($legs as &$L) {
            $L['label'] = tl_leg_label($L);
            $L['expired'] = !$L['exit_dt'] && $L['kind'] !== 'CASH' && $L['expdt'] && $L['expdt'] < tl_fo_latest();
        }
        unset($L);
        $days = oc_q("SELECT * FROM $DY WHERE trade_id = ? ORDER BY dt", [$id], false);
        $t['days'] = days_held($t['start_dt'], $t['end_dt'] ?: $t['data_dt']);
        out(['trade' => $t, 'legs' => $legs, 'days' => $days, 'latest' => tl_latest()]);

    case 'save_trade':
        $id = (int)arg('id');
        $name = (string)arg('name');
        if ($name === '') fail('Trade name is required');
        $f = [];
        $f['name'] = mb_substr($name, 0, 120);
        foreach (['broker' => 60, 'strategy' => 80] as $k => $n) if (has_arg($k) || !$id) $f[$k] = mb_substr((string)arg($k), 0, $n);
        if (has_arg('description') || !$id) $f['description'] = (string)arg('description');
        if (has_arg('tags') || !$id) $f['tags'] = mb_substr(implode(', ', array_filter(array_map('trim', explode(',', (string)arg('tags'))))), 0, 255);
        if (has_arg('capital') || !$id) $f['capital'] = num_arg('capital');
        if (has_arg('max_loss') || !$id) $f['max_loss'] = num_arg('max_loss') === null ? null : abs(num_arg('max_loss'));
        if (has_arg('target') || !$id) $f['target'] = num_arg('target');
        if (has_arg('lesson')) $f['lesson'] = (string)arg('lesson');
        foreach (['followed_plan', 'rating'] as $k) if (has_arg($k)) { $v = arg($k); $f[$k] = ($v === '' || $v === null) ? null : (int)$v; }
        if (oc_q1("SELECT id FROM $T WHERE name = ? AND id <> ?", [$f['name'], $id], false)) fail("A trade named \"{$f['name']}\" already exists - trade names are unique");
        if ($id) {
            trade_row($id);
            $set = implode(', ', array_map(static fn($k) => "$k = :$k", array_keys($f)));
            $pdo->prepare("UPDATE $T SET $set WHERE id = :id")->execute(binds($f) + [':id' => $id]);
            if (array_key_exists('max_loss', $f) || array_key_exists('target', $f)) tl_rebuild($id);
        } else {
            $pdo->prepare("INSERT INTO $T (" . implode(', ', array_keys($f)) . ') VALUES (' . implode(', ', array_keys(binds($f))) . ')')->execute(binds($f));
            $id = (int)$pdo->lastInsertId();
        }
        out(['id' => $id]);

    case 'delete_trade':
        $id = (int)arg('id');
        trade_row($id);
        $pdo->prepare("DELETE FROM $DY WHERE trade_id = ?")->execute([$id]);
        $pdo->prepare("DELETE FROM $LG WHERE trade_id = ?")->execute([$id]);
        $pdo->prepare("DELETE FROM $T WHERE id = ?")->execute([$id]);
        out(['deleted' => $id]);

    case 'save_leg':
        $tid = (int)arg('trade_id');
        trade_row($tid);
        $L = leg_from_input();
        $lid = (int)arg('id');
        if ($lid) {
            $old = oc_q("SELECT * FROM $LG WHERE id = ? AND trade_id = ?", [$lid, $tid], false);
            if (!$old) fail('Leg not found', 404);
            if ($old[0]['exit_dt'] && $old[0]['exit_dt'] < $L['entry_dt']) fail("Entry date is after this leg's exit date");
            $set = implode(', ', array_map(static fn($k) => "$k = :$k", array_keys($L)));
            $pdo->prepare("UPDATE $LG SET $set WHERE id = :id")->execute(binds($L) + [':id' => $lid]);
        } else {
            $L['trade_id'] = $tid;
            $pdo->prepare("INSERT INTO $LG (" . implode(', ', array_keys($L)) . ') VALUES (' . implode(', ', array_keys(binds($L))) . ')')->execute(binds($L));
            $lid = (int)$pdo->lastInsertId();
        }
        tl_rebuild($tid);
        out(['id' => $lid]);

    case 'close_leg':
        $lid = (int)arg('id');
        $L = oc_q("SELECT * FROM $LG WHERE id = ?", [$lid], false);
        if (!$L) fail('Leg not found', 404);
        $L = $L[0];
        $dt = date_arg('exit_dt');
        $px = num_arg('exit_px');
        if (!$dt || $px === null || $px < 0) fail('Exit date and price are required');
        if ($dt < $L['entry_dt']) fail('Exit date is before the entry date (' . $L['entry_dt'] . ')');
        $remark = trim((string)arg('remark'));
        $new = $remark === '' ? (string)$L['remark'] : trim($L['remark'] . ($L['remark'] !== '' ? ' | ' : '') . 'exit: ' . $remark);
        $pdo->prepare("UPDATE $LG SET exit_dt = ?, exit_px = ?, remark = ? WHERE id = ?")->execute([$dt, $px, mb_substr($new, 0, 500), $lid]);
        tl_rebuild((int)$L['trade_id']);
        out(['closed' => $lid, 'status' => trade_row((int)$L['trade_id'])['status']]);

    case 'reopen_leg':
        $lid = (int)arg('id');
        $tid = (int)oc_q1("SELECT trade_id FROM $LG WHERE id = ?", [$lid], false);
        if (!$tid) fail('Leg not found', 404);
        $pdo->prepare("UPDATE $LG SET exit_dt = NULL, exit_px = NULL WHERE id = ?")->execute([$lid]);
        tl_rebuild($tid);
        out(['reopened' => $lid]);

    case 'delete_leg':
        $lid = (int)arg('id');
        $tid = (int)oc_q1("SELECT trade_id FROM $LG WHERE id = ?", [$lid], false);
        if (!$tid) fail('Leg not found', 404);
        $pdo->prepare("DELETE FROM $LG WHERE id = ?")->execute([$lid]);
        tl_rebuild($tid);
        out(['deleted' => $lid]);

    case 'day_remark':
        $tid = (int)arg('trade_id');
        trade_row($tid);
        $dt = date_arg('dt');
        if (!$dt) fail('Date is required');
        $pdo->prepare("INSERT INTO $DY (trade_id, dt, my_remark, auto_remark) VALUES (?, ?, ?, 'No position on this day.') ON DUPLICATE KEY UPDATE my_remark = VALUES(my_remark)")
            ->execute([$tid, $dt, (string)arg('text')]);
        out(['saved' => true]);

    case 'rebuild':
        $ids = arg('id') ? [(int)arg('id')] : array_map(static fn($r) => (int)$r['id'], oc_q("SELECT id FROM $T", [], false));
        foreach ($ids as $i) tl_rebuild($i);
        out(['rebuilt' => count($ids)]);

    case 'insights':
        tl_refresh_open();
        $rows = list_trades();
        $closed = array_values(array_filter($rows, static fn($r) => $r['status'] === 'CLOSED'));
        $months = [];
        foreach ($closed as $r) { $m = substr((string)$r['end_dt'], 0, 7); $months[$m] = ($months[$m] ?? 0) + (float)$r['pl']; }
        ksort($months);
        $mrows = []; $cum = 0.0;
        foreach ($months as $m => $v) { $cum += $v; $mrows[] = ['month' => (string)$m, 'pl' => round($v, 2), 'cum' => round($cum, 2)]; }
        usort($closed, static fn($x, $y) => (float)$y['pl'] <=> (float)$x['pl']);
        $plan = [];
        foreach ([1 => 'Followed the plan', 0 => 'Did not follow the plan'] as $k => $lbl) {
            $g = array_values(array_filter($closed, static fn($r) => $r['followed_plan'] !== null && (int)$r['followed_plan'] === $k));
            if ($g) $plan[] = ['key' => $lbl] + summarize($g);
        }
        $ids = array_map(static fn($r) => (int)$r['id'], $rows);
        $legKinds = [];
        if ($ids) {
            foreach (oc_q("SELECT kind, side, pl FROM $LG WHERE trade_id IN (" . implode(',', $ids) . ')', [], false) as $l) {
                $k = ($l['side'] === 'B' ? 'Buy ' : 'Sell ') . ['CASH' => 'cash', 'FUT' => 'future', 'OPT' => 'option'][$l['kind']];
                $legKinds[$k]['n'] = ($legKinds[$k]['n'] ?? 0) + 1;
                $legKinds[$k]['pl'] = round(($legKinds[$k]['pl'] ?? 0) + (float)$l['pl'], 2);
                $legKinds[$k]['wins'] = ($legKinds[$k]['wins'] ?? 0) + ((float)$l['pl'] > 0 ? 1 : 0);
            }
        }
        $split = static fn($s) => array_values(array_filter(array_map('trim', explode(',', (string)$s))));
        out([
            'summary' => summarize($rows),
            'strategy' => group_by($rows, static fn($r) => $r['strategy']),
            'broker' => group_by($rows, static fn($r) => $r['broker']),
            'tags' => array_values(array_filter(group_by($rows, static fn($r) => $split($r['tags'])), static fn($g) => $g['key'] !== '(none)')),
            'symbol' => array_slice(group_by($rows, static fn($r) => $split($r['syms'])), 0, 15),
            'plan' => $plan,
            'legs' => $legKinds,
            'months' => $mrows,
            'top' => array_slice($closed, 0, 5),
            'bottom' => array_slice(array_reverse($closed), 0, 5),
        ]);

    case 'notes':
        $q = (string)arg('q');
        $p = []; $w = '';
        if ($q !== '') { $w = ' AND (d.my_remark LIKE :q OR t.name LIKE :q2)'; $p = [':q' => "%$q%", ':q2' => "%$q%"]; }
        if (($s = (string)arg('strategy')) !== '') { $w .= ' AND t.strategy = :sg'; $p[':sg'] = $s; }
        $notes = oc_q("SELECT d.trade_id, t.name, t.strategy, d.dt, d.close_pl, d.day_pl, d.my_remark FROM $DY d JOIN $T t ON t.id = d.trade_id
            WHERE d.my_remark <> ''$w ORDER BY d.dt DESC LIMIT 300", $p, false);
        $p2 = []; $w2 = "WHERE (t.lesson <> '' OR t.rating IS NOT NULL OR t.followed_plan IS NOT NULL)";
        if ($q !== '') { $w2 .= ' AND (t.lesson LIKE :q OR t.name LIKE :q2)'; $p2 = [':q' => "%$q%", ':q2' => "%$q%"]; }
        if (($s = (string)arg('strategy')) !== '') { $w2 .= ' AND t.strategy = :sg'; $p2[':sg'] = $s; }
        $lessons = oc_q("SELECT t.id, t.name, t.strategy, t.status, t.start_dt, t.end_dt, t.pl, t.pl_high, t.lesson, t.rating, t.followed_plan, t.tags FROM $T t $w2
            ORDER BY COALESCE(t.end_dt, t.start_dt) DESC LIMIT 300", $p2, false);
        out(['notes' => $notes, 'lessons' => $lessons]);

    // ---------------------------------------------------------------- instrument lookups
    case 'fo_syms':
        $day = tl_fo_day(date_arg('dt') ?? tl_fo_latest());
        $rows = $day ? oc_q('SELECT DISTINCT sym FROM ' . tl_fo() . ' WHERE dt = ? ORDER BY sym', [$day]) : [];
        out(['dt' => $day, 'syms' => array_map('strval', array_column($rows, 'sym'))]);

    case 'expiries':
        $day = tl_fo_day(date_arg('dt') ?? tl_fo_latest());
        $rows = oc_q("SELECT expdt, MAX(CASE WHEN UPPER(opt) IN ('XX','FUT','') THEN 1 ELSE 0 END) AS fut, MAX(lot) AS lot FROM " . tl_fo()
            . ' WHERE dt = ? AND sym = ? GROUP BY expdt ORDER BY expdt', [$day, strtoupper((string)arg('sym'))]);
        foreach ($rows as &$r) $r['expdt'] = substr((string)$r['expdt'], 0, 10);
        unset($r);
        out(['dt' => $day, 'rows' => $rows]);

    case 'chain':
        $day = tl_fo_day(date_arg('dt') ?? tl_fo_latest());
        $rows = oc_q('SELECT stk, UPPER(opt) AS opt, opn, cls, oi, lot, cash FROM ' . tl_fo() . ' WHERE dt = ? AND sym = ? AND expdt = ? AND (UPPER(opt) IN '
            . TL_CE . ' OR UPPER(opt) IN ' . TL_PE . ') ORDER BY stk', [$day, strtoupper((string)arg('sym')), date_arg('expdt')]);
        $by = []; $cash = null; $lot = null;
        foreach ($rows as $r) {
            $k = (string)(float)$r['stk'];
            $o = in_array($r['opt'], ['CE', 'C', 'CALL'], true) ? 'CE' : 'PE';
            $by[$k]['stk'] = (float)$r['stk'];
            $by[$k][$o] = ['o' => (float)$r['opn'], 'c' => (float)$r['cls'], 'oi' => (float)$r['oi']];
            if ((float)$r['cash'] > 0) $cash = (float)$r['cash'];
            if ((int)$r['lot'] > 0) $lot = (int)$r['lot'];
        }
        out(['dt' => $day, 'cash' => $cash, 'lot' => $lot, 'rows' => array_values($by)]);

    case 'quote':
        $dt = date_arg('dt') ?? tl_latest();
        $kind = strtoupper((string)arg('kind'));
        $args = [$kind, strtoupper((string)arg('sym')), date_arg('expdt'), num_arg('stk'), (string)arg('opt'), $dt];
        $q = quote(...array_merge($args, [arg('dir') === 'prev' ? 'prev' : 'next']));
        if (!$q && arg('dir') !== 'prev') $q = quote(...array_merge($args, ['prev']));
        out($q);

    case 'cash_search':
        $sec = tl_mkt('security');
        if (!$sec) out([]);
        $q = strtoupper((string)arg('q'));
        out(oc_q("SELECT symbol, name FROM $sec WHERE active = 1 AND sec_type = 'EQ' AND (symbol LIKE ? OR name LIKE ?)
            ORDER BY (symbol = ?) DESC, (symbol LIKE ?) DESC, symbol LIMIT 15", ["$q%", "%$q%", $q, "$q%"]));

    default:
        fail("Unknown action $a");
    }
} catch (OcDbError $e) {
    fail($e->getMessage(), 500);
} catch (Throwable $e) {
    fail(get_class($e) . ': ' . $e->getMessage() . ' (' . basename($e->getFile()) . ':' . $e->getLine() . ')', 500);
}
