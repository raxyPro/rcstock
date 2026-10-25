<?php
// Build a client report: pick portfolios, date and what to include, write an intro, preview, then save or send.
declare(strict_types=1);
require __DIR__ . '/lib.php';
require __DIR__ . '/report_lib.php';
folio_ready();

$cid = (int)($_GET['c'] ?? 0);
$c = client($cid);
if (!$c) fail_page('Client not found', '<a href="./">Back to clients</a>', 404);
$pfs = portfolios_of($cid);
$in = $_GET;
if (!isset($in['pids'])) $in['pids'] = isset($_GET['p']) ? [(int)$_GET['p']] : array_column($pfs, 'portfolio_id');
if (!isset($_GET['built'])) { $in['review'] = 1; $in['lots'] = 0; }
$o = report_options($in);
$html = $o['pids'] ? report_html($c, $o) : '';
$noteCount = $o['pids'] ? count(notes_for($cid, $o['pids'], $o['notes_since'], true)) : 0;
$mailReady = (bool)fenv('SMTP_HOST');

echo folio_head('Report for ' . $c['name']);
echo folio_nav('reports', ['Clients' => './', $c['name'] => 'client.php?c=' . $cid, 'Report' => null]);
?>
<main class="wrap">
  <section class="fhead"><div><h1>Client report</h1><p class="who"><?= h($c['name']) ?><?= $c['email'] ? ' · ' . h($c['email']) : ' · <span class="wait">no email address yet</span>' ?></p></div></section>
  <?= flash() ?>
  <div class="repgrid">
    <form class="repform stack-form" method="get" action="report.php">
      <input type="hidden" name="c" value="<?= $cid ?>"><input type="hidden" name="client_id" value="<?= $cid ?>"><input type="hidden" name="built" value="1">
      <fieldset><legend>Portfolios</legend>
        <?php foreach ($pfs as $p): ?>
          <label class="chk"><input type="checkbox" name="pids[]" value="<?= (int)$p['portfolio_id'] ?>"<?= in_array((int)$p['portfolio_id'], $o['pids'], true) ? ' checked' : '' ?>> <?= h($p['name']) ?></label>
        <?php endforeach; ?>
        <?php if (!$pfs): ?><p class="empty">This client has no portfolios.</p><?php endif; ?>
      </fieldset>
      <label>Values as of <input type="date" name="d" value="<?= h($o['d']) ?>" max="<?= h(latest_date() ?? '') ?>"></label>
      <label>Include notes written since <input type="date" name="notes_since" value="<?= h($o['notes_since']) ?>">
        <span class="sub"><?= $noteCount ?> note<?= $noteCount === 1 ? '' : 's' ?> ticked “In client report” in this range</span></label>
      <fieldset><legend>Include</legend>
        <label class="chk"><input type="checkbox" name="review" value="1"<?= $o['review'] ? ' checked' : '' ?>> Trend column from the technical review</label>
        <label class="chk"><input type="checkbox" name="lots" value="1"<?= $o['lots'] ? ' checked' : '' ?>> Each purchase lot under its holding</label>
      </fieldset>
      <label>Subject / title <input type="text" name="title" value="<?= h($o['title']) ?>"></label>
      <label>Your message <textarea name="intro" rows="7" placeholder="Opening note to the client, e.g. what changed this quarter and what you plan next"><?= h($o['intro']) ?></textarea></label>
      <button class="btn" type="submit">Update preview</button>
      <hr>
      <label>Send to <input type="text" name="to" value="<?= h($c['email']) ?>" placeholder="client@example.com"></label>
      <label>Cc <input type="text" name="cc" value="" placeholder="optional, comma separated"></label>
      <div class="btns">
        <button class="btn" type="submit" formmethod="post" formaction="act.php" name="act" value="report_save">Save draft</button>
        <button class="btn primary" type="submit" formmethod="post" formaction="act.php" name="act" value="report_send"<?= $mailReady ? '' : ' disabled title="Set up mail in folio/.env first"' ?>
          data-confirm="Send this report to the address above?">Save and send</button>
      </div>
      <?php if (!$mailReady): ?><p class="note">Sending needs mail settings: fill <code>SMTP_HOST</code>, <code>SMTP_USER</code>, <code>SMTP_PASS</code> and <code>MAIL_FROM</code> in <code>folio/.env</code>. Until then save a draft and print it to PDF.</p><?php endif; ?>
      <p class="note">Every saved or sent report is kept exactly as it was, under Reports.</p>
    </form>
    <section class="preview" aria-label="Preview">
      <?php if ($html): ?><iframe title="Report preview" srcdoc="<?= h($html) ?>" class="repframe"></iframe>
      <?php else: ?><p class="empty">Pick at least one portfolio to see the report.</p><?php endif; ?>
    </section>
  </div>
</main>
<?= folio_scripts() ?>
