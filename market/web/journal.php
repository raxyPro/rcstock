<?php
// Trade journal: open trades with live P&L and stop-loss / target alerts, planned trades, closed trades, new trade.
declare(strict_types=1);
require __DIR__ . '/lib.php';
require __DIR__ . '/journal_lib.php';

if (!journal_ready()) fail_page('The journal is not set up yet', 'Run <code>market init-db</code> once, then reload this page.');
journal_settle();
$latest = latest_date();
$open = journal_trades('OPEN');
$planned = journal_trades('PLANNED');
$closed = journal_trades('CLOSED');
$st = journal_stats($open, $closed);
$events = journal_events_for(array_map(fn($t) => (int)$t['trade_id'], array_merge($open, $planned, $closed)));
$here = 'journal.php';

function event_list(array $evs): string
{
    if (!$evs) return '';
    $h = '<ol class="evs">';
    foreach ($evs as $e) {
        $h .= '<li><time>' . h(nice_date($e['event_date'], 'j M y')) . '</time><span class="k k-' . strtolower(h($e['kind'])) . '">'
            . h(ucfirst(strtolower($e['kind']))) . '</span><span>' . nl2br(h($e['detail'] ?? '')) . '</span></li>';
    }
    return $h . '</ol>';
}

function stock_cell(array $t, ?string $d = null): string
{
    return '<a href="' . h(stock_url($t['symbol'], $t['exchange'])) . '">' . h($t['symbol']) . '</a>'
        . sym_actions($t['symbol'], $d, $t['name'], true, $t['exchange'])
        . '<span class="ind">' . h($t['industry'] ?: $t['name']) . '</span>';
}
?><!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Trade journal | rcstock</title>
  <link rel="preconnect" href="https://fonts.googleapis.com">
  <link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
  <link href="https://fonts.googleapis.com/css2?family=Archivo:wdth,wght@62..125,300..800&display=swap" rel="stylesheet">
  <link rel="stylesheet" href="assets/style.css">
</head>
<body>
<header class="bar wrap">
  <a class="brand" href="./">rcstock market</a>
  <?= main_nav('journal') ?>
</header>
<main class="wrap journal">
  <?= flash() ?>
  <section class="jr-head">
    <div>
      <h1>Trade journal</h1>
      <p class="rule">Prices as of the close on <?= h(nice_date($latest)) ?>. Stop-loss and target alerts use each day's low and high since the entry day.</p>
    </div>
    <details class="new jr-new">
      <summary>New trade</summary>
      <div class="pop"><?= journal_trade_form(null, $here) ?></div>
    </details>
  </section>

  <section class="jr-stats" aria-label="Summary">
    <dl>
      <div><dt>Open trades</dt><dd><?= $st['open_n'] ?></dd></div>
      <div><dt>Invested</dt><dd><?= money($st['invested']) ?></dd></div>
      <div><dt>Value now</dt><dd><?= money($st['value']) ?></dd></div>
      <div><dt>Open P&amp;L</dt><dd class="<?= tone($st['unreal']) ?>"><?= signed_money($st['unreal']) ?><span class="sub"><?= pct($st['unreal_pct'], 1) ?></span></dd></div>
      <div><dt>Alerts</dt><dd class="<?= $st['alerts'] ? 'warn' : '' ?>"><?= $st['alerts'] ?></dd></div>
    </dl>
    <dl>
      <div><dt>Closed trades</dt><dd><?= $st['closed_n'] ?></dd></div>
      <div><dt>Booked P&amp;L</dt><dd class="<?= tone($st['realised']) ?>"><?= signed_money($st['realised']) ?></dd></div>
      <div><dt>Win rate</dt><dd><?= $st['win_rate'] === null ? '–' : number_format($st['win_rate'], 0) . '%' ?></dd></div>
      <div><dt>Avg win / loss</dt><dd><span class="up"><?= pct($st['avg_win'], 1) ?></span> / <span class="down"><?= pct($st['avg_loss'], 1) ?></span></dd></div>
      <div><dt>Avg days held</dt><dd><?= $st['avg_days'] === null ? '–' : number_format($st['avg_days'], 0) ?></dd></div>
    </dl>
  </section>

  <section aria-labelledby="h-open">
    <h2 id="h-open">Open trades</h2>
    <?php if (!$open): ?>
      <p class="empty">No open trades. Use <b>New trade</b> above, or the <b>Trade</b> button on any stock page.</p>
    <?php else: ?>
    <div class="scroll">
    <table class="jr">
      <thead><tr>
        <th scope="col">Stock</th><th scope="col">Bought</th><th class="n" scope="col">Qty</th><th class="n" scope="col">Invested</th>
        <th class="n" scope="col">Last</th><th class="n" scope="col">P&amp;L</th>
        <th class="n" scope="col" title="Profit in units of the initial risk (entry minus stop loss)">R</th>
        <th class="n" scope="col">Stop loss</th><th class="n" scope="col">Target</th>
        <th class="n" scope="col" title="Highest high and lowest low since the entry day">Range since entry</th>
        <th class="n" scope="col">Days</th><th scope="col"><span class="sr-only">Manage</span></th>
      </tr></thead>
      <tbody>
      <?php foreach ($open as $t): $tid = (int)$t['trade_id']; ?>
        <tr class="<?= $t['sl_hit'] ? 'hit-sl' : ($t['tgt_hit'] ? 'hit-tgt' : '') ?>">
          <td class="sym"><?= stock_cell($t) ?>
            <?php if ($t['sl_hit']): ?><span class="flag sl">Stop loss hit <?= h(nice_date($t['sl_hit'], 'j M')) ?></span><?php endif; ?>
            <?php if ($t['tgt_hit']): ?><span class="flag tgt">Target hit <?= h(nice_date($t['tgt_hit'], 'j M')) ?></span><?php endif; ?></td>
          <td class="dt"><?= h(nice_date($t['entry_date'], 'j M y')) ?><span class="sub">@ <?= num($t['entry_price']) ?></span></td>
          <td class="n"><?= number_format((int)$t['qty']) ?></td>
          <td class="n"><?= money($t['invested']) ?></td>
          <td class="n"><?= num($t['ltp']) ?><?php if ($t['ltp_date'] && $t['ltp_date'] !== $latest): ?><span class="sub"><?= h(nice_date($t['ltp_date'], 'j M')) ?></span><?php endif; ?></td>
          <td class="n strong <?= tone($t['pnl']) ?>"><?= signed_money($t['pnl']) ?><span class="sub <?= tone($t['pnl_pct']) ?>"><?= pct($t['pnl_pct'], 1) ?></span></td>
          <td class="n <?= tone($t['r_now']) ?>"><?= $t['r_now'] === null ? '–' : number_format($t['r_now'], 1) . 'R' ?></td>
          <td class="n"><?= num($t['stop_loss']) ?><span class="sub"><?= $t['to_sl'] === null ? '' : pct($t['to_sl'], 1) . ' away' ?></span></td>
          <td class="n"><?= num($t['target']) ?><span class="sub"><?= $t['to_tgt'] === null ? '' : pct($t['to_tgt'], 1) . ' away' ?><?= $t['rr'] ? ' · ' . number_format($t['rr'], 1) . 'R' : '' ?></span></td>
          <td class="n"><span class="up"><?= num($t['hi']) ?></span><span class="sub down"><?= num($t['lo']) ?></span></td>
          <td class="n"><?= $t['days'] ?? '–' ?></td>
          <td class="mg">
            <details class="manage">
              <summary class="btn">Manage</summary>
              <div class="pop">
                <button type="button" class="btn x" data-close>Close</button>
                <h3><?= h($t['symbol']) ?>: adjust</h3>
                <form method="post" action="act.php" class="row-form">
                  <input type="hidden" name="act" value="trade_adjust"><input type="hidden" name="tid" value="<?= $tid ?>">
                  <label>Stop loss <input type="number" step="any" name="stop_loss" value="<?= h(plain_num($t['stop_loss'])) ?>"></label>
                  <label>Target <input type="number" step="any" name="target" value="<?= h(plain_num($t['target'])) ?>"></label>
                  <label class="wide">Note <input type="text" name="note" placeholder="Why the change, or a daily note"></label>
                  <button type="submit" class="btn">Save</button>
                </form>
                <h3>Close the trade</h3>
                <form method="post" action="act.php" class="row-form">
                  <input type="hidden" name="act" value="trade_close"><input type="hidden" name="tid" value="<?= $tid ?>">
                  <label>Exit date <input type="date" name="exit_date" value="<?= h($t['sl_hit'] ?: ($t['tgt_hit'] ?: ($t['ltp_date'] ?? $latest))) ?>" min="<?= h($t['entry_date']) ?>"></label>
                  <label>Exit price <select name="basis">
                    <option value="close">Close of that day</option>
                    <?php if ($t['stop_loss'] !== null): ?><option value="sl"<?= $t['sl_hit'] ? ' selected' : '' ?>>Stop loss <?= num($t['stop_loss']) ?></option><?php endif; ?>
                    <?php if ($t['target'] !== null): ?><option value="target"<?= !$t['sl_hit'] && $t['tgt_hit'] ? ' selected' : '' ?>>Target <?= num($t['target']) ?></option><?php endif; ?>
                    <option value="price">Price below</option>
                  </select></label>
                  <label>Price <input type="number" step="any" name="exit_price" placeholder="if “Price below”"></label>
                  <label class="wide">Why I am closing <textarea name="exit_reason" rows="2" required placeholder="Stop loss hit, target reached, setup failed..."></textarea></label>
                  <button type="submit" class="btn primary">Close trade</button>
                </form>
                <?php if (!empty($t['entry_reason'])): ?><h3>Why I entered</h3><p class="why"><?= nl2br(h($t['entry_reason'])) ?></p><?php endif; ?>
                <h3>History</h3><?= event_list($events[$tid] ?? []) ?>
                <details class="danger"><summary>Delete this trade</summary>
                  <form method="post" action="act.php"><input type="hidden" name="act" value="trade_delete"><input type="hidden" name="tid" value="<?= $tid ?>">
                    <p>For mistakes only: removes the trade and its history.</p><button type="submit" class="btn warn">Delete</button></form></details>
              </div>
            </details>
          </td>
        </tr>
      <?php endforeach; ?>
      </tbody>
    </table>
    </div>
    <?php endif; ?>
  </section>

  <?php if ($planned): ?>
  <section aria-labelledby="h-plan">
    <h2 id="h-plan">Planned</h2>
    <p class="note">Bought at the open of the entry day once that day's prices are loaded (<code>market all</code> / <code>market daily</code>).</p>
    <div class="scroll">
    <table class="jr">
      <thead><tr><th scope="col">Stock</th><th scope="col">Buy at the open of</th><th class="n" scope="col">Amount</th>
        <th class="n" scope="col">Stop loss</th><th class="n" scope="col">Target</th><th scope="col">Why</th><th scope="col"></th></tr></thead>
      <tbody>
      <?php foreach ($planned as $t): ?>
        <tr>
          <td class="sym"><?= stock_cell($t) ?></td>
          <td class="dt"><?= h(nice_date($t['entry_date'], 'D j M y')) ?></td>
          <td class="n"><?= money($t['amount']) ?></td>
          <td class="n"><?= num($t['stop_loss']) ?></td>
          <td class="n"><?= num($t['target']) ?></td>
          <td class="why"><?= h($t['entry_reason'] ?? '') ?></td>
          <td class="mg"><form method="post" action="act.php"><input type="hidden" name="act" value="trade_cancel"><input type="hidden" name="tid" value="<?= (int)$t['trade_id'] ?>">
            <button type="submit" class="btn">Cancel plan</button></form></td>
        </tr>
      <?php endforeach; ?>
      </tbody>
    </table>
    </div>
  </section>
  <?php endif; ?>

  <section aria-labelledby="h-closed">
    <h2 id="h-closed">Closed trades</h2>
    <?php if (!$closed): ?><p class="empty">No closed trades yet.</p><?php else: ?>
    <div class="scroll">
    <table class="jr">
      <thead><tr><th scope="col">Stock</th><th scope="col">Bought</th><th scope="col">Sold</th><th class="n" scope="col">Qty</th>
        <th class="n" scope="col">P&amp;L</th><th class="n" scope="col">R</th><th class="n" scope="col">Days</th>
        <th scope="col">Why in</th><th scope="col">Why out</th><th scope="col"></th></tr></thead>
      <tbody>
      <?php foreach ($closed as $t): $tid = (int)$t['trade_id']; ?>
        <tr>
          <td class="sym"><?= stock_cell($t) ?></td>
          <td class="dt"><?= h(nice_date($t['entry_date'], 'j M y')) ?><span class="sub">@ <?= num($t['entry_price']) ?></span></td>
          <td class="dt"><?= h(nice_date($t['exit_date'], 'j M y')) ?><span class="sub">@ <?= num($t['exit_price']) ?></span></td>
          <td class="n"><?= number_format((int)$t['qty']) ?></td>
          <td class="n strong <?= tone($t['pnl']) ?>"><?= signed_money($t['pnl']) ?><span class="sub <?= tone($t['pnl_pct']) ?>"><?= pct($t['pnl_pct'], 1) ?></span></td>
          <td class="n <?= tone($t['r_now']) ?>"><?= $t['r_now'] === null ? '–' : number_format($t['r_now'], 1) . 'R' ?></td>
          <td class="n"><?= $t['days'] ?? '–' ?></td>
          <td class="why"><?= h($t['entry_reason'] ?? '') ?></td>
          <td class="why"><?= h($t['exit_reason'] ?? '') ?></td>
          <td class="mg"><details class="manage"><summary class="btn">History</summary><div class="pop"><button type="button" class="btn x" data-close>Close</button><h3><?= h($t['symbol']) ?>: history</h3><?= event_list($events[$tid] ?? []) ?></div></details></td>
        </tr>
      <?php endforeach; ?>
      </tbody>
    </table>
    </div>
    <?php endif; ?>
  </section>
</main>
<footer class="wrap foot">P&amp;L uses whole shares (amount ÷ entry price, rounded down) and ignores brokerage and taxes. R = profit ÷ initial risk per share (entry − stop loss).</footer>
<?= page_scripts() ?>
</body>
</html>
