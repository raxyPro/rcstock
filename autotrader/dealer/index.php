<?php
// Dealer status page - reads dealer_status.json written by dealer.py in this folder.
// Run:  php -S localhost:8080 -t "C:\Users\Hp\Dropbox\AppDev\rcstock\autotrader\dealer"
// then open http://localhost:8080   (or drop this folder into XAMPP's htdocs)
date_default_timezone_set('Asia/Kolkata');
$file = __DIR__ . '/dealer_status.json';
if (isset($_GET['raw'])) {                 // index.php?raw  -> the JSON itself
    header('Content-Type: application/json');
    readfile($file);
    exit;
}
$s = is_file($file) ? json_decode(@file_get_contents($file), true) : null;
function h($v) { return htmlspecialchars((string)($v ?? ''), ENT_QUOTES, 'UTF-8'); }
function rs($v) { return $v === null || $v === '' ? '' : (($v < 0 ? '-' : '') . 'Rs ' . number_format(abs($v), 0)); }
function px($v) { return $v === null || $v === '' ? '' : number_format((float)$v, 2); }
$age = $s ? time() - strtotime($s['updated_at']) : null;
$stale = $s && $age > 180 && !in_array($s['phase'], ['idle', 'final', 'stopped']);
$cls = ['open' => 'st-open', 'entry_pending' => 'st-pend', 'exit_pending' => 'st-pend', 'waiting' => 'st-wait',
        'closed' => 'st-done', 'cancelled' => 'st-done', 'expired' => 'st-done', 'error' => 'st-err',
        'closed_outside' => 'st-err', 'ignored' => 'st-ign', 'failed' => 'st-err'];
?><!doctype html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<meta http-equiv="refresh" content="10">
<title>Dealer</title>
<style>
:root{--bg:#f9f9f7;--card:#fcfcfb;--ink:#0b0b0b;--ink2:#52514e;--muted:#898781;--line:#e1e0d9;--pos:#2a78d6;--neg:#e34948;
--ok:#0ca30c;--warn:#b07800;--wash:rgba(42,120,214,.08)}
@media (prefers-color-scheme:dark){:root{--bg:#0d0d0d;--card:#1a1a19;--ink:#f0efec;--ink2:#c3c2b7;--line:#2c2c2a;--pos:#3987e5;
--neg:#e66767;--ok:#0ca30c;--warn:#fab219;--wash:rgba(57,135,229,.12)}}
*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--ink);font:14px/1.45 system-ui,"Segoe UI",sans-serif}
main{max-width:1250px;margin:0 auto;padding:20px 16px 40px}h1{font-size:20px;margin:0}h2{font-size:15px;margin:0 0 10px}
.top{display:flex;flex-wrap:wrap;gap:8px 18px;align-items:baseline;margin:0 0 14px}.sub{color:var(--ink2)}
.badge{display:inline-block;padding:2px 8px;border-radius:999px;border:1px solid var(--line);font-size:12px;color:var(--ink2)}
.badge.live{border-color:var(--neg);color:var(--neg)}.badge.warn{border-color:var(--warn);color:var(--warn)}
.alert{border:1px solid var(--neg);color:var(--neg);border-radius:8px;padding:8px 12px;margin:0 0 12px}
.tiles{display:grid;grid-template-columns:repeat(auto-fill,minmax(160px,1fr));gap:10px;margin:0 0 14px}
.tile,.card{background:var(--card);border:1px solid var(--line);border-radius:10px}.tile{padding:10px 12px}
.tile .k{color:var(--ink2);font-size:12px}.tile .v{font-size:20px;font-weight:600}
.card{padding:14px;margin:0 0 14px}.wrap{overflow-x:auto}
table{border-collapse:collapse;width:100%;font-size:12.5px}th,td{padding:6px 8px;border-bottom:1px solid var(--line);text-align:left;white-space:nowrap}
th{color:var(--ink2);font-weight:600}td.n,th.n{text-align:right;font-variant-numeric:tabular-nums}tr:hover td{background:var(--wash)}
.st{display:inline-block;padding:1px 7px;border-radius:999px;font-size:12px;border:1px solid var(--line)}
.st-open{border-color:var(--pos);color:var(--pos)}.st-pend{border-color:var(--warn);color:var(--warn)}
.st-err{border-color:var(--neg);color:var(--neg)}.st-done,.st-wait{color:var(--ink2)}
.st-ign{color:var(--muted);border-style:dashed}tr.ign td{color:var(--muted)}
tr.leg td{font-size:12px;padding-top:3px;padding-bottom:3px;border-bottom-style:dotted}tr.leg td:nth-child(3){padding-left:18px}
.mk{display:inline-block;width:8px;height:8px;border-radius:50%;margin-right:5px}
.note{color:var(--muted);font-size:12px;white-space:normal;min-width:180px}
.ev-warn td,.ev-error td{color:var(--neg)}
</style></head><body><main>
<?php if (!$s): ?>
  <h1>Dealer</h1><p class="sub">No status yet - start <code>python dealer/dealer.py</code>. Looking for <?= h($file) ?></p>
<?php else: $t = $s['totals']; ?>
  <div class="top">
    <h1>Dealer</h1>
    <span class="badge <?= $s['mode'] === 'live' ? 'live' : '' ?>"><?= h(strtoupper($s['mode'])) ?></span>
    <span class="badge"><?= h(str_replace('_', ' ', $s['phase'])) ?></span>
    <?php if ($s['paused']): ?><span class="badge warn">PAUSED</span><?php endif; ?>
    <?php if ($s['flatten']): ?><span class="badge live">FLATTEN</span><?php endif; ?>
    <span class="sub">updated <?= h($s['updated_at']) ?> (<?= (int)$age ?>s ago) - page refreshes every 10s</span>
  </div>
  <?php if ($stale): ?><div class="alert">No update for <?= (int)($age / 60) ?> min - is dealer.py still running?</div><?php endif; ?>
  <?php if ($s['defs_error']): ?><div class="alert">trades.toml error (previous version still in use): <?= h($s['defs_error']) ?></div><?php endif; ?>
  <?php if (!empty($s['broker']['error'])): ?><div class="alert">ICICI positions: <?= h($s['broker']['error']) ?></div><?php endif; ?>

  <div class="tiles">
    <div class="tile"><div class="k">Total P&amp;L</div><div class="v"><?= rs($t['total']) ?></div></div>
    <div class="tile"><div class="k">Realized</div><div class="v"><?= rs($t['realized']) ?></div></div>
    <div class="tile"><div class="k">Open MTM</div><div class="v"><?= rs($t['open']) ?></div></div>
    <?php $c = array_count_values(array_column($s['trades'], 'status')); ?>
    <div class="tile"><div class="k">Open / pending</div><div class="v"><?= ($c['open'] ?? 0) ?> / <?= ($c['entry_pending'] ?? 0) + ($c['exit_pending'] ?? 0) ?></div></div>
    <div class="tile"><div class="k">Waiting / done</div><div class="v"><?= ($c['waiting'] ?? 0) ?> / <?= ($c['closed'] ?? 0) + ($c['expired'] ?? 0) + ($c['cancelled'] ?? 0) ?></div></div>
  </div>

  <section class="card"><h2>Trades (<?= count($s['trades']) ?>)</h2><div class="wrap"><table>
    <tr><th>ID</th><th>Trade</th><th>Instrument</th><th>Side</th><th class="n">Qty</th><th>Type</th><th>Status</th>
        <th class="n">Entry</th><th class="n">LTP</th><th class="n">SL</th><th class="n">Target</th><th class="n">P&amp;L</th>
        <th>vs ICICI</th><th>Note / exit</th></tr>
    <?php foreach ($s['trades'] as $r): $p = $r['pnl']; $ign = !empty($r['ignore']); ?>
    <tr class="<?= $ign ? 'ign' : '' ?>">
      <td><?= h($r['id']) ?></td><td><?= h($r['name']) ?><?= $r['enabled'] ? '' : ' <span class="badge">off</span>' ?></td>
      <td><?= h($r['instrument']) ?></td><td><?= h(strtoupper($r['side'])) ?></td><td class="n"><?= h($r['qty']) ?></td>
      <td><?= h($r['product']) ?>, <?= h($r['order']) ?><?= $r['order'] === 'limit' ? ' @ ' . px($r['limit_price']) : '' ?></td>
      <td><span class="st <?= $cls[$r['status']] ?? '' ?>"><?= h(str_replace('_', ' ', $r['status'])) ?></span><?= $ign && ($r['underlying_status'] ?? '') !== 'waiting' ? ' <span class="note">(was ' . h(str_replace('_', ' ', $r['underlying_status'])) . ')</span>' : '' ?><?= $r['adopted'] ? ' <span class="badge">adopted</span>' : '' ?></td>
      <td class="n"><?= px($r['entry_price']) ?></td><td class="n"><?= px($r['ltp']) ?></td>
      <?php if (!empty($r['legs'])): ?>
      <td class="n"><?= $r['sl_rs'] ? '-' . rs($r['sl_rs']) : '' ?></td><td class="n"><?= $r['target_rs'] ? '+' . rs($r['target_rs']) : '' ?></td>
      <?php else: ?>
      <td class="n"><?= px($r['sl']) ?></td><td class="n"><?= px($r['target']) ?></td>
      <?php endif; ?>
      <td class="n"><?php if ($p !== null): ?><span class="mk" style="background:var(<?= $p >= 0 ? '--pos' : '--neg' ?>)"></span><?= rs($p) ?><?php endif; ?></td>
      <td class="note"><?= h($r['reconciled']) ?></td>
      <td class="note"><?= h($r['exit_reason'] ? $r['exit_reason'] . ($r['exit_price'] ? ' @ ' . px($r['exit_price']) : '') : $r['note']) ?><?= !empty($r['premium']) ? '<br>net premium ' . rs($r['premium']) : '' ?></td>
    </tr>
    <?php foreach ($r['legs'] ?? [] as $l): $lp = $l['pnl']; ?>
    <tr class="leg<?= $ign ? ' ign' : '' ?>">
      <td></td><td class="note">leg <?= h($l['leg']) ?></td><td><?= h($l['instrument']) ?></td><td><?= h(strtoupper($l['side'])) ?></td>
      <td class="n"><?= h($l['qty']) ?></td><td></td>
      <td><span class="st <?= $cls[$l['status']] ?? '' ?>"><?= h(str_replace('_', ' ', $l['status'])) ?></span></td>
      <td class="n"><?= px($l['entry_price']) ?></td><td class="n"><?= px($l['exit_price'] ?? $l['ltp']) ?></td><td></td><td></td>
      <td class="n"><?php if ($lp !== null): ?><?= rs($lp) ?><?php endif; ?></td>
      <td class="note"><?= h($l['reconciled']) ?></td><td></td>
    </tr>
    <?php endforeach; ?>
    <?php endforeach; ?>
  </table></div></section>

  <?php if ($s['mode'] === 'live'): ?>
  <section class="card"><h2>ICICI positions <span class="sub">(fetched <?= h($s['broker']['fetched_at'] ?? 'not yet') ?>)</span></h2><div class="wrap"><table>
    <tr><th>Source</th><th>Code</th><th>Segment</th><th>Expiry</th><th class="n">Strike</th><th>Right</th><th class="n">Qty</th><th class="n">Avg</th><th>Product</th></tr>
    <?php foreach ($s['broker']['positions'] ?? [] as $b): ?>
    <tr><td><?= h($b['source']) ?></td><td><?= h($b['code']) ?></td><td><?= h($b['segment']) ?></td><td><?= h($b['expiry']) ?></td>
        <td class="n"><?= $b['strike'] ? h($b['strike']) : '' ?></td><td><?= h($b['right']) ?></td><td class="n"><?= h($b['qty']) ?></td>
        <td class="n"><?= px($b['avg']) ?></td><td><?= h($b['product']) ?></td></tr>
    <?php endforeach; ?>
  </table></div></section>
  <?php endif; ?>

  <section class="card"><h2>Recent events</h2><div class="wrap"><table>
    <tr><th>Time</th><th>Trade</th><th>Event</th></tr>
    <?php foreach ($s['events'] as $e): ?>
    <tr class="ev-<?= h($e['level']) ?>"><td><?= h(substr($e['time'], 11)) ?></td><td><?= h($e['trade']) ?></td><td class="note"><?= h($e['msg']) ?></td></tr>
    <?php endforeach; ?>
  </table></div></section>
<?php endif; ?>
</main></body></html>
