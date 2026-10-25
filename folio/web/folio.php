<?php
// One portfolio: add holdings (stock or fund lots), holdings with their lots, allocation and notes.
declare(strict_types=1);
require __DIR__ . '/lib.php';
folio_ready();

$pid = (int)($_GET['p'] ?? 0);
$pf = portfolio($pid);
if (!$pf) fail_page('Portfolio not found', '<a href="./">Back to clients</a>', 404);
$cid = (int)$pf['client_id'];
$d = asof();
$self = 'folio.php?' . http_build_query(['p' => $pid, 'd' => ($_GET['d'] ?? '') ?: null]);
$v = valuation([$pid], $d);
$t = $v['tot'];
$assets = $v['assets'];
$later = (int)q1('SELECT COUNT(*) FROM folio_holding WHERE portfolio_id = ? AND buy_date > ?', [$pid, $d]);
$eq = array_filter($assets, fn($a) => $a['type'] === 'EQ');
$mf = array_filter($assets, fn($a) => $a['type'] === 'MF');
$caps = cap_buckets(array_map(fn($a) => (int)$a['security_id'], $eq));
$hl = health(array_map(fn($a) => (int)$a['security_id'], $eq), $d, $assets);
$bench = benchmark();
$notes = notes_for($cid, [$pid]);
$notesBy = [];
foreach ($notes as $n) if ($n['portfolio_id'] == $pid) $notesBy[note_key($n)][] = $n;
$hasMfList = (bool)q1('SELECT 1 FROM folio_mf_scheme LIMIT 1');
$addType = ($_GET['t'] ?? '') === 'MF' ? 'MF' : 'EQ';

/** Rows of one holdings table (stocks or funds). */
function holding_rows(array $list, string $d, array $hl, array $notesBy, string $self, int $cid, int $pid): void
{
    foreach ($list as $a):
        $isEq = $a['type'] === 'EQ';
        $sid = (int)$a['security_id'];
        $h = $isEq ? ($hl[$sid] ?? null) : null;
        $rowId = 'lots-' . preg_replace('/\W/', '-', $a['key']);
        $last = $notesBy[$a['key']][0] ?? null;
        ?>
        <tr class="hrow">
          <td class="sym">
            <?php if ($isEq): ?>
              <?= h($a['symbol']) ?><?= $a['exchange'] === 'BSE' ? '<span class="exb">BSE</span>' : '' ?><?= sym_actions($a['symbol'], $d, $a['name'], $a['ltp'] !== null, $a['exchange']) ?>
              <span class="ind"><?= h($a['name']) ?></span>
            <?php else: ?>
              <span class="mfname"><?= h($a['name']) ?></span><span class="ind"><?= h(mf_bucket($a['mf_category'])) ?> · <?= (int)$a['scheme_code'] ?></span>
            <?php endif; ?>
          </td>
          <td class="n"><?= qtyfmt($a['qty']) ?>
            <button type="button" class="lots-toggle" aria-expanded="false" aria-controls="<?= $rowId ?>"><?= count($a['lots']) ?> lot<?= count($a['lots']) > 1 ? 's' : '' ?></button></td>
          <td class="n"><?= num($a['avg']) ?></td>
          <td class="n"><?= money($a['invested']) ?></td>
          <td class="n"><?= $a['ltp'] !== null ? num($a['ltp']) : '<span class="wait">waiting</span>' ?>
            <?php if ($a['ltp'] !== null): ?><span class="sub <?= tone($a['day_pct']) ?>"><?= $a['px_date'] !== $d ? h(nice_date($a['px_date'], 'j M')) : pct($a['day_pct']) ?></span><?php endif; ?></td>
          <td class="n strong"><?= money($a['value']) ?></td>
          <td class="n <?= tone($a['pnl']) ?>"><?= money($a['pnl']) ?><span class="sub <?= tone($a['pnl']) ?>"><?= pct($a['pnl_pct'], 1) ?></span></td>
          <td class="n"><?= $a['xirr'] !== null ? pct($a['xirr'], 1, false) : '–' ?></td>
          <td class="n"><?= $a['weight'] !== null ? num($a['weight'], 1) . '%' : '–' ?></td>
          <td class="trend"><?= $isEq ? trend_dots($h) : '' ?></td>
          <td class="lastnote"><?= $last ? verdict_chip($last['verdict']) . '<span class="sub">' . h(nice_date($last['note_date'], 'j M')) . '</span>' : '' ?></td>
        </tr>
        <tr class="lots" id="<?= $rowId ?>" hidden>
          <td colspan="11">
            <table class="lot-table">
              <thead><tr><th scope="col">Lot</th><th scope="col">Bought</th><th scope="col" class="n">Qty</th><th scope="col" class="n">Price</th>
                <th scope="col" class="n">Cost</th><th scope="col" class="n">Value</th><th scope="col" class="n">Gain</th><th scope="col" class="n">CAGR</th>
                <?php if ($a['bench_value'] > 0): ?><th scope="col" class="n" title="The same money put in the benchmark index on the buy date">Index</th><?php endif; ?>
                <th scope="col">Remark</th><th scope="col"></th></tr></thead>
              <tbody>
              <?php foreach ($a['lots'] as $l): ?>
                <tr>
                  <td><span class="lotno">#<?= (int)$l['lot_no'] ?></span></td>
                  <td><?= h(nice_date($l['buy_date'], 'j M Y')) ?><span class="sub"><?= $l['days'] >= 365 ? number_format($l['days'] / 365, 1) . ' y' : $l['days'] . ' d' ?></span></td>
                  <td class="n"><?= qtyfmt($l['qty']) ?></td>
                  <td class="n"><?= num($l['price']) ?></td>
                  <td class="n"><?= money($l['cost']) ?></td>
                  <td class="n"><?= money($l['value']) ?></td>
                  <td class="n <?= tone($l['pnl']) ?>"><?= money($l['pnl']) ?><span class="sub <?= tone($l['pnl']) ?>"><?= pct($l['pnl_pct'], 1) ?></span></td>
                  <td class="n"><?= $l['cagr'] !== null ? pct($l['cagr'], 1, false) : '–' ?></td>
                  <?php if ($a['bench_value'] > 0): ?><td class="n"><?= $l['bench_value'] !== null ? money($l['bench_value']) : '–' ?></td><?php endif; ?>
                  <td class="remark"><?= h($l['remark']) ?></td>
                  <td class="act">
                    <details class="edit"><summary>Edit</summary>
                      <form method="post" action="act.php" class="lotedit">
                        <input type="hidden" name="act" value="lot_save"><input type="hidden" name="holding_id" value="<?= (int)$l['holding_id'] ?>">
                        <input type="hidden" name="back" value="<?= h($self) ?>">
                        <label>Date <input type="date" name="buy_date" value="<?= h($l['buy_date']) ?>" required></label>
                        <label>Qty <input type="text" inputmode="decimal" name="qty" value="<?= h(qtyfmt($l['qty'])) ?>" required></label>
                        <label>Price <input type="text" inputmode="decimal" name="price" value="<?= h(rtrim(rtrim((string)$l['price'], '0'), '.')) ?>" required></label>
                        <label class="wide">Remark <input type="text" name="remark" value="<?= h($l['remark']) ?>"></label>
                        <button class="btn primary" type="submit">Save lot</button>
                      </form>
                      <form method="post" action="act.php" class="del"><input type="hidden" name="act" value="lot_delete">
                        <input type="hidden" name="holding_id" value="<?= (int)$l['holding_id'] ?>"><input type="hidden" name="back" value="<?= h($self) ?>">
                        <button class="btn warn" type="submit" data-confirm="Delete lot #<?= (int)$l['lot_no'] ?>?">Delete lot</button></form>
                    </details>
                  </td>
                </tr>
              <?php endforeach; ?>
              </tbody>
            </table>
            <div class="lot-notes">
              <?php foreach ($notesBy[$a['key']] ?? [] as $n): ?>
                <div class="hnote"><time><?= h(nice_date($n['note_date'], 'j M Y')) ?></time> <?= verdict_chip($n['verdict']) ?> <?= nl($n['body']) ?></div>
              <?php endforeach; ?>
              <details class="edit"><summary>Add note on <?= h($isEq ? $a['symbol'] : 'this fund') ?></summary>
                <?= note_form($cid, $pid, $a['type'], $isEq ? $sid : (int)$a['scheme_code'], $self, true) ?></details>
            </div>
          </td>
        </tr>
    <?php endforeach;
}

function holdings_head(string $first): string
{
    return '<thead><tr><th scope="col">' . $first . '</th><th scope="col" class="n">Qty</th><th scope="col" class="n">Avg cost</th>'
        . '<th scope="col" class="n">Invested</th><th scope="col" class="n">Price</th><th scope="col" class="n">Value</th>'
        . '<th scope="col" class="n">Gain</th><th scope="col" class="n">XIRR</th><th scope="col" class="n">Weight</th>'
        . '<th scope="col" title="Price above the 50 SMA on daily / weekly / monthly bars, and above the daily 200 SMA">Trend</th>'
        . '<th scope="col">Review</th></tr></thead>';
}

echo folio_head($pf['name'] . ' – ' . $pf['client_name']);
echo folio_nav('clients', ['Clients' => './', $pf['client_name'] => 'client.php?c=' . $cid, $pf['name'] => null]);
?>
<main class="wrap">
  <section class="fhead">
    <div>
      <h1><?= h($pf['name']) ?><?= $pf['active'] ? '' : ' <span class="chip neutral">archived</span>' ?></h1>
      <?php if ($pf['purpose']): ?><p class="who"><?= h($pf['purpose']) ?></p><?php endif; ?>
      <p class="facts">
        <span>Value <b><?= money($t['value']) ?></b></span>
        <span>Invested <b><?= money($t['priced_invested']) ?></b></span>
        <span>Gain <b class="<?= tone($t['pnl']) ?>"><?= money($t['pnl']) ?></b> <span class="<?= tone($t['pnl']) ?>"><?= pct($t['pnl_pct'], 1) ?></span></span>
        <?php if ($t['day'] != 0.0): ?><span>Day <b class="<?= tone($t['day']) ?>"><?= money($t['day']) ?></b> <span class="<?= tone($t['day']) ?>"><?= pct($t['day_pct']) ?></span></span><?php endif; ?>
        <span>XIRR <b><?= $t['xirr'] !== null ? pct($t['xirr'], 1, false) : '–' ?></b></span>
        <?php if ($bench && $t['bench_ok']): ?>
          <span title="The same amounts put in <?= h($bench['name']) ?> on the same buy dates">In <?= h($bench['name']) ?> <b><?= money($t['bench_value']) ?></b>
            <span><?= pct($t['bench_pnl_pct'], 1) ?><?= $t['bench_xirr'] !== null ? ', XIRR ' . pct($t['bench_xirr'], 1, false) : '' ?></span></span>
        <?php endif; ?>
      </p>
    </div>
    <div class="tools">
      <?= date_form($d, ['p' => $pid]) ?>
      <div class="btns"><a class="btn" href="review.php?p=<?= $pid ?>&amp;d=<?= h($d) ?>">Technical review</a>
        <a class="btn primary" href="report.php?c=<?= $cid ?>&amp;p=<?= $pid ?>&amp;d=<?= h($d) ?>">Client report</a></div>
    </div>
  </section>
  <?= flash() ?>
  <?php if ($later): ?><p class="note"><?= $later ?> lot(s) bought after <?= h(nice_date($d, 'j M Y')) ?> are not counted on this date.</p><?php endif; ?>

  <section class="panel addlot" aria-labelledby="h-addlot">
    <h2 id="h-addlot">Add a holding</h2>
    <form method="post" action="act.php" class="lotform" data-pid="<?= $pid ?>" autocomplete="off">
      <input type="hidden" name="act" value="lot_add"><input type="hidden" name="portfolio_id" value="<?= $pid ?>">
      <input type="hidden" name="back" value="<?= h($self) ?>">
      <fieldset class="seg-radio"><legend class="sr-only">Type</legend>
        <label><input type="radio" name="asset_type" value="EQ"<?= $addType === 'EQ' ? ' checked' : '' ?>> Stock</label>
        <label><input type="radio" name="asset_type" value="MF"<?= $addType === 'MF' ? ' checked' : '' ?>> Mutual fund</label>
      </fieldset>
      <div class="pick">
        <label for="asset-q" class="lbl-eq">Stock (NSE or BSE)</label><label for="asset-q" class="lbl-mf">Fund (name, AMFI code or ISIN)</label>
        <input id="asset-q" type="text" class="pick-q" placeholder="Type a symbol or company" spellcheck="false" required
               role="combobox" aria-autocomplete="list" aria-controls="asset-list" aria-expanded="false">
        <input type="hidden" name="asset" class="pick-v">
        <ul id="asset-list" class="sugg" role="listbox" hidden></ul>
        <span class="pick-hint" aria-live="polite"></span>
      </div>
      <label>Buy date <input type="date" name="buy_date" required max="<?= date('Y-m-d') ?>"></label>
      <label><span class="lbl-eq">Quantity</span><span class="lbl-mf">Units</span> <input type="text" inputmode="decimal" name="qty" required></label>
      <label><span class="lbl-eq">Price</span><span class="lbl-mf">NAV</span> <input type="text" inputmode="decimal" name="price" required></label>
      <label class="wide">Remark <input type="text" name="remark" placeholder="optional, e.g. why you bought"></label>
      <div class="end"><button class="btn primary" type="submit">Add lot</button></div>
    </form>
    <?php if (!$hasMfList): ?><p class="note">Fund list is empty: run <code>folio mf</code> once to load every AMFI scheme.</p><?php endif; ?>
    <p class="note">Buying the same stock or fund again adds a new numbered lot (#1, #2, #3 …) with its own date and price.</p>
  </section>

  <?php if (!$assets): ?>
    <p class="empty">Nothing held<?= $later ? ' on this date' : ' yet' ?>.</p>
  <?php endif; ?>

  <?php if ($eq): ?>
  <section aria-labelledby="h-eq">
    <h2 id="h-eq">Stocks <span class="ct"><?= count($eq) ?></span></h2>
    <div class="scroll"><table class="holdings"><?= holdings_head('Stock') ?><tbody>
      <?php holding_rows($eq, $d, $hl, $notesBy, $self, $cid, $pid); ?>
    </tbody></table></div>
  </section>
  <?php endif; ?>

  <?php if ($mf): ?>
  <section aria-labelledby="h-mf">
    <h2 id="h-mf">Mutual funds <span class="ct"><?= count($mf) ?></span></h2>
    <div class="scroll"><table class="holdings"><?= holdings_head('Fund') ?><tbody>
      <?php holding_rows($mf, $d, $hl, $notesBy, $self, $cid, $pid); ?>
    </tbody></table></div>
  </section>
  <?php endif; ?>

  <?php if ($t['value'] > 0):
      $alloc = [
          'By sector' => allocation($assets, fn($a) => $a['group']),
          'By size' => allocation($assets, fn($a) => $a['type'] === 'MF' ? 'Mutual funds' : ($caps[(int)$a['security_id']] ?? 'Other')),
          'By holding' => allocation($assets, fn($a) => $a['type'] === 'EQ' ? $a['symbol'] : mb_strimwidth($a['name'], 0, 34, '…')),
      ];
      $maxW = fenv('MAX_WEIGHT_PCT', '20');
      ?>
  <section aria-labelledby="h-alloc">
    <h2 id="h-alloc">Allocation</h2>
    <div class="alloc">
      <?php foreach ($alloc as $title => $rows): ?>
      <div><h3><?= $title ?></h3>
        <ul class="bars">
          <?php foreach (array_slice($rows, 0, 12, true) as $k => $r): $flag = $title !== 'By size' && $r['pct'] > (float)$maxW; ?>
          <li<?= $flag ? ' class="heavy" title="Above ' . h($maxW) . '% of the portfolio"' : '' ?>><span class="lb"><?= h($k) ?></span>
            <span class="track"><span style="width:<?= number_format(min($r['pct'], 100), 1, '.', '') ?>%"></span></span>
            <span class="pc"><?= num($r['pct'], 1) ?>%</span></li>
          <?php endforeach; ?>
          <?php if (count($rows) > 12): ?><li class="more-r"><span class="lb">+<?= count($rows) - 12 ?> more</span></li><?php endif; ?>
        </ul>
      </div>
      <?php endforeach; ?>
    </div>
  </section>
  <?php endif; ?>

  <section aria-labelledby="h-pnotes" class="pnotes">
    <h2 id="h-pnotes">Portfolio notes</h2>
    <?= note_form($cid, $pid, null, null, $self, false, 'Add portfolio note') ?>
    <ol class="notes">
      <?php foreach ($notes as $n): if ($n['portfolio_id'] != $pid) continue; ?>
      <li>
        <div class="nh"><time datetime="<?= h($n['note_date']) ?>"><?= h(nice_date($n['note_date'], 'j M Y')) ?></time>
          <b><?= h(note_subject($n)) ?></b><?= verdict_chip($n['verdict']) ?><?= $n['in_report'] ? '' : '<span class="chip neutral">private</span>' ?></div>
        <p><?= nl($n['body']) ?></p>
        <?= note_edit($n, $self) ?>
      </li>
      <?php endforeach; ?>
    </ol>
  </section>

  <section class="manage" aria-labelledby="h-manage">
    <h2 id="h-manage" class="sr-only">Manage portfolio</h2>
    <details class="edit"><summary>Rename / purpose</summary>
      <form method="post" action="act.php" class="grid-form">
        <input type="hidden" name="act" value="pf_save"><input type="hidden" name="portfolio_id" value="<?= $pid ?>"><input type="hidden" name="client_id" value="<?= $cid ?>">
        <label>Name <input type="text" name="name" value="<?= h($pf['name']) ?>" required></label>
        <label>Purpose <input type="text" name="purpose" value="<?= h($pf['purpose']) ?>"></label>
        <div class="end"><button class="btn primary" type="submit">Save</button></div>
      </form></details>
    <details class="danger"><summary>Archive or delete portfolio</summary>
      <p>Archive hides it from the client and the reports but keeps everything. Delete removes the portfolio, all its lots and notes for good.</p>
      <form method="post" action="act.php" class="inline"><input type="hidden" name="act" value="pf_archive"><input type="hidden" name="portfolio_id" value="<?= $pid ?>">
        <button class="btn" type="submit">Archive</button></form>
      <form method="post" action="act.php" class="inline"><input type="hidden" name="act" value="pf_delete"><input type="hidden" name="portfolio_id" value="<?= $pid ?>">
        <button class="btn warn" type="submit" data-confirm="Delete <?= h($pf['name']) ?> with all its lots and notes? This can't be undone.">Delete</button></form>
    </details>
  </section>
</main>
<?= folio_scripts() ?>
