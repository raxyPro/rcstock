<?php
// Saved and sent reports. ?r=ID shows one with send / resend / print / download.
declare(strict_types=1);
require __DIR__ . '/lib.php';
folio_ready();

$rid = (int)($_GET['r'] ?? 0);
echo folio_head('Reports');
if ($rid) {
    $r = q('SELECT r.*, c.name AS client_name, c.email FROM folio_report r JOIN folio_client c USING (client_id) WHERE r.report_id = ?', [$rid])[0] ?? null;
    if (!$r) fail_page('Report not found', '<a href="reports.php">All reports</a>', 404);
    echo folio_nav('reports', ['Reports' => 'reports.php', $r['client_name'] => 'client.php?c=' . $r['client_id'], 'Report #' . $rid => null]);
    ?>
<main class="wrap">
  <section class="fhead">
    <div><h1><?= h($r['title']) ?></h1>
      <p class="who"><?= $r['status'] === 'SENT' ? 'Sent ' . h(nice_date($r['sent_at'], 'j M Y, H:i')) . ' to ' . h($r['sent_to'])
          : ($r['status'] === 'FAILED' ? '<span class="down">Sending failed</span>: ' . h($r['error']) : 'Draft, not sent') ?>
        · values as of <?= h(nice_date($r['as_of'], 'j M Y')) ?> · saved <?= h(nice_date($r['created_at'], 'j M Y, H:i')) ?></p></div>
    <div class="tools btns">
      <a class="btn" href="report_view.php?r=<?= $rid ?>" target="_blank" rel="noopener">Open / print to PDF</a>
      <a class="btn" href="report_view.php?r=<?= $rid ?>&amp;dl=1">Download .html</a>
    </div>
  </section>
  <?= flash() ?>
  <div class="repgrid">
    <form class="stack-form" method="post" action="act.php">
      <input type="hidden" name="act" value="report_resend"><input type="hidden" name="report_id" value="<?= $rid ?>">
      <label>Send to <input type="text" name="to" value="<?= h($r['email']) ?>" required></label>
      <label>Cc <input type="text" name="cc" placeholder="optional"></label>
      <button class="btn primary" type="submit" data-confirm="Send this report?"<?= fenv('SMTP_HOST') ? '' : ' disabled title="Set up mail in folio/.env first"' ?>><?= $r['status'] === 'SENT' ? 'Send again' : 'Send' ?></button>
      <p class="note">The report is sent exactly as saved. To change it, make a new one from the <a href="report.php?c=<?= (int)$r['client_id'] ?>">report page</a>.</p>
      <?php if ($r['status'] !== 'SENT'): ?>
      <details class="danger"><summary>Delete draft</summary>
        <button class="btn warn" type="submit" formaction="act.php" name="act" value="report_delete" formnovalidate>Delete this draft</button></details>
      <?php endif; ?>
    </form>
    <section class="preview"><iframe title="Report" src="report_view.php?r=<?= $rid ?>" class="repframe"></iframe></section>
  </div>
</main>
<?php
} else {
    $rows = q('SELECT r.report_id, r.title, r.as_of, r.status, r.sent_at, r.sent_to, r.created_at, c.name AS client_name, c.client_id
               FROM folio_report r JOIN folio_client c USING (client_id) ORDER BY r.created_at DESC LIMIT 200');
    echo folio_nav('reports');
    ?>
<main class="wrap">
  <section class="fhead"><div><h1>Reports</h1><p class="who">Every report you saved or sent, newest first. Make a new one from a client's page.</p></div></section>
  <?= flash() ?>
  <?php if (!$rows): ?><p class="empty">No reports yet.</p><?php else: ?>
  <div class="scroll"><table>
    <thead><tr><th scope="col">Report</th><th scope="col">Client</th><th scope="col">Values as of</th><th scope="col">Status</th></tr></thead>
    <tbody>
    <?php foreach ($rows as $r): ?>
      <tr><td class="sym"><a href="reports.php?r=<?= (int)$r['report_id'] ?>"><?= h($r['title']) ?></a></td>
        <td><a href="client.php?c=<?= (int)$r['client_id'] ?>"><?= h($r['client_name']) ?></a></td>
        <td><?= h(nice_date($r['as_of'], 'j M Y')) ?></td>
        <td><?= $r['status'] === 'SENT' ? '<span class="up">Sent</span> <span class="sub">' . h(nice_date($r['sent_at'], 'j M Y, H:i')) . ' · ' . h($r['sent_to']) . '</span>'
              : ($r['status'] === 'FAILED' ? '<span class="down">Failed</span>' : 'Draft') ?></td></tr>
    <?php endforeach; ?>
    </tbody>
  </table></div>
  <?php endif; ?>
</main>
<?php
}
echo folio_scripts();
