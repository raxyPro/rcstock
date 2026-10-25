<?php
// Report: every trade created in the journal (Journal page / Trade button), with filters, totals and CSV.
declare(strict_types=1);
if (!defined('RC_REPORTS')) { http_response_code(404); exit; }
require_once dirname(__DIR__) . '/journal_lib.php';

const TR_STATUS = ['' => 'All', 'OPEN' => 'Open', 'PLANNED' => 'Planned', 'CLOSED' => 'Closed', 'CANCELLED' => 'Cancelled'];
const TR_DATES = ['created' => 'Created on', 'entry' => 'Entry date', 'exit' => 'Exit date'];

function tr_params(): array
{
    $st = array_key_exists($_GET['st'] ?? '', TR_STATUS) ? (string)($_GET['st'] ?? '') : '';
    $by = array_key_exists($_GET['by'] ?? '', TR_DATES) ? $_GET['by'] : 'created';
    $from = preg_match('/^\d{4}-\d{2}-\d{2}$/', $_GET['from'] ?? '') ? $_GET['from'] : '';
    $to = preg_match('/^\d{4}-\d{2}-\d{2}$/', $_GET['to'] ?? '') ? $_GET['to'] : '';
    $sym = strtoupper(trim((string)($_GET['sym'] ?? '')));
    return compact('st', 'by', 'from', 'to', 'sym');
}

function tr_rows(array $P): array
{
    if (!journal_ready()) return [];
    journal_settle();
    $rows = journal_trades($P['st'] ?: null);
    $field = ['created' => 'created_at', 'entry' => 'entry_date', 'exit' => 'exit_date'][$P['by']];
    usort($rows, fn($a, $b) => [$b['created_at'], (int)$b['trade_id']] <=> [$a['created_at'], (int)$a['trade_id']]);   // newest first
    return array_values(array_filter($rows, function ($t) use ($P, $field) {
        $d = $t[$field] ? substr((string)$t[$field], 0, 10) : null;
        if ($P['from'] !== '' && ($d === null || $d < $P['from'])) return false;
        if ($P['to'] !== '' && ($d === null || $d > $P['to'])) return false;
        if ($P['sym'] !== '' && !str_contains($t['symbol'], $P['sym'])) return false;
        return true;
    }));
}

function tr_url(array $P, array $over = []): string
{
    return 'reports.php' . url(array_merge(['r' => 'trades', 'st' => $P['st'], 'by' => $P['by'] === 'created' ? null : $P['by'],
        'from' => $P['from'], 'to' => $P['to'], 'sym' => $P['sym']], $over));
}

return [
    'csv' => function (): array {
        $P = tr_params();
        $out = [['Trade', 'Created', 'Symbol', 'Exchange', 'Name', 'Status', 'Amount', 'Entry date', 'Entry price', 'Qty', 'Invested',
                 'Stop loss', 'Target', 'Last / exit date', 'Last / exit price', 'Value', 'P&L', 'P&L %', 'R', 'Days', 'Why in', 'Why out']];
        foreach (tr_rows($P) as $t) {
            $f = fn($v, $dp = 2) => $v === null ? '' : round((float)$v, $dp);
            $out[] = [(int)$t['trade_id'], $t['created_at'], $t['symbol'], $t['exchange'], $t['name'], $t['status'], $f($t['amount']),
                $t['entry_date'], $f($t['entry_price']), $t['qty'], $f($t['invested']), $f($t['stop_loss']), $f($t['target']),
                $t['status'] === 'CLOSED' ? $t['exit_date'] : $t['ltp_date'],
                $t['status'] === 'CLOSED' ? $f($t['exit_price']) : $f($t['ltp']),
                $f($t['value']), $f($t['pnl']), $f($t['pnl_pct']), $f($t['r_now']), $t['days'], $t['entry_reason'], $t['exit_reason']];
        }
        return $out;
    },

    'render' => function (): string {
        if (!journal_ready()) return '<p class="empty">The journal is not set up yet: run <code>market init-db</code>.</p>';
        $P = tr_params();
        $rows = tr_rows($P);
        $by = [];
        foreach ($rows as $t) $by[$t['status']][] = $t;
        $open = $by['OPEN'] ?? [];
        $closed = $by['CLOSED'] ?? [];
        $st = journal_stats($open, $closed);
        $total = array_sum(array_map(fn($t) => $t['pnl'] ?? 0, array_merge($open, $closed)));
        ob_start(); ?>
<section class="rep-head">
  <div>
    <h1>Trades</h1>
    <p class="rule">Every trade created in the journal (the <b>Trade</b> button on a stock page or <b>New trade</b> on the
      <a href="journal.php">Journal</a> page). Open trades are valued at the last close; P&amp;L uses whole shares and ignores brokerage and taxes.</p>
  </div>
  <form method="get" class="rep-controls">
    <input type="hidden" name="r" value="trades">
    <label>Status <select name="st" onchange="this.form.submit()"><?php foreach (TR_STATUS as $k => $v): ?><option value="<?= h($k) ?>"<?= $k === $P['st'] ? ' selected' : '' ?>><?= h($v) ?></option><?php endforeach; ?></select></label>
    <label>Date <select name="by"><?php foreach (TR_DATES as $k => $v): ?><option value="<?= h($k) ?>"<?= $k === $P['by'] ? ' selected' : '' ?>><?= h($v) ?></option><?php endforeach; ?></select></label>
    <label>From <input type="date" name="from" value="<?= h($P['from']) ?>"></label>
    <label>To <input type="date" name="to" value="<?= h($P['to']) ?>"></label>
    <label>Stock <input type="text" name="sym" value="<?= h($P['sym']) ?>" placeholder="any" size="9"></label>
    <button type="submit" class="btn">Show</button>
    <?php if ($P['from'] !== '' || $P['to'] !== '' || $P['sym'] !== '' || $P['st'] !== ''): ?><a href="reports.php?r=trades">Clear</a><?php endif; ?>
    <a class="btn" href="<?= h(tr_url($P, ['csv' => 1])) ?>">Download CSV</a>
  </form>
</section>

<section class="jr-stats" aria-label="Totals">
  <dl>
    <div><dt>Trades</dt><dd><?= count($rows) ?></dd></div>
    <?php foreach (['OPEN' => 'Open', 'PLANNED' => 'Planned', 'CLOSED' => 'Closed', 'CANCELLED' => 'Cancelled'] as $k => $v): ?>
      <div><dt><?= $v ?></dt><dd><?= count($by[$k] ?? []) ?></dd></div>
    <?php endforeach; ?>
    <div><dt>Total P&amp;L</dt><dd class="<?= tone($total) ?>"><?= signed_money($total) ?></dd></div>
  </dl>
  <dl>
    <div><dt>Open P&amp;L</dt><dd class="<?= tone($st['unreal']) ?>"><?= signed_money($st['unreal']) ?><span class="sub"><?= pct($st['unreal_pct'], 1) ?></span></dd></div>
    <div><dt>Booked P&amp;L</dt><dd class="<?= tone($st['realised']) ?>"><?= signed_money($st['realised']) ?></dd></div>
    <div><dt>Win rate</dt><dd><?= $st['win_rate'] === null ? '–' : number_format($st['win_rate'], 0) . '%' ?></dd></div>
    <div><dt>Avg win / loss</dt><dd><span class="up"><?= pct($st['avg_win'], 1) ?></span> / <span class="down"><?= pct($st['avg_loss'], 1) ?></span></dd></div>
    <div><dt>Avg days held</dt><dd><?= $st['avg_days'] === null ? '–' : number_format($st['avg_days'], 0) ?></dd></div>
  </dl>
</section>

<?php if (!$rows): ?>
  <p class="empty">No trades<?= $P['st'] !== '' || $P['from'] !== '' || $P['to'] !== '' || $P['sym'] !== '' ? ' match these filters' : ' yet' ?>.</p>
<?php else: ?>
<div class="scroll">
<table class="jr">
  <thead><tr>
    <th scope="col">Created</th><th scope="col">Stock</th><th scope="col">Status</th>
    <th scope="col">Entry</th><th class="n" scope="col">Qty</th><th class="n" scope="col">Invested</th>
    <th class="n" scope="col">Stop loss</th><th class="n" scope="col">Target</th>
    <th scope="col">Last / exit</th><th class="n" scope="col">P&amp;L</th><th class="n" scope="col">R</th><th class="n" scope="col">Days</th>
    <th scope="col">Why in</th><th scope="col">Why out</th>
  </tr></thead>
  <tbody>
  <?php foreach ($rows as $t): $isClosed = $t['status'] === 'CLOSED'; ?>
    <tr class="<?= $t['sl_hit'] ? 'hit-sl' : ($t['tgt_hit'] ? 'hit-tgt' : '') ?>">
      <td class="dt"><?= h(date('j M y', strtotime($t['created_at']))) ?><span class="sub"><?= h(date('H:i', strtotime($t['created_at']))) ?></span></td>
      <td class="sym"><a href="<?= h(stock_url($t['symbol'], $t['exchange'])) ?>"><?= h($t['symbol']) ?></a><?= sym_actions($t['symbol'], null, $t['name'], true, $t['exchange']) ?>
        <span class="ind"><?= h($t['industry'] ?: $t['name']) ?></span></td>
      <td><span class="stbadge st-<?= strtolower(h($t['status'])) ?>"><?= h(ucfirst(strtolower($t['status']))) ?></span>
        <?php if ($t['sl_hit']): ?><span class="flag sl">SL hit <?= h(nice_date($t['sl_hit'], 'j M')) ?></span><?php endif; ?>
        <?php if ($t['tgt_hit']): ?><span class="flag tgt">Target hit <?= h(nice_date($t['tgt_hit'], 'j M')) ?></span><?php endif; ?></td>
      <td class="dt"><?= h(nice_date($t['entry_date'], 'j M y')) ?><span class="sub"><?= $t['entry_price'] === null ? 'at the open' : '@ ' . num($t['entry_price']) ?></span></td>
      <td class="n"><?= $t['qty'] ? number_format((int)$t['qty']) : '–' ?></td>
      <td class="n"><?= money($t['invested'] ?? $t['amount']) ?></td>
      <td class="n"><?= num($t['stop_loss']) ?></td>
      <td class="n"><?= num($t['target']) ?></td>
      <td class="dt"><?php if ($isClosed): ?><?= h(nice_date($t['exit_date'], 'j M y')) ?><span class="sub">@ <?= num($t['exit_price']) ?></span>
        <?php elseif ($t['ltp'] !== null): ?>last <?= num($t['ltp']) ?><span class="sub"><?= h(nice_date($t['ltp_date'], 'j M')) ?></span><?php else: ?>–<?php endif; ?></td>
      <td class="n strong <?= tone($t['pnl']) ?>"><?= signed_money($t['pnl']) ?><span class="sub <?= tone($t['pnl_pct']) ?>"><?= pct($t['pnl_pct'], 1) ?></span></td>
      <td class="n <?= tone($t['r_now']) ?>"><?= $t['r_now'] === null ? '–' : number_format($t['r_now'], 1) . 'R' ?></td>
      <td class="n"><?= $t['days'] ?? '–' ?></td>
      <td class="why"><?= h($t['entry_reason'] ?? '') ?></td>
      <td class="why"><?= h($t['exit_reason'] ?? '') ?></td>
    </tr>
  <?php endforeach; ?>
  </tbody>
</table>
</div>
<?php endif; ?>
<p class="foot-note">Manage trades (move the stop loss / target, close, history) on the <a href="journal.php">Journal</a> page.</p>
<?php
        return ob_get_clean();
    },
];
