<?php
// Trade journal + stock notes module: data helpers. Pages: journal.php (manage trades), stock.php (notes, Trade button).
// Changes come in through journal_act.php (called from act.php). Long trades only.
//
// Trade life:  PLANNED (entry day not traded yet) -> OPEN (bought at that day's open, or the price you gave)
//              -> CLOSED (exit date, price, reason)  |  CANCELLED (a plan you dropped)
declare(strict_types=1);

function journal_ready(): bool
{
    return has_table('journal_trade') && has_table('stock_note');
}

/** Turn PLANNED trades into OPEN ones once their entry day has a candle (bought at that day's open). */
function journal_settle(): void
{
    if (!journal_ready()) return;
    foreach (q("SELECT trade_id, security_id, amount, entry_date FROM journal_trade WHERE status = 'PLANNED'") as $t) {
        $c = q('SELECT trade_date, open FROM price_daily WHERE security_id = ? AND trade_date >= ? ORDER BY trade_date LIMIT 1',
            [$t['security_id'], $t['entry_date']])[0] ?? null;
        if (!$c) continue;
        $qty = (int)floor((float)$t['amount'] / (float)$c['open']);
        if ($qty < 1) {
            q("UPDATE journal_trade SET status = 'CANCELLED' WHERE trade_id = ?", [$t['trade_id']]);
            journal_event((int)$t['trade_id'], $c['trade_date'], 'CANCEL', 'Amount buys less than one share at the open ' . num($c['open']));
            continue;
        }
        q("UPDATE journal_trade SET status = 'OPEN', entry_date = ?, entry_price = ?, qty = ? WHERE trade_id = ?",
            [$c['trade_date'], $c['open'], $qty, $t['trade_id']]);
        journal_event((int)$t['trade_id'], $c['trade_date'], 'OPEN', "Bought $qty at the open " . num($c['open']));
    }
}

function journal_event(int $tid, string $date, string $kind, string $detail): void
{
    q('INSERT INTO journal_event (trade_id, event_date, kind, detail) VALUES (?, ?, ?, ?)', [$tid, $date, $kind, $detail]);
}

/** Trades with live numbers. $status: OPEN | PLANNED | CLOSED | CANCELLED | null (all). $sid: one stock. */
function journal_trades(?string $status = null, ?int $sid = null, ?string $asof = null): array
{
    if (!journal_ready()) return [];
    $where = [];
    $p = [];
    if ($status) { $where[] = 't.status = ?'; $p[] = $status; }
    if ($sid) { $where[] = 't.security_id = ?'; $p[] = $sid; }
    $rows = q('SELECT t.*, s.symbol, s.exchange, s.name, s.industry FROM journal_trade t JOIN security s USING (security_id)'
        . ($where ? ' WHERE ' . implode(' AND ', $where) : '') . ' ORDER BY t.status = \'OPEN\' DESC, t.entry_date DESC, t.trade_id DESC', $p);
    $asof = $asof ?: latest_date();
    foreach ($rows as &$t) {
        $t['invested'] = $t['entry_price'] !== null && $t['qty'] ? (float)$t['entry_price'] * (int)$t['qty'] : null;
        $t['ltp'] = $t['ltp_date'] = null;
        $t['sl_hit'] = $t['tgt_hit'] = $t['hi'] = $t['lo'] = null;
        if ($t['status'] === 'OPEN' && $t['entry_price'] !== null) {
            $last = q('SELECT trade_date, close FROM price_daily WHERE security_id = ? AND trade_date <= ? ORDER BY trade_date DESC LIMIT 1',
                [$t['security_id'], $asof])[0] ?? null;
            if ($last && $last['trade_date'] >= $t['entry_date']) {     // no valuation before the entry day has prices
                $t['ltp'] = (float)$last['close']; $t['ltp_date'] = $last['trade_date'];
            }
            $ext = q('SELECT MAX(high) AS hi, MIN(low) AS lo FROM price_daily WHERE security_id = ? AND trade_date >= ? AND trade_date <= ?',
                [$t['security_id'], $t['entry_date'], $asof])[0];
            $t['hi'] = $ext['hi'] === null ? null : (float)$ext['hi'];
            $t['lo'] = $ext['lo'] === null ? null : (float)$ext['lo'];
            if ($t['stop_loss'] !== null) {
                $t['sl_hit'] = q1('SELECT MIN(trade_date) FROM price_daily WHERE security_id = ? AND trade_date >= ? AND trade_date <= ? AND low <= ?',
                    [$t['security_id'], $t['entry_date'], $asof, $t['stop_loss']]);
            }
            if ($t['target'] !== null) {
                $t['tgt_hit'] = q1('SELECT MIN(trade_date) FROM price_daily WHERE security_id = ? AND trade_date >= ? AND trade_date <= ? AND high >= ?',
                    [$t['security_id'], $t['entry_date'], $asof, $t['target']]);
            }
        }
        $px = $t['status'] === 'CLOSED' ? ($t['exit_price'] === null ? null : (float)$t['exit_price']) : $t['ltp'];
        $ep = $t['entry_price'] === null ? null : (float)$t['entry_price'];
        $t['value'] = ($px !== null && $t['qty']) ? $px * (int)$t['qty'] : null;
        $t['pnl'] = ($t['value'] !== null && $t['invested'] !== null) ? $t['value'] - $t['invested'] : null;
        $t['pnl_pct'] = ($px !== null && $ep) ? ($px / $ep - 1) * 100 : null;
        $t['to_sl'] = ($t['ltp'] !== null && $t['stop_loss'] !== null) ? ((float)$t['stop_loss'] / $t['ltp'] - 1) * 100 : null;
        $t['to_tgt'] = ($t['ltp'] !== null && $t['target'] !== null) ? ((float)$t['target'] / $t['ltp'] - 1) * 100 : null;
        $risk = ($ep !== null && $t['stop_loss'] !== null && $ep > (float)$t['stop_loss']) ? $ep - (float)$t['stop_loss'] : null;
        $t['r_now'] = ($risk && $px !== null) ? ($px - $ep) / $risk : null;            // profit in units of the initial risk
        $t['rr'] = ($risk && $t['target'] !== null) ? ((float)$t['target'] - $ep) / $risk : null;
        $end = $t['status'] === 'CLOSED' ? $t['exit_date'] : ($t['ltp_date'] ?? $t['entry_date']);
        $t['days'] = (in_array($t['status'], ['OPEN', 'CLOSED'], true) && $end) ? (int)round((strtotime($end) - strtotime($t['entry_date'])) / 86400) : null;
    }
    unset($t);
    return $rows;
}

function journal_events_for(array $tids): array
{
    if (!$tids) return [];
    $out = [];
    foreach (q('SELECT * FROM journal_event WHERE trade_id IN (' . implode(',', array_map('intval', $tids)) . ') ORDER BY event_id') as $e) {
        $out[(int)$e['trade_id']][] = $e;
    }
    return $out;
}

/** Summary numbers for open and closed trades. */
function journal_stats(array $open, array $closed): array
{
    $inv = array_sum(array_map(fn($t) => $t['invested'] ?? 0, $open));
    $val = array_sum(array_map(fn($t) => $t['value'] ?? ($t['invested'] ?? 0), $open));
    $wins = array_filter($closed, fn($t) => ($t['pnl'] ?? 0) > 0);
    $loss = array_filter($closed, fn($t) => ($t['pnl'] ?? 0) <= 0);
    $real = array_sum(array_map(fn($t) => $t['pnl'] ?? 0, $closed));
    $avg = fn(array $xs, string $k) => $xs ? array_sum(array_map(fn($t) => $t[$k] ?? 0, $xs)) / count($xs) : null;
    return [
        'open_n' => count($open), 'invested' => $inv, 'value' => $val, 'unreal' => $val - $inv,
        'unreal_pct' => $inv ? ($val / $inv - 1) * 100 : null,
        'closed_n' => count($closed), 'realised' => $real, 'win_rate' => $closed ? 100 * count($wins) / count($closed) : null,
        'avg_win' => $avg($wins, 'pnl_pct'), 'avg_loss' => $avg($loss, 'pnl_pct'),
        'avg_days' => $avg($closed, 'days'),
        'alerts' => count(array_filter($open, fn($t) => $t['sl_hit'] || $t['tgt_hit'])),
    ];
}

/** Rupees with Indian digit grouping: ₹1,46,525. */
function money($v, int $dp = 0): string
{
    if ($v === null) return '–';
    $v = (float)$v;
    $s = number_format(abs($v), $dp, '.', '');
    [$int, $dec] = array_pad(explode('.', $s), 2, null);
    if (strlen($int) > 3) {
        $head = substr($int, 0, -3);
        $int = preg_replace('/\B(?=(\d{2})+$)/', ',', $head) . ',' . substr($int, -3);
    }
    return ($v < 0 ? '−' : '') . '₹' . $int . ($dec !== null ? '.' . $dec : '');
}

/** 100.0000 -> "100", 12.5000 -> "12.5" (form values). */
function plain_num($v): string
{
    return $v === null ? '' : rtrim(rtrim(number_format((float)$v, 4, '.', ''), '0'), '.');
}

function signed_money($v): string
{
    if ($v === null) return '–';
    return ((float)$v > 0 ? '+' : '') . money($v);
}

/** Notes for one stock, newest first. */
function stock_notes(int $sid): array
{
    return has_table('stock_note') ? q('SELECT * FROM stock_note WHERE security_id = ? ORDER BY created_at DESC, note_id DESC', [$sid]) : [];
}

/** Next trading day: the first weekday after the last day with prices, and not before today.
 *  (NSE holidays aren't known here: a planned trade simply opens on the next day that has prices.) */
function next_trading_day(): string
{
    $last = latest_date() ?? date('Y-m-d', strtotime('-1 day'));
    $d = strtotime($last . ' +1 day');
    while ((int)date('N', $d) >= 6) $d = strtotime('+1 day', $d);
    $today = strtotime(date('Y-m-d'));
    if ($d < $today) {                       // prices are behind: start from today
        $d = $today;
        while ((int)date('N', $d) >= 6) $d = strtotime('+1 day', $d);
    }
    return date('Y-m-d', $d);
}

/** "New trade" form. With $sec the stock is fixed (stock page); without it you type the symbol (journal page). */
function journal_trade_form(?array $sec, string $back, ?string $defaultDate = null): string
{
    $date = $defaultDate ?: next_trading_day();
    $last = $sec ? q('SELECT trade_date, open, close FROM price_daily WHERE security_id = ? ORDER BY trade_date DESC LIMIT 1', [$sec['security_id']])[0] ?? null : null;
    $h = '<form method="post" action="act.php" class="tradeform">'
        . '<input type="hidden" name="act" value="trade_new"><input type="hidden" name="back" value="' . h($back) . '">';
    $h .= $sec
        ? '<input type="hidden" name="sid" value="' . (int)$sec['security_id'] . '">'
        : '<label>Stock <input type="text" name="sym" required placeholder="TCS or BSE:WPIL" autocomplete="off"></label>';
    $h .= '<label>Amount to invest (₹) <input type="number" name="amount" min="1" step="any" required value="100000"></label>'
        . '<label>Buy on <input type="date" name="entry_date" value="' . h($date) . '"></label>'
        . '<label>Buy price <input type="number" name="entry_price" min="0" step="any" placeholder="open of that day"></label>'
        . '<label>Stop loss <input type="number" name="stop_loss" min="0" step="any"' . ($last ? ' placeholder="below ' . h(num($last['close'])) . '"' : '') . '></label>'
        . '<label>Target <input type="number" name="target" min="0" step="any"' . ($last ? ' placeholder="above ' . h(num($last['close'])) . '"' : '') . '></label>'
        . '<label class="wide">Why I am entering <textarea name="entry_reason" rows="3" placeholder="Setup, scan, news, plan..." data-focus></textarea></label>'
        . '<p class="hint wide">Leave the buy price empty to buy at the <b>open</b> of that day (or the next trading day). '
        . 'For a future day the trade waits as <i>planned</i> and opens once that day\'s prices are loaded. '
        . 'Quantity = whole shares the amount buys.' . ($last ? ' Last close ' . h(num($last['close'])) . ' on ' . h(nice_date($last['trade_date'], 'j M')) . '.' : '') . '</p>'
        . '<button type="submit" class="btn primary">Enter trade</button></form>';
    return $h;
}
