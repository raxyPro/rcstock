<?php
// JSON for the add-holding form:  api.php?f=stock&q=..   api.php?f=mf&q=..   api.php?f=lot&p=..&t=EQ|MF&k=..
declare(strict_types=1);
require __DIR__ . '/lib.php';

function out($data): void
{
    header('Content-Type: application/json; charset=utf-8');
    header('Cache-Control: no-store');
    echo json_encode($data, JSON_UNESCAPED_UNICODE);
    exit;
}

$f = $_GET['f'] ?? '';
$q = trim((string)($_GET['q'] ?? ''));
if ($f === 'stock') {
    if ($q === '') out([]);
    out(array_map(fn($r) => [
        'key' => $r['exchange'] . ':' . $r['symbol'], 'sym' => $r['symbol'], 'ex' => $r['exchange'], 'name' => $r['name'],
        'sub' => trim(($r['industry'] ?? '') . ($r['board'] === 'SME' ? ' · SME' : '')), 'tracked' => $r['tracked'],
    ], search_stocks($q, 12)));
}
if ($f === 'mf') {
    if (mb_strlen($q) < 2) out([]);
    $words = array_slice(array_filter(preg_split('/\s+/', $q)), 0, 6);
    $w = [];
    $p = [];
    foreach ($words as $x) { $w[] = 'name LIKE ?'; $p[] = '%' . str_replace(['\\', '%', '_'], ['\\\\', '\\%', '\\_'], $x) . '%'; }
    $code = ctype_digit($q) ? (int)$q : -1;
    $rows = q('SELECT scheme_code, name, amc, category, last_nav, last_nav_date FROM folio_mf_scheme
               WHERE scheme_code = ? OR isin_growth = ? OR isin_reinv = ? OR (' . implode(' AND ', $w) . ')
               ORDER BY scheme_code = ? DESC, (last_seen IS NOT NULL AND last_seen >= (SELECT MAX(last_seen) FROM folio_mf_scheme) - INTERVAL 7 DAY) DESC,
                        (name LIKE \'%Direct%\' AND name LIKE \'%Growth%\') DESC, LENGTH(name) LIMIT 15',
        array_merge([$code, strtoupper($q), strtoupper($q)], $p, [$code]));
    out(array_map(fn($r) => [
        'key' => (string)$r['scheme_code'], 'sym' => (string)$r['scheme_code'], 'name' => $r['name'],
        'sub' => trim(($r['amc'] ?? '') . ($r['last_nav'] ? ' · NAV ' . num($r['last_nav'], 2) . ' on ' . nice_date($r['last_nav_date'], 'j M') : '')),
    ], $rows));
}
if ($f === 'lot') {
    $pid = (int)($_GET['p'] ?? 0);
    $t = ($_GET['t'] ?? 'EQ') === 'MF' ? 'MF' : 'EQ';
    $k = (string)($_GET['k'] ?? '');
    $id = null;
    if ($t === 'MF') $id = ctype_digit($k) ? (int)$k : null;
    else { $hit = $k !== '' ? (q("SELECT security_id FROM security WHERE CONCAT(exchange, ':', symbol) = ? AND sec_type = 'EQ'", [$k])[0] ?? null) : null; $id = $hit ? (int)$hit['security_id'] : null; }
    out(['lot' => $id ? next_lot($pid, $t, $id) : 1]);
}
out(['error' => 'unknown request']);
