<?php
// Trade journal + stock notes module: form actions (POST), included by act.php for act = note_* / trade_*.
// Expects act.php's helpers: back_to(), and lib.php loaded.
declare(strict_types=1);
require_once __DIR__ . '/journal_lib.php';

if (!journal_ready()) back_to('journal.php', 'The journal tables are missing: run market init-db once.');

$sid = (int)($_POST['sid'] ?? 0);
$tid = (int)($_POST['tid'] ?? 0);
$text = fn(string $k, int $max = 5000) => mb_substr(trim((string)($_POST[$k] ?? '')), 0, $max);
$numv = function (string $k): ?float {
    $v = str_replace([',', '₹', ' '], '', (string)($_POST[$k] ?? ''));
    return $v === '' || !is_numeric($v) ? null : (float)$v;
};
$datev = function (string $k): ?string {
    $v = (string)($_POST[$k] ?? '');
    return preg_match('/^\d{4}-\d{2}-\d{2}$/', $v) ? $v : null;
};
if (!$sid && trim((string)($_POST['sym'] ?? '')) !== '') {     // journal page: stock typed in
    $hit = resolve_stock((string)$_POST['sym']);
    if (!$hit) back_to('journal.php', 'No NSE or BSE stock ' . strtoupper(trim((string)$_POST['sym'])) . '.');
    $sid = $hit[0];
    if (!q1('SELECT 1 FROM v_universe WHERE security_id = ?', [$sid])) wl_put(searched_list_id(), $sid, 'search');  // so its prices load
}
$trade = $tid ? (q('SELECT t.*, s.symbol FROM journal_trade t JOIN security s USING (security_id) WHERE trade_id = ?', [$tid])[0] ?? null) : null;
$sym = $sid ? q1('SELECT symbol FROM security WHERE security_id = ?', [$sid]) : ($trade['symbol'] ?? null);

switch ($act) {
    // ---------------------------------------------------------------- notes
    case 'note_add':
        $note = $text('note');
        if (!$sid || $note === '') back_to('journal.php', 'Write something first.');
        q('INSERT INTO stock_note (security_id, note) VALUES (?, ?)', [$sid, $note]);
        back_to('journal.php', "Note saved for $sym.");
    case 'note_edit':
        $nid = (int)($_POST['nid'] ?? 0);
        $note = $text('note');
        if ($nid && $note !== '') q('UPDATE stock_note SET note = ?, updated_at = NOW() WHERE note_id = ?', [$note, $nid]);
        back_to('journal.php', 'Note updated.');
    case 'note_delete':
        q('DELETE FROM stock_note WHERE note_id = ?', [(int)($_POST['nid'] ?? 0)]);
        back_to('journal.php', 'Note deleted.');

    // ---------------------------------------------------------------- trades
    case 'trade_new': {
        $amount = $numv('amount');
        $date = $datev('entry_date') ?? date('Y-m-d');
        $price = $numv('entry_price');
        $sl = $numv('stop_loss');
        $tgt = $numv('target');
        $why = $text('entry_reason');
        if (!$sid || !$amount || $amount <= 0) back_to('journal.php', 'Enter the amount to invest.');
        if ($price === null) {          // default: the open of the entry day (or the next trading day)
            $c = q('SELECT trade_date, open FROM price_daily WHERE security_id = ? AND trade_date >= ? ORDER BY trade_date LIMIT 1', [$sid, $date])[0] ?? null;
            if ($c) { $date = $c['trade_date']; $price = (float)$c['open']; }
        }
        if ($price !== null) {
            if ($sl !== null && $sl >= $price) back_to('journal.php', 'The stop loss must be below the entry price ' . num($price) . '.');
            if ($tgt !== null && $tgt <= $price) back_to('journal.php', 'The target must be above the entry price ' . num($price) . '.');
            $qty = (int)floor($amount / $price);
            if ($qty < 1) back_to('journal.php', money($amount) . ' buys less than one share at ' . num($price) . '.');
        }
        $status = $price === null ? 'PLANNED' : 'OPEN';
        q('INSERT INTO journal_trade (security_id, status, amount, entry_date, entry_price, qty, stop_loss, target, entry_reason)
           VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)', [$sid, $status, $amount, $date, $price, $price === null ? null : $qty, $sl, $tgt, $why ?: null]);
        $new = (int)db()->lastInsertId();
        $plan = 'Stop loss ' . ($sl === null ? 'none' : num($sl)) . ', target ' . ($tgt === null ? 'none' : num($tgt));
        if ($status === 'OPEN') {
            journal_event($new, $date, 'OPEN', "Bought $qty at " . num($price) . " ($plan)" . ($why ? ". Why: $why" : ''));
            $msg = "Trade opened: $qty $sym at " . num($price) . ' on ' . nice_date($date, 'j M Y') . '.';
        } else {
            journal_event($new, $date, 'PLAN', 'Buy ' . money($amount) . " at the open of " . nice_date($date, 'j M Y') . " ($plan)" . ($why ? ". Why: $why" : ''));
            $msg = "Trade planned: $sym will be bought at the open of " . nice_date($date, 'j M Y') . ' once that day\'s prices are loaded.';
        }
        back_to('journal.php', $msg);
    }
    case 'trade_adjust': {
        if (!$trade || !in_array($trade['status'], ['OPEN', 'PLANNED'], true)) back_to('journal.php', 'That trade is not open.');
        $sl = $numv('stop_loss');
        $tgt = $numv('target');
        $note = $text('note');
        $chg = [];
        if ($sl !== (($trade['stop_loss'] === null) ? null : (float)$trade['stop_loss'])) $chg[] = 'stop loss ' . ($trade['stop_loss'] === null ? 'none' : num($trade['stop_loss'])) . ' → ' . ($sl === null ? 'none' : num($sl));
        if ($tgt !== (($trade['target'] === null) ? null : (float)$trade['target'])) $chg[] = 'target ' . ($trade['target'] === null ? 'none' : num($trade['target'])) . ' → ' . ($tgt === null ? 'none' : num($tgt));
        if ($chg) {
            q('UPDATE journal_trade SET stop_loss = ?, target = ? WHERE trade_id = ?', [$sl, $tgt, $tid]);
            journal_event($tid, date('Y-m-d'), 'ADJUST', ucfirst(implode(', ', $chg)) . ($note !== '' ? ". $note" : ''));
        } elseif ($note !== '') {
            journal_event($tid, date('Y-m-d'), 'NOTE', $note);
        }
        back_to('journal.php', $chg ? "{$trade['symbol']}: " . implode(', ', $chg) . '.' : ($note !== '' ? 'Note added.' : 'Nothing changed.'));
    }
    case 'trade_close': {
        if (!$trade || $trade['status'] !== 'OPEN') back_to('journal.php', 'That trade is not open.');
        $why = $text('exit_reason');
        if ($why === '') back_to('journal.php', 'Give a reason for closing the trade.');
        $date = $datev('exit_date') ?? (latest_date() ?? date('Y-m-d'));
        if ($date < $trade['entry_date']) back_to('journal.php', 'The exit date is before the entry date.');
        $basis = (string)($_POST['basis'] ?? 'close');
        $price = match ($basis) {
            'sl' => $trade['stop_loss'] === null ? null : (float)$trade['stop_loss'],
            'target' => $trade['target'] === null ? null : (float)$trade['target'],
            'price' => $numv('exit_price'),
            default => ($c = q1('SELECT close FROM price_daily WHERE security_id = ? AND trade_date <= ? ORDER BY trade_date DESC LIMIT 1',
                [$trade['security_id'], $date])) === null ? null : (float)$c,
        };
        if ($price === null || $price <= 0) back_to('journal.php', 'No exit price: choose one or type it in.');
        q("UPDATE journal_trade SET status = 'CLOSED', exit_date = ?, exit_price = ?, exit_reason = ? WHERE trade_id = ?", [$date, $price, $why, $tid]);
        $pnl = ($price - (float)$trade['entry_price']) * (int)$trade['qty'];
        journal_event($tid, $date, 'CLOSE', 'Sold ' . (int)$trade['qty'] . ' at ' . num($price) . ' (' . signed_money($pnl) . ', '
            . pct(($price / (float)$trade['entry_price'] - 1) * 100, 1) . "). Why: $why");
        back_to('journal.php', "{$trade['symbol']} closed at " . num($price) . ': ' . signed_money($pnl) . '.');
    }
    case 'trade_cancel':
        if ($trade && $trade['status'] === 'PLANNED') {
            q("UPDATE journal_trade SET status = 'CANCELLED' WHERE trade_id = ?", [$tid]);
            journal_event($tid, date('Y-m-d'), 'CANCEL', $text('note') ?: 'Plan cancelled');
        }
        back_to('journal.php', 'Plan cancelled.');
    case 'trade_delete':
        if ($trade) {
            q('DELETE FROM journal_event WHERE trade_id = ?', [$tid]);
            q('DELETE FROM journal_trade WHERE trade_id = ?', [$tid]);
        }
        back_to('journal.php', 'Trade deleted.');
}
back_to('journal.php');
