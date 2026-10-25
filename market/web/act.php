<?php
// Watchlist changes from the dashboard (POST only). Redirects back with ?msg=...
declare(strict_types=1);
require __DIR__ . '/lib.php';

if ($_SERVER['REQUEST_METHOD'] !== 'POST') {
    header('Location: watch.php');
    exit;
}
// only accept forms posted by this dashboard
$host = $_SERVER['HTTP_HOST'] ?? '';
$from = $_SERVER['HTTP_ORIGIN'] ?? ($_SERVER['HTTP_REFERER'] ?? '');
if ($from !== '' && parse_url($from, PHP_URL_HOST) . (parse_url($from, PHP_URL_PORT) ? ':' . parse_url($from, PHP_URL_PORT) : '') !== $host) {
    fail_page('Not allowed', 'Watchlists can only be changed from this dashboard.', 403);
}
if (!has_table('watchlist')) {
    fail_page('Watchlists are not set up yet', 'Run <code>market init-db</code> once, then try again.');
}

function back_to(string $fallback, string $msg = ''): void
{
    $b = (string)($_POST['back'] ?? '');
    $to = preg_match('#^(\./|[a-z]+\.php)([?\#].*)?$#', $b) ? $b : $fallback;
    if ($msg !== '') {
        [$path, $frag] = array_pad(explode('#', $to, 2), 2, null);
        $to = $path . (str_contains($path, '?') ? '&' : '?') . 'msg=' . rawurlencode($msg) . ($frag ? '#' . $frag : '');
    }
    header('Location: ' . $to, true, 303);
    exit;
}

function list_by_code(string $code): ?array
{
    return q('SELECT * FROM watchlist WHERE code = ? AND active = 1', [strtoupper($code)])[0] ?? null;
}

function unique_code(string $name, string $kind, int $years, bool $sme): string
{
    $base = $kind === 'IPO' ? ($sme ? "SMEIPO{$years}Y" : "IPO{$years}Y")
        : substr(preg_replace('/[^A-Z0-9]/', '', strtoupper($name)) ?: 'LIST', 0, 24);
    $code = $base;
    for ($i = 2; q1('SELECT 1 FROM watchlist WHERE code = ?', [$code]); $i++) $code = $base . $i;
    return $code;
}

/** IPO list members = NSE stocks listed within ipo_years (main board, plus SME if ipo_sme). Same rule as market master. */
function fill_ipo(array $wl): ?array
{
    $years = max(1, (int)$wl['ipo_years']);
    $boards = $wl['ipo_sme'] ? "'MAIN','SME'" : "'MAIN'";
    if (!q1("SELECT 1 FROM listing WHERE exchange = 'NSE' AND board = 'MAIN' LIMIT 1")) return null;
    $rows = q("SELECT l.* FROM listing l
               JOIN (SELECT board, MAX(last_seen) AS newest FROM listing WHERE exchange = 'NSE' GROUP BY board) n ON n.board = l.board
               WHERE l.exchange = 'NSE' AND l.board IN ($boards) AND l.listing_date >= CURDATE() - INTERVAL $years YEAR
                 AND l.last_seen >= n.newest - INTERVAL 5 DAY");
    $wid = (int)$wl['watchlist_id'];
    $want = [];
    foreach ($rows as $r) $want[security_from_listing($r)] = true;
    $have = watch_members($wid);
    $joined = 0;
    foreach (array_diff_key($want, $have) as $sid => $_) $joined += (int)wl_put($wid, $sid, 'rule');
    $left = array_keys(array_diff_key($have, $want));
    foreach ($left as $sid) q('UPDATE watchlist_item SET removed_on = CURDATE() WHERE watchlist_id = ? AND security_id = ?', [$wid, $sid]);
    q('UPDATE watchlist SET refreshed_at = NOW() WHERE watchlist_id = ?', [$wid]);
    return [count($want), $joined, count($left)];
}

$act = $_POST['act'] ?? '';
$pdo = db();
if (preg_match('/^(note|trade)_/', $act)) {        // stock notes and trade journal: their own module
    require __DIR__ . '/journal_act.php';
}

switch ($act) {
    case 'track': {   // from search: start tracking a stock -> My searches (or the chosen manual list)
        $token = trim(($_POST['ex'] ?? '') . ':' . ($_POST['sym'] ?? ''), ':');
        $hit = resolve_stock($token);
        if (!$hit) back_to('search.php' . url(['q' => $_POST['sym'] ?? '']), "Couldn't find $token on NSE or BSE.");
        [$sid, $label] = $hit;
        $wl = !empty($_POST['w']) ? list_by_code((string)$_POST['w']) : null;
        $wid = ($wl && $wl['kind'] === 'MANUAL') ? (int)$wl['watchlist_id'] : searched_list_id();
        $new = wl_put($wid, $sid, 'search');
        $name = $wl['name'] ?? 'My searches';
        [$ex, $sym] = explode(':', $label, 2);
        $msg = $new ? "$sym added to $name, so it is now part of the universe." . (has_prices($sid) ? '' : ' ' . LOAD_HINT) : '';
        header('Location: ' . stock_url($sym, $ex, ['msg' => $msg ?: null]), true, 303);
        exit;
    }
    case 'add': {
        $newName = mb_substr(trim((string)($_POST['new_name'] ?? '')), 0, 80);
        if (($_POST['w'] ?? '') === '__new' || $newName !== '') {        // create the list on the way
            if ($newName === '') back_to('watch.php', 'Give the new watchlist a name.');
            $same = q1("SELECT code FROM watchlist WHERE active = 1 AND kind = 'MANUAL' AND LOWER(name) = LOWER(?)", [$newName]);
            if ($same) {
                $_POST['w'] = $same;
            } else {
                $code = unique_code($newName, 'MANUAL', 0, false);
                q("INSERT INTO watchlist (code, name, kind) VALUES (?, ?, 'MANUAL')", [$code, $newName]);
                $_POST['w'] = $code;
            }
        }
        $remark = (string)($_POST['note'] ?? '');
        $wl = list_by_code((string)($_POST['w'] ?? ''));
        if (!$wl) back_to('watch.php', 'That watchlist no longer exists.');
        if ($wl['kind'] !== 'MANUAL') back_to('watch.php' . url(['w' => $wl['code']]), $wl['name'] . ' is filled automatically, add stocks to a list of your own.');
        $tokens = preg_split('/[\s,;]+/', strtoupper((string)($_POST['symbols'] ?? '')), -1, PREG_SPLIT_NO_EMPTY);
        $added = $already = $missing = [];
        $waiting = false;
        foreach (array_slice($tokens, 0, 200) as $t) {
            $hit = resolve_stock($t);
            if (!$hit) { $missing[] = $t; continue; }
            if (wl_put((int)$wl['watchlist_id'], $hit[0], 'web', $remark)) {
                $added[] = explode(':', $hit[1])[1];
                $waiting = $waiting || !has_prices($hit[0]);
            } else {
                $already[] = explode(':', $hit[1])[1];
            }
        }
        $msg = ($added ? 'Added ' . implode(', ', $added) . ' to ' . $wl['name'] . '.' : ($already && trim($remark) !== '' ? '' : 'Nothing added.'))
            . ($already ? ' Already in ' . $wl['name'] . ': ' . implode(', ', $already) . (trim($remark) !== '' ? ' (remark updated)' : '') . '.' : '')
            . ($missing ? ' Not found on NSE or BSE: ' . implode(', ', $missing) . '.' : '')
            . ($waiting ? ' ' . LOAD_HINT : '');
        back_to('watch.php' . url(['w' => $wl['code']]), $msg);
    }
    case 'wl_note': {           // edit the remark of a stock in a list
        $wl = list_by_code((string)($_POST['w'] ?? ''));
        $sid = (int)($_POST['sid'] ?? 0);
        if ($wl && $sid) {
            $n = mb_substr(trim((string)($_POST['note'] ?? '')), 0, 255);
            q('UPDATE watchlist_item SET note = ? WHERE watchlist_id = ? AND security_id = ? AND removed_on IS NULL', [$n === '' ? null : $n, (int)$wl['watchlist_id'], $sid]);
            back_to('watch.php' . url(['w' => $wl['code']]), 'Remark ' . ($n === '' ? 'removed' : 'saved') . '.');
        }
        back_to('watch.php');
    }
    case 'remove': {
        $wl = list_by_code((string)($_POST['w'] ?? ''));
        $sid = (int)($_POST['sid'] ?? 0);
        if ($wl && $sid) {
            q('UPDATE watchlist_item SET removed_on = CURDATE() WHERE watchlist_id = ? AND security_id = ? AND removed_on IS NULL',
                [(int)$wl['watchlist_id'], $sid]);
            $sym = q1('SELECT symbol FROM security WHERE security_id = ?', [$sid]);
            back_to('watch.php' . url(['w' => $wl['code']]), "$sym removed from {$wl['name']}.");
        }
        back_to('watch.php');
    }
    case 'create': {
        $kind = ($_POST['kind'] ?? '') === 'IPO' ? 'IPO' : 'MANUAL';
        $years = max(1, min(15, (int)($_POST['years'] ?? 3)));
        $sme = !empty($_POST['sme']);
        $name = trim((string)($_POST['name'] ?? ''));
        if ($name === '') $name = $kind === 'IPO' ? "IPOs, last $years years" . ($sme ? ' (incl. SME)' : '') : 'My list';
        $name = mb_substr($name, 0, 80);
        if ($kind === 'IPO') {
            $same = q1("SELECT code FROM watchlist WHERE kind = 'IPO' AND active = 1 AND ipo_years = ? AND ipo_sme = ?", [$years, (int)$sme]);
            if ($same) back_to('watch.php' . url(['w' => $same]), 'That IPO list already exists.');
        }
        $code = unique_code($name, $kind, $years, $sme);
        q('INSERT INTO watchlist (code, name, kind, ipo_years, ipo_sme) VALUES (?, ?, ?, ?, ?)',
            [$code, $name, $kind, $kind === 'IPO' ? $years : null, (int)($kind === 'IPO' && $sme)]);
        $msg = "Created $name.";
        if ($kind === 'IPO') {
            $res = fill_ipo(list_by_code($code));
            $msg .= $res === null ? ' The NSE stock list is not loaded yet: run market master, then reload.'
                : " {$res[0]} stocks listed since " . date('j M Y', strtotime("-$years years")) . '. ' . LOAD_HINT;
        }
        back_to('watch.php' . url(['w' => $code]), $msg);
    }
    case 'refresh': {
        $wl = list_by_code((string)($_POST['w'] ?? ''));
        if (!$wl || $wl['kind'] !== 'IPO') back_to('watch.php');
        $res = fill_ipo($wl);
        back_to('watch.php' . url(['w' => $wl['code']]), $res === null ? 'The NSE stock list is not loaded yet: run market master.'
            : "{$res[0]} stocks, {$res[1]} joined, {$res[2]} left." . ($res[1] ? ' ' . LOAD_HINT : ''));
    }
    case 'drop': {
        $wl = list_by_code((string)($_POST['w'] ?? ''));
        if ($wl) {
            q('DELETE FROM watchlist_item WHERE watchlist_id = ?', [(int)$wl['watchlist_id']]);
            q('DELETE FROM watchlist WHERE watchlist_id = ?', [(int)$wl['watchlist_id']]);
            back_to('watch.php', "Deleted {$wl['name']}. Prices already loaded stay in the database.");
        }
        back_to('watch.php');
    }
}
back_to('watch.php');
