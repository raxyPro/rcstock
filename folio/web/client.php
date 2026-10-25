<?php
// One client: details, portfolios with totals, notes and reports.
declare(strict_types=1);
require __DIR__ . '/lib.php';
folio_ready();

$cid = (int)($_GET['c'] ?? 0);
$c = client($cid);
if (!$c) fail_page('Client not found', '<a href="./">Back to clients</a>', 404);
$d = asof();
$self = 'client.php?' . http_build_query(['c' => $cid, 'd' => ($_GET['d'] ?? '') ?: null]);

$pfs = portfolios_of($cid);
$rows = [];
foreach ($pfs as $p) {
    $v = valuation([(int)$p['portfolio_id']], $d);
    $rows[] = $p + ['v' => $v['tot'], 'n' => count($v['assets'])];
}
$all = $pfs ? valuation(array_column($pfs, 'portfolio_id'), $d)['tot'] : null;
$archived = q('SELECT * FROM folio_portfolio WHERE client_id = ? AND active = 0 ORDER BY name', [$cid]);
$notes = notes_for($cid);
$reports = q('SELECT report_id, title, as_of, status, sent_at, sent_to, created_at FROM folio_report WHERE client_id = ? ORDER BY created_at DESC LIMIT 12', [$cid]);
$bench = benchmark();

echo folio_head($c['name']);
echo folio_nav('clients', ['Clients' => './', $c['name'] => null]);
?>
<main class="wrap">
  <section class="fhead">
    <div>
      <h1><?= h($c['name']) ?><?= $c['active'] ? '' : ' <span class="chip neutral">archived</span>' ?></h1>
      <p class="who"><?= h(RELATIONS[$c['relation']] ?? '') ?>
        <?= $c['email'] ? ' · <a href="mailto:' . h($c['email']) . '">' . h($c['email']) . '</a>' : ' · <span class="wait">no email yet</span>' ?>
        <?= $c['phone'] ? ' · ' . h($c['phone']) : '' ?></p>
      <?php if ($all): ?>
      <p class="facts">
        <span>Value <b><?= money($all['value']) ?></b></span>
        <span>Invested <b><?= money($all['priced_invested']) ?></b></span>
        <span>Gain <b class="<?= tone($all['pnl']) ?>"><?= money($all['pnl']) ?></b> <span class="<?= tone($all['pnl']) ?>"><?= pct($all['pnl_pct'], 1) ?></span></span>
        <span>XIRR <b><?= $all['xirr'] !== null ? pct($all['xirr'], 1, false) : '–' ?></b></span>
        <?php if ($bench && $all['bench_ok']): ?><span>Same money in <?= h($bench['name']) ?> <b><?= money($all['bench_value']) ?></b></span><?php endif; ?>
      </p>
      <?php endif; ?>
    </div>
    <div class="tools">
      <?= date_form($d, ['c' => $cid]) ?>
      <a class="btn primary" href="report.php?c=<?= $cid ?>&amp;d=<?= h($d) ?>">Make client report</a>
    </div>
  </section>
  <?= flash() ?>

  <section aria-labelledby="h-pf">
    <h2 id="h-pf">Portfolios</h2>
    <?php if (!$rows): ?><p class="empty">No portfolios yet.</p><?php else: ?>
    <div class="scroll">
    <table>
      <thead><tr><th scope="col">Portfolio</th><th scope="col" class="n">Holdings</th><th scope="col" class="n">Invested</th><th scope="col" class="n">Value</th>
        <th scope="col" class="n">Gain</th><th scope="col" class="n">Day</th><th scope="col" class="n">XIRR</th>
        <th scope="col" class="n"><?= $bench ? h($bench['name']) . ' same money' : 'Benchmark' ?></th></tr></thead>
      <tbody>
      <?php foreach ($rows as $r): $t = $r['v']; ?>
        <tr>
          <td class="sym"><a href="folio.php?p=<?= (int)$r['portfolio_id'] ?>&amp;d=<?= h($d) ?>"><?= h($r['name']) ?></a><?= $r['purpose'] ? '<span class="ind">' . h($r['purpose']) . '</span>' : '' ?></td>
          <td class="n"><?= $r['n'] ?><span class="sub"><?= $t['lots'] ?> lots</span></td>
          <td class="n"><?= money($t['priced_invested']) ?></td>
          <td class="n strong"><?= money($t['value']) ?><?= $t['unpriced'] ? '<span class="sub wait">' . $t['unpriced'] . ' unpriced</span>' : '' ?></td>
          <td class="n <?= tone($t['pnl']) ?>"><?= money($t['pnl']) ?><span class="sub <?= tone($t['pnl']) ?>"><?= pct($t['pnl_pct'], 1) ?></span></td>
          <td class="n <?= tone($t['day']) ?>"><?= $t['day'] != 0.0 ? money($t['day']) : '–' ?></td>
          <td class="n"><?= $t['xirr'] !== null ? pct($t['xirr'], 1, false) : '–' ?></td>
          <td class="n"><?= $t['bench_ok'] ? money($t['bench_value']) . '<span class="sub">' . pct($t['bench_pnl_pct'], 1) . ($t['bench_xirr'] !== null ? ' · XIRR ' . pct($t['bench_xirr'], 1, false) : '') . '</span>' : '–' ?></td>
        </tr>
      <?php endforeach; ?>
      </tbody>
    </table>
    </div>
    <?php endif; ?>
    <details class="inline-add">
      <summary class="btn">New portfolio</summary>
      <form method="post" action="act.php" class="grid-form">
        <input type="hidden" name="act" value="pf_save"><input type="hidden" name="client_id" value="<?= $cid ?>">
        <label>Name <input type="text" name="name" required placeholder="e.g. Long term, Retirement, Trading"></label>
        <label>Purpose <input type="text" name="purpose" placeholder="optional"></label>
        <div class="end"><button class="btn primary" type="submit">Create</button></div>
      </form>
    </details>
    <?php if ($archived): ?><p class="note">Archived: <?php foreach ($archived as $i => $a): ?><?= $i ? ', ' : '' ?><a href="folio.php?p=<?= (int)$a['portfolio_id'] ?>"><?= h($a['name']) ?></a><?php endforeach; ?></p><?php endif; ?>
  </section>

  <div class="cols">
    <section aria-labelledby="h-notes">
      <h2 id="h-notes">Notes</h2>
      <?= note_form($cid, null, null, null, $self, false, 'Add client note') ?>
      <?php if (!$notes): ?><p class="empty">No notes yet. Notes ticked “In client report” appear in the report you send.</p><?php endif; ?>
      <ol class="notes">
        <?php foreach ($notes as $n): ?>
        <li>
          <div class="nh"><time datetime="<?= h($n['note_date']) ?>"><?= h(nice_date($n['note_date'], 'j M Y')) ?></time>
            <b><?= h(note_subject($n)) ?></b><?= $n['pf_name'] && ($n['symbol'] || $n['mf_name']) ? '<span class="sub-in">in ' . h($n['pf_name']) . '</span>' : '' ?>
            <?= verdict_chip($n['verdict']) ?><?= $n['in_report'] ? '' : '<span class="chip neutral" title="Not shown in client reports">private</span>' ?></div>
          <p><?= nl($n['body']) ?></p>
          <?= note_edit($n, $self) ?>
        </li>
        <?php endforeach; ?>
      </ol>
    </section>

    <aside>
      <section aria-labelledby="h-rep">
        <h2 id="h-rep">Reports</h2>
        <?php if (!$reports): ?><p class="empty">None yet.</p><?php else: ?>
        <ul class="replist">
          <?php foreach ($reports as $r): ?>
          <li><a href="reports.php?r=<?= (int)$r['report_id'] ?>"><?= h($r['title']) ?></a>
            <span class="sub"><?= $r['status'] === 'SENT' ? 'Sent ' . h(nice_date($r['sent_at'], 'j M Y, H:i')) : ($r['status'] === 'FAILED' ? 'Send failed' : 'Draft') ?> · values as of <?= h(nice_date($r['as_of'], 'j M Y')) ?></span></li>
          <?php endforeach; ?>
        </ul>
        <?php endif; ?>
      </section>
      <section aria-labelledby="h-det">
        <h2 id="h-det">Details</h2>
        <form method="post" action="act.php" class="stack-form">
          <input type="hidden" name="act" value="client_save"><input type="hidden" name="client_id" value="<?= $cid ?>">
          <label>Name <input type="text" name="name" value="<?= h($c['name']) ?>" required></label>
          <label>Email <input type="email" name="email" value="<?= h($c['email']) ?>"></label>
          <label>Phone <input type="tel" name="phone" value="<?= h($c['phone']) ?>"></label>
          <label>Relation <select name="relation"><?php foreach (RELATIONS as $k => $v): ?><option value="<?= $k ?>"<?= $k === $c['relation'] ? ' selected' : '' ?>><?= $v ?></option><?php endforeach; ?></select></label>
          <label>Private notes <textarea name="notes" rows="3" placeholder="Never shown in reports"><?= h($c['notes']) ?></textarea></label>
          <button class="btn primary" type="submit">Save details</button>
        </form>
        <details class="danger">
          <summary><?= $c['active'] ? 'Archive client' : 'Restore client' ?></summary>
          <p><?= $c['active'] ? 'Hides the client from the list. Portfolios, notes and reports are kept.' : '' ?></p>
          <form method="post" action="act.php"><input type="hidden" name="act" value="<?= $c['active'] ? 'client_archive' : 'client_restore' ?>">
            <input type="hidden" name="client_id" value="<?= $cid ?>"><button class="btn <?= $c['active'] ? 'warn' : '' ?>" type="submit"><?= $c['active'] ? 'Archive' : 'Restore' ?></button></form>
        </details>
      </section>
    </aside>
  </div>
</main>
<?= folio_scripts() ?>
