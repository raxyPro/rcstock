<?php
/**
 * Trade log API (JSON) for trade.php.   GET/POST ?a=<action>
 *   quick_trade (trade + legs in one go) | save_legs (edit / add / delete legs in one go)
 *   meta | list | get | insights | notes | export_info | export_run (app-level export to the TRADE_DATA_DIR folder)
 *   save_trade | delete_trade | save_leg | close_leg | reopen_leg | delete_leg | day_remark | rebuild
 *   fo_syms | expiries | chain | quote | cash_search
 *   diary_get | diary_save | diary_list               trade diary, one page per day (the list also has the notes)
 *   note_get | note_create | note_rename | note_save | note_delete   notes: diary pages with their own title
 *   pf | pf_txns | pf_save | pf_delete                portfolio of cash stocks (weighted average cost, RAX = adjustment)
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
    $pfx = $GLOBALS['FAIL_PREFIX'] ?? '';                 // e.g. "Leg 2: " while saving several legs at once
    try { $p = $GLOBALS['pdo'] ?? null; if ($p instanceof PDO && $p->inTransaction()) $p->rollBack(); } catch (Throwable $e) {}
    echo json_encode(['ok' => false, 'error' => $pfx . $msg], JSON_UNESCAPED_UNICODE);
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
/** Rich-text pages (diary days, notes): drop scripts, event handlers and javascript: links. */
function clean_html(string $html): string
{
    $html = preg_replace('#<(script|style|iframe|object|embed)\b.*?</\1>#is', '', $html);
    $html = preg_replace('#\son[a-z]+\s*=\s*("[^"]*"|\'[^\']*\'|[^\s>]+)#i', '', $html);
    return preg_replace('#(href|src)\s*=\s*(["\']?)\s*javascript:#i', '$1=$2#', $html);
}
function num_arg(string $k): ?float { $v = arg($k, ''); return ($v === '' || $v === null) ? null : (float)str_replace(',', '', (string)$v); }
/** Queries on the main database (rcstock) connection - diary and portfolio. */
function mq(string $sql, array $p = []): array { return oc_q($sql, $p, false); }
function mq1(string $sql, array $p = []) { return oc_q1($sql, $p, false); }
function mx(string $sql, array $p = []): void { oc_pdo(false)->prepare($sql)->execute($p); }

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
    if (strtolower(trim((string)arg('broker'))) !== TL_DELETED) $w[] = "LOWER(TRIM(t.broker)) <> '" . TL_DELETED . "'";   // soft-deleted trades: only when broker = deleted is picked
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
    $r = oc_q('SELECT dt, opn, hgh, low, ' . TL_PX . ' AS px, lot, cash FROM ' . tl_fo() . " WHERE sym = ? AND expdt = ? AND dt $cmp ?$sk AND " . tl_opt_sql($o)
        . " ORDER BY dt $ord LIMIT 1", $p);
    if (!$r) return null;
    $r = $r[0];
    $c = (float)$r['px'];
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
        $brokers = $col('broker');
        if (!in_array(TL_DELETED, array_map('strtolower', $brokers), true)) $brokers[] = TL_DELETED;   // always offered: soft delete
        out(['latest' => tl_latest(), 'fo_latest' => tl_fo_latest(), 'strategies' => $col('strategy'), 'brokers' => $brokers,
            'tags' => array_map('strval', array_keys($tags)), 'cash_ok' => tl_mkt('price_daily') !== null && tl_mkt('security') !== null]);

    case 'list':
        $n = tl_refresh_open();
        $rows = list_trades();
        out(['rows' => $rows, 'summary' => summarize($rows), 'refreshed' => $n, 'latest' => tl_latest()]);

    case 'export_info':
        out(['dir' => tl_export_dir(), 'from_env' => oc_setting('TRADE_DATA_DIR') !== '']);

    case 'export_run':
        // app-level export to a folder: diary\<date>.html, trades\<start>_<name>_id<N>.json, portfolio.json, export.json
        $dir = rtrim((string)arg('dir'), "\\/ ");
        if ($dir === '') $dir = tl_export_dir();
        if (!preg_match('#^([A-Za-z]:[\\\\/]|[\\\\/])#', $dir)) fail('Give the full folder path, e.g. C:\\Users\\Hp\\...\\trade');
        tl_refresh_open();
        out(tl_export($dir));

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

    case 'quick_trade':
        // one screen: the trade (name made up when blank) and all its legs, saved together or not at all
        $legs = arg('legs', []);
        if (!is_array($legs) || !$legs) fail('Add at least one leg');
        $common = $IN;
        $name = mb_substr(trim((string)arg('name')), 0, 120);
        $auto = (bool)arg('auto_name', false) || $name === '';
        if ($name === '') {                    // Stock + Strategy + ddMonyy, letters / digits only: BioconPutBuy03Nov26
            $cap = static fn(string $w): string => ucfirst(strtolower($w));
            $words = array_filter(preg_split('/[^A-Za-z0-9]+/', (string)arg('strategy')));
            $name = $cap(preg_replace('/[^A-Za-z0-9]/', '', (string)arg('sym'))) . implode('', array_map($cap, $words))
                  . date('dMy', strtotime((string)(date_arg('dt') ?? date('Y-m-d'))));
        }
        $base = $name; $n = 2;
        while (oc_q1("SELECT id FROM $T WHERE name = ?", [$name], false)) {
            if (!$auto) fail("A trade named \"$name\" already exists - trade names are unique");
            $name = mb_substr("$base-$n", 0, 120); $n++;
        }
        $f = ['name' => $name, 'broker' => mb_substr((string)arg('broker'), 0, 60), 'strategy' => mb_substr((string)arg('strategy'), 0, 80),
              'description' => (string)arg('description'),
              'tags' => mb_substr(implode(', ', array_filter(array_map('trim', explode(',', (string)arg('tags'))))), 0, 255),
              'capital' => num_arg('capital'), 'max_loss' => num_arg('max_loss') === null ? null : abs(num_arg('max_loss')), 'target' => num_arg('target')];
        $pdo->beginTransaction();
        $pdo->prepare("INSERT INTO $T (" . implode(', ', array_keys($f)) . ') VALUES (' . implode(', ', array_keys(binds($f))) . ')')->execute(binds($f));
        $id = (int)$pdo->lastInsertId();
        foreach (array_values($legs) as $i => $leg) {
            $FAIL_PREFIX = 'Leg ' . ($i + 1) . ': ';
            $IN = (is_array($leg) ? $leg : []) + ['sym' => $common['sym'] ?? '', 'entry_dt' => $common['dt'] ?? ''];
            $L = leg_from_input() + ['trade_id' => $id];
            $pdo->prepare("INSERT INTO $LG (" . implode(', ', array_keys($L)) . ') VALUES (' . implode(', ', array_keys(binds($L))) . ')')->execute(binds($L));
        }
        $FAIL_PREFIX = '';
        $pdo->commit();
        tl_rebuild($id);
        out(['id' => $id, 'name' => $name, 'legs' => count($legs)]);

    case 'save_legs':
        // the editable leg list: changed legs (entry, qty, exit), new legs and deletions, all together
        $tid = (int)arg('trade_id');
        trade_row($tid);
        $rows = arg('legs', []);
        $del = array_map('intval', (array)arg('delete', []));
        if (!is_array($rows)) fail('legs must be a list');
        $pdo->beginTransaction();
        foreach ($del as $lid) $pdo->prepare("DELETE FROM $LG WHERE id = ? AND trade_id = ?")->execute([$lid, $tid]);
        $saved = 0;
        foreach (array_values($rows) as $i => $leg) {
            $FAIL_PREFIX = 'Row ' . ($i + 1) . ': ';
            $IN = is_array($leg) ? $leg : [];
            $L = leg_from_input();
            $lid = (int)arg('id');
            $xd = date_arg('exit_dt'); $xp = num_arg('exit_px');
            if (($xd === null) !== ($xp === null)) fail('give both the exit date and the exit price (or neither, for an open leg)');
            if ($xd !== null && $xd < $L['entry_dt']) fail('exit date is before the entry date');
            $L['exit_dt'] = $xd; $L['exit_px'] = $xp;
            if ($lid) {
                if (!oc_q1("SELECT id FROM $LG WHERE id = ? AND trade_id = ?", [$lid, $tid], false)) fail('leg not found', 404);
                $set = implode(', ', array_map(static fn($k) => "$k = :$k", array_keys($L)));
                $pdo->prepare("UPDATE $LG SET $set WHERE id = :id")->execute(binds($L) + [':id' => $lid]);
            } else {
                $L['trade_id'] = $tid;
                $pdo->prepare("INSERT INTO $LG (" . implode(', ', array_keys($L)) . ') VALUES (' . implode(', ', array_keys(binds($L))) . ')')->execute(binds($L));
            }
            $saved++;
        }
        $FAIL_PREFIX = '';
        $pdo->commit();
        tl_rebuild($tid);
        out(['saved' => $saved, 'deleted' => count($del), 'status' => trade_row($tid)['status']]);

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
            WHERE d.my_remark <> '' AND LOWER(TRIM(t.broker)) <> '" . TL_DELETED . "'$w ORDER BY d.dt DESC LIMIT 300", $p, false);
        $p2 = []; $w2 = "WHERE (t.lesson <> '' OR t.rating IS NOT NULL OR t.followed_plan IS NOT NULL) AND LOWER(TRIM(t.broker)) <> '" . TL_DELETED . "'";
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
        $rows = oc_q('SELECT stk, UPPER(opt) AS opt, opn, ' . TL_PX . ' AS cls, oi, lot, cash FROM ' . tl_fo() . ' WHERE dt = ? AND sym = ? AND expdt = ? AND (UPPER(opt) IN '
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

    // -------------------------------------------------------------- diary (one page per day)
    case 'diary_get':
        $DI = tl_t('tbltradediary');
        $dt = date_arg('dt') ?? date('Y-m-d');
        $r = mq("SELECT dt, html, words, updated_at FROM $DI WHERE dt = ?", [$dt]);
        out(['dt' => $dt, 'html' => $r ? (string)$r[0]['html'] : '', 'words' => $r ? (int)$r[0]['words'] : 0,
            'updated_at' => $r ? (string)$r[0]['updated_at'] : null,
            'prev' => mq1("SELECT MAX(dt) FROM $DI WHERE dt < ?", [$dt]), 'next' => mq1("SELECT MIN(dt) FROM $DI WHERE dt > ?", [$dt])]);

    case 'diary_save':
        $DI = tl_t('tbltradediary');
        $dt = date_arg('dt') ?? fail('dt is required');
        $html = clean_html((string)arg('html'));
        $plain = trim(preg_replace('/\s+/u', ' ', (string)arg('plain')));
        if ($plain === '' && stripos($html, '<img') === false) {
            mx("DELETE FROM $DI WHERE dt = ?", [$dt]);
            out(['dt' => $dt, 'deleted' => true, 'words' => 0]);
        }
        $words = $plain === '' ? 0 : count(preg_split('/\s+/u', $plain));
        mx("INSERT INTO $DI (dt, html, plain, words) VALUES (?, ?, ?, ?)
              ON DUPLICATE KEY UPDATE html = VALUES(html), plain = VALUES(plain), words = VALUES(words)", [$dt, $html, $plain, $words]);
        out(['dt' => $dt, 'words' => $words, 'updated_at' => mq1("SELECT updated_at FROM $DI WHERE dt = ?", [$dt])]);

    case 'diary_list':
        $DI = tl_t('tbltradediary');
        $month = preg_match('/^\d{4}-\d{2}$/', (string)arg('month')) ? (string)arg('month') : date('Y-m');
        $days = array_map(static fn($r) => substr((string)$r['dt'], 0, 10),
            mq("SELECT dt FROM $DI WHERE dt BETWEEN ? AND LAST_DAY(?)", ["$month-01", "$month-01"]));
        $q = (string)arg('q');
        $rows = $q !== ''
            ? mq("SELECT dt, plain, words FROM $DI WHERE plain LIKE ? ORDER BY dt DESC LIMIT 100", ['%' . $q . '%'])
            : mq("SELECT dt, plain, words FROM $DI ORDER BY dt DESC LIMIT 40");
        $snip = static function (string $t) use ($q): string {
            if ($q === '' || ($i = mb_stripos($t, $q)) === false) return mb_substr($t, 0, 140);
            $s = max(0, $i - 50);
            return ($s > 0 ? '…' : '') . mb_substr($t, $s, 150);
        };
        $NT = tl_t('tbltradenote');
        $notes = $q !== ''
            ? mq("SELECT id, title, plain, words, updated_at FROM $NT WHERE title LIKE ? OR plain LIKE ? ORDER BY updated_at DESC LIMIT 100", ['%' . $q . '%', '%' . $q . '%'])
            : mq("SELECT id, title, plain, words, updated_at FROM $NT ORDER BY updated_at DESC LIMIT 200");
        out(['month' => $month, 'days' => $days, 'total' => (int)mq1("SELECT COUNT(*) FROM $DI"), 'notes_total' => (int)mq1("SELECT COUNT(*) FROM $NT"),
            'rows' => array_map(static fn($r) => ['dt' => substr((string)$r['dt'], 0, 10), 'snippet' => $snip((string)$r['plain']), 'words' => (int)$r['words']], $rows),
            'notes' => array_map(static fn($r) => ['id' => (int)$r['id'], 'title' => (string)$r['title'], 'snippet' => $snip((string)$r['plain']),
                'words' => (int)$r['words'], 'updated_at' => (string)$r['updated_at']], $notes)]);

    // -------------------------------------------------------------- notes: diary pages with their own title (unique)
    case 'note_get':
        $NT = tl_t('tbltradenote');
        $r = mq("SELECT id, title, html, words, created_at, updated_at FROM $NT WHERE id = ?", [(int)arg('id')]);
        if (!$r) fail('Note not found - it may have been deleted', 404);
        out($r[0]);

    case 'note_create':
    case 'note_rename':
        $NT = tl_t('tbltradenote');
        $title = trim(preg_replace('/\s+/u', ' ', (string)arg('title')));
        if ($title === '') fail('Give the note a title');
        $title = mb_substr($title, 0, 200);
        $id = (int)arg('id');
        $other = mq1("SELECT id FROM $NT WHERE title = ? AND id <> ?", [$title, $id]);
        if ($a === 'note_create') {
            if ($other) out(['id' => (int)$other, 'title' => $title, 'existing' => true]);     // title taken: open that note
            mx("INSERT INTO $NT (title, html, plain, words) VALUES (?, '', '', 0)", [$title]);
            out(['id' => (int)mq1("SELECT id FROM $NT WHERE title = ?", [$title]), 'title' => $title, 'existing' => false]);
        }
        if ($other) fail("A note called \"$title\" already exists - note titles are unique");
        mx("UPDATE $NT SET title = ? WHERE id = ?", [$title, $id]);
        out(['id' => $id, 'title' => $title]);

    case 'note_save':
        $NT = tl_t('tbltradenote');
        $id = (int)arg('id');
        if (!mq1("SELECT id FROM $NT WHERE id = ?", [$id])) fail('Note not found - it may have been deleted', 404);
        $html = clean_html((string)arg('html'));
        $plain = trim(preg_replace('/\s+/u', ' ', (string)arg('plain')));
        $words = $plain === '' ? 0 : count(preg_split('/\s+/u', $plain));
        mx("UPDATE $NT SET html = ?, plain = ?, words = ? WHERE id = ?", [$html, $plain, $words, $id]);
        out(['id' => $id, 'words' => $words, 'updated_at' => mq1("SELECT updated_at FROM $NT WHERE id = ?", [$id])]);

    case 'note_delete':
        mx('DELETE FROM ' . tl_t('tbltradenote') . ' WHERE id = ?', [(int)arg('id')]);
        out(true);

    // -------------------------------------------------------------- portfolio (cash stocks)
    case 'pf':
        $PF = tl_t('tblportfolio_txn');
        $txns = mq("SELECT * FROM $PF WHERE LOWER(TRIM(broker)) <> ? AND LOWER(TRIM(adj_broker)) <> ?", [TL_DELETED, TL_DELETED]);
        $ndel = (int)mq1("SELECT COUNT(*) FROM $PF WHERE LOWER(TRIM(broker)) = ? OR LOWER(TRIM(adj_broker)) = ?", [TL_DELETED, TL_DELETED]);
        $P = pf_positions($txns);
        $want = (string)arg('broker');
        $agg = [];
        foreach ($P as $bucket => $syms) {
            if ($want !== '' && strcasecmp($want, $bucket) !== 0) continue;
            foreach ($syms as $sym => $p) {
                $g = &$agg[$sym];
                $g ??= ['sym' => $sym, 'qty' => 0.0, 'cost' => 0.0, 'realised' => 0.0, 'brokers' => [], 'short' => false, 'first_dt' => $p['first_dt'], 'last_dt' => $p['last_dt'], 'trades' => 0];
                $g['qty'] += $p['qty'];
                $g['cost'] += $p['qty'] * $p['avg'];
                $g['realised'] += $p['realised'];
                $g['short'] = $g['short'] || $p['short'];
                $g['trades'] += $p['buys'] + $p['sells'] + $p['adj'];
                if ($p['first_dt'] < $g['first_dt']) $g['first_dt'] = $p['first_dt'];
                if ($p['last_dt'] > $g['last_dt']) $g['last_dt'] = $p['last_dt'];
                if (abs($p['qty']) > 1e-9) $g['brokers'][] = ['broker' => $bucket, 'qty' => $p['qty'], 'avg' => $p['avg']];
                unset($g);
            }
        }
        $hold = []; $closed = [];
        $K = ['cost' => 0.0, 'value' => 0.0, 'unreal' => 0.0, 'realised' => 0.0, 'day' => 0.0, 'unpriced' => 0, 'ltp_dt' => null];
        foreach ($agg as $g) {
            $K['realised'] += $g['realised'];
            if (abs($g['qty']) < 1e-9) { $closed[] = $g + ['qty' => 0]; continue; }
            $g['avg'] = $g['cost'] / $g['qty'];
            $l = pf_ltp($g['sym']);
            $g['ltp'] = $l['c'] ?? null; $g['ltp_dt'] = $l['dt'] ?? null;
            if ($l) {
                $g['value'] = $g['qty'] * $l['c'];
                $g['unreal'] = $g['value'] - $g['cost'];
                $g['unreal_pct'] = $g['cost'] != 0 ? $g['unreal'] / abs($g['cost']) * 100 : null;
                $g['day'] = $l['pc'] !== null ? $g['qty'] * ($l['c'] - $l['pc']) : null;
                $g['day_pct'] = $l['pc'] ? ($l['c'] / $l['pc'] - 1) * 100 : null;
                $K['value'] += $g['value']; $K['unreal'] += $g['unreal']; $K['day'] += $g['day'] ?? 0;
                if ($K['ltp_dt'] === null || $l['dt'] > $K['ltp_dt']) $K['ltp_dt'] = $l['dt'];
            } else {
                $g['value'] = $g['unreal'] = $g['unreal_pct'] = $g['day'] = $g['day_pct'] = null;
                $K['unpriced']++;
                $K['value'] += $g['cost'];                       // no price: count it at cost
            }
            $K['cost'] += $g['cost'];
            $hold[] = $g;
        }
        foreach ($hold as &$g) $g['weight'] = $K['value'] ? (($g['value'] ?? $g['cost']) / $K['value'] * 100) : null;
        unset($g);
        usort($hold, static fn($a, $b) => ($b['value'] ?? $b['cost']) <=> ($a['value'] ?? $a['cost']));
        usort($closed, static fn($a, $b) => strcmp($b['last_dt'], $a['last_dt']));
        $K['count'] = count($hold);
        $K['unreal_pct'] = $K['cost'] ? $K['unreal'] / abs($K['cost']) * 100 : null;
        $buckets = [];
        foreach ($P as $bucket => $syms) {
            $buckets[] = ['broker' => $bucket, 'open' => count(array_filter($syms, static fn($p) => abs($p['qty']) > 1e-9))];
        }
        usort($buckets, static fn($a, $b) => strcasecmp($a['broker'], $b['broker']));
        $names = ['ICICI', 'Dhan', 'Zerodha'];
        foreach ($txns as $t) foreach ([$t['broker'], $t['adj_broker']] as $b) if ($b !== '' && strtoupper($b) !== PF_ADJ) $names[] = $b;
        $names = array_values(array_unique($names, SORT_REGULAR));
        $names[] = TL_DELETED;
        out(['kpi' => $K, 'rows' => $hold, 'closed' => $closed, 'buckets' => $buckets, 'brokers' => $names, 'txns' => count($txns), 'deleted' => $ndel]);

    case 'pf_txns':
        $PF = tl_t('tblportfolio_txn');
        $w = []; $p = [];
        if (($s = strtoupper((string)arg('sym'))) !== '') { $w[] = 'sym = ?'; $p[] = $s; }
        if (($b = (string)arg('broker')) !== '') {
            $w[] = $b === PF_ADJ ? "(broker = 'RAX' AND adj_broker = '')" : "(broker = ? OR (broker = 'RAX' AND adj_broker = ?))";
            if ($b !== PF_ADJ) { $p[] = $b; $p[] = $b; }
        }
        if (($q = (string)arg('q')) !== '') { $w[] = '(sym LIKE ? OR ref LIKE ? OR note LIKE ?)'; array_push($p, "%$q%", "%$q%", "%$q%"); }
        $w[] = arg('deleted') ? "(LOWER(TRIM(broker)) = 'deleted' OR LOWER(TRIM(adj_broker)) = 'deleted')"      // show deleted: only those
                              : "(LOWER(TRIM(broker)) <> 'deleted' AND LOWER(TRIM(adj_broker)) <> 'deleted')";
        out(mq("SELECT * FROM $PF" . ($w ? ' WHERE ' . implode(' AND ', $w) : '') . ' ORDER BY dt DESC, id DESC LIMIT 2000', $p));

    case 'pf_save':
        $PF = tl_t('tblportfolio_txn');
        $id = (int)arg('id', 0);
        $broker = trim((string)arg('broker'));
        if (strtoupper($broker) === PF_ADJ || stripos($broker, 'RAX ') === 0) $broker = PF_ADJ;
        $f = ['dt' => date_arg('dt') ?? fail('Date is required'), 'sym' => strtoupper(trim((string)arg('sym'))),
            'side' => strtoupper((string)arg('side')) === 'S' ? 'S' : 'B', 'qty' => num_arg('qty'), 'price' => num_arg('price') ?? 0.0,
            'ref' => mb_substr((string)arg('ref'), 0, 80), 'broker' => mb_substr($broker, 0, 40),
            'adj_broker' => $broker === PF_ADJ ? mb_substr(trim((string)arg('adj_broker')), 0, 40) : '', 'note' => mb_substr((string)arg('note'), 0, 255)];
        if ($f['sym'] === '') fail('Symbol is required');
        if ($f['broker'] === '') fail('Broker is required');
        if (!$f['qty'] || $f['qty'] <= 0) fail('Qty must be more than 0');
        if ($f['price'] < 0) fail('Avg price cannot be negative');
        if ($f['price'] == 0 && $broker !== PF_ADJ) fail('Avg price is required (0 is allowed only for a RAX adjustment, e.g. bonus shares)');
        if (strtoupper($f['adj_broker']) === PF_ADJ) $f['adj_broker'] = '';
        if ($id) {
            mx("UPDATE $PF SET dt=:dt, sym=:sym, side=:side, qty=:qty, price=:price, ref=:ref, broker=:broker, adj_broker=:adj_broker, note=:note WHERE id=:id", binds($f + ['id' => $id]));
        } else {
            mx("INSERT INTO $PF (dt, sym, side, qty, price, ref, broker, adj_broker, note) VALUES (:dt,:sym,:side,:qty,:price,:ref,:broker,:adj_broker,:note)", binds($f));
            $id = (int)$pdo->lastInsertId();
        }
        out(['id' => $id]);

    case 'pf_delete':
        mx('DELETE FROM ' . tl_t('tblportfolio_txn') . ' WHERE id = ?', [(int)arg('id')]);
        out(true);

    default:
        fail("Unknown action $a");
    }
} catch (OcDbError $e) {
    fail($e->getMessage(), 500);
} catch (Throwable $e) {
    fail(get_class($e) . ': ' . $e->getMessage() . ' (' . basename($e->getFile()) . ':' . $e->getLine() . ')', 500);
}
