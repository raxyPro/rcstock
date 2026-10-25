<?php
// Clients: everyone whose portfolios you manage (yourself, family, clients) with their totals.
declare(strict_types=1);
require __DIR__ . '/lib.php';
folio_ready();

$d = asof();
$showArchived = isset($_GET['archived']);
$clients = q('SELECT c.*, (SELECT COUNT(*) FROM folio_portfolio p WHERE p.client_id = c.client_id AND p.active = 1) AS pfs,
                     (SELECT MAX(r.sent_at) FROM folio_report r WHERE r.client_id = c.client_id AND r.status = \'SENT\') AS last_sent
              FROM folio_client c WHERE c.active = ? ORDER BY FIELD(c.relation, \'SELF\', \'FAMILY\', \'CLIENT\'), c.name', [$showArchived ? 0 : 1]);
$all = ['invested' => 0.0, 'value' => 0.0, 'pnl' => 0.0, 'day' => 0.0, 'unpriced' => 0];
foreach ($clients as &$c) {
    $pids = array_column(portfolios_of((int)$c['client_id']), 'portfolio_id');
    $v = $pids ? valuation($pids, $d) : null;
    $c['v'] = $v ? $v['tot'] : null;
    $c['n_assets'] = $v ? count($v['assets']) : 0;
    if ($v) {
        $all['invested'] += $v['tot']['priced_invested'];
        $all['value'] += $v['tot']['value'];
        $all['day'] += $v['tot']['day'];
        $all['unpriced'] += $v['tot']['unpriced'];
    }
}
unset($c);
$all['pnl'] = $all['value'] - $all['invested'];
$waitingStocks = (int)q1("SELECT COUNT(DISTINCT h.security_id) FROM folio_holding h WHERE h.asset_type = 'EQ'
                          AND NOT EXISTS (SELECT 1 FROM price_daily p WHERE p.security_id = h.security_id)");

echo folio_head('Clients');
echo folio_nav('clients');
?>
<main class="wrap">
  <section class="fhead">
    <div>
      <h1>Clients</h1>
      <p class="facts">
        <span>Managed <b><?= money($all['value']) ?></b></span>
        <span>Invested <b><?= money($all['invested']) ?></b></span>
        <span>Gain <b class="<?= tone($all['pnl']) ?>"><?= money($all['pnl']) ?></b>
          <?= $all['invested'] > 0 ? '<span class="' . tone($all['pnl']) . '">' . pct(100 * $all['pnl'] / $all['invested'], 1) . '</span>' : '' ?></span>
        <?php if ($all['day'] != 0.0): ?><span>Day <b class="<?= tone($all['day']) ?>"><?= money($all['day']) ?></b></span><?php endif; ?>
      </p>
    </div>
    <?= date_form($d, $showArchived ? ['archived' => 1] : []) ?>
  </section>
  <?= flash() ?>
  <?php if ($waitingStocks): ?>
    <p class="note-box"><span><b><?= $waitingStocks ?></b> held stock<?= $waitingStocks > 1 ? 's have' : ' has' ?> no prices yet, so <?= $waitingStocks > 1 ? 'they are' : 'it is' ?> left out of the values.</span><span><?= h(LOAD_HINT) ?></span></p>
  <?php endif; ?>

  <?php if (!$clients): ?>
    <p class="empty"><?= $showArchived ? 'No archived clients.' : 'No clients yet. Add yourself first, then family and clients.' ?></p>
  <?php else: ?>
  <div class="scroll">
  <table class="clients">
    <thead><tr><th scope="col">Client</th><th scope="col">Contact</th><th scope="col" class="n">Portfolios</th>
      <th scope="col" class="n">Invested</th><th scope="col" class="n">Value</th><th scope="col" class="n">Gain</th>
      <th scope="col" class="n">XIRR</th><th scope="col" class="n">Last report</th></tr></thead>
    <tbody>
    <?php foreach ($clients as $c): $t = $c['v']; ?>
      <tr>
        <td class="sym"><a href="client.php?c=<?= (int)$c['client_id'] ?>&amp;d=<?= h($d) ?>"><?= h($c['name']) ?></a>
          <span class="ind"><?= h(RELATIONS[$c['relation']] ?? $c['relation']) ?><?= $c['n_assets'] ? ' · ' . $c['n_assets'] . ' holdings' : '' ?></span></td>
        <td class="contact"><?= $c['email'] ? '<a href="mailto:' . h($c['email']) . '">' . h($c['email']) . '</a>' : '' ?><?= $c['phone'] ? '<span class="sub">' . h($c['phone']) . '</span>' : '' ?></td>
        <td class="n"><?= (int)$c['pfs'] ?></td>
        <td class="n"><?= $t ? money($t['priced_invested']) : '–' ?></td>
        <td class="n strong"><?= $t ? money($t['value']) : '–' ?><?= $t && $t['unpriced'] ? '<span class="sub wait">' . $t['unpriced'] . ' lot(s) unpriced</span>' : '' ?></td>
        <td class="n <?= $t ? tone($t['pnl']) : '' ?>"><?= $t ? money($t['pnl']) : '–' ?><span class="sub <?= $t ? tone($t['pnl']) : '' ?>"><?= $t ? pct($t['pnl_pct'], 1) : '' ?></span></td>
        <td class="n"><?= $t && $t['xirr'] !== null ? pct($t['xirr'], 1) : '–' ?></td>
        <td class="n"><?= $c['last_sent'] ? h(nice_date($c['last_sent'], 'j M Y')) : '<span class="sub">never</span>' ?></td>
      </tr>
    <?php endforeach; ?>
    </tbody>
  </table>
  </div>
  <?php endif; ?>

  <section class="panel addclient" aria-labelledby="h-add">
    <h2 id="h-add">Add a client</h2>
    <form method="post" action="act.php" class="grid-form">
      <input type="hidden" name="act" value="client_save">
      <label>Name <input type="text" name="name" required autocomplete="off"></label>
      <label>Email <input type="email" name="email" autocomplete="off"></label>
      <label>Phone <input type="tel" name="phone" autocomplete="off"></label>
      <label>Relation <select name="relation"><?php foreach (RELATIONS as $k => $v): ?><option value="<?= $k ?>"<?= $k === 'CLIENT' ? ' selected' : '' ?>><?= $v ?></option><?php endforeach; ?></select></label>
      <label>First portfolio <input type="text" name="portfolio" value="Main portfolio"></label>
      <div class="end"><button class="btn primary" type="submit">Add client</button></div>
    </form>
  </section>
  <p class="foot"><?= $showArchived ? '<a href="./">Back to active clients</a>' : '<a href="?archived=1">Archived clients</a>' ?>
    · Values use market closing prices and fund NAVs on <?= h(nice_date($d)) ?>. XIRR shows once the first buy is 3 months old.</p>
</main>
<?= folio_scripts() ?>
