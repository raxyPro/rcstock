<?php
// Technical review of a portfolio's stocks, read from the market module's bars, indicators,
// candlestick patterns and scanner hits as of a chosen day. Log a verdict + note per holding.
declare(strict_types=1);
require __DIR__ . '/lib.php';
folio_ready();

$pid = (int)($_GET['p'] ?? 0);
$pf = portfolio($pid);
if (!$pf) fail_page('Portfolio not found', '<a href="./">Back to clients</a>', 404);
$cid = (int)$pf['client_id'];
$d = asof();
$self = 'review.php?' . http_build_query(['p' => $pid, 'd' => ($_GET['d'] ?? '') ?: null, 'sort' => $_GET['sort'] ?? null]);
$v = valuation([$pid], $d);
$assets = $v['assets'];
$eq = array_filter($assets, fn($a) => $a['type'] === 'EQ');
$mf = array_filter($assets, fn($a) => $a['type'] === 'MF');
$hl = health(array_map(fn($a) => (int)$a['security_id'], $eq), $d, $assets);
$notesBy = [];
foreach (notes_for($cid, [$pid]) as $n) if ($n['portfolio_id'] == $pid) $notesBy[note_key($n)][] = $n;

$sort = $_GET['sort'] ?? 'score';
$rows = array_values($eq);
usort($rows, function ($a, $b) use ($hl, $sort) {
    $ha = $hl[(int)$a['security_id']] ?? null;
    $hb = $hl[(int)$b['security_id']] ?? null;
    return match ($sort) {
        'weight' => ($b['weight'] ?? 0) <=> ($a['weight'] ?? 0),
        'gain' => ($a['pnl_pct'] ?? 0) <=> ($b['pnl_pct'] ?? 0),
        'rsi' => (float)($ha['D']['rsi14'] ?? 0) <=> (float)($hb['D']['rsi14'] ?? 0),
        'high' => ($ha['from_hi'] ?? 0) <=> ($hb['from_hi'] ?? 0),
        default => [($ha['score'] ?? -1) / max(1, $ha['known'] ?? 1), -count($ha['alerts'] ?? [])]
                   <=> [($hb['score'] ?? -1) / max(1, $hb['known'] ?? 1), -count($hb['alerts'] ?? [])],
    };
});
$labels = [];
foreach ($hl as $h) $labels[$h['label']] = ($labels[$h['label']] ?? 0) + 1;
$sortLink = fn($k, $txt) => '<a href="' . h('review.php' . url(['p' => $pid, 'd' => ($_GET['d'] ?? '') ?: null, 'sort' => $k])) . '"'
    . ($sort === $k ? ' aria-current="true"' : '') . '>' . $txt . '</a>';

function tfcell(?array $r, array $smas, string $tf, array $pats): string
{
    if (!$r) return '<td class="tf na">–</td>';
    $html = '<td class="tf">';
    foreach ($smas as $n) {
        $p = $r['pct_vs_sma' . $n] ?? null;
        if ($p === null) continue;
        $html .= '<span class="kv"><span class="k">' . $n . '</span> <span class="' . tone($p) . '">' . pct($p, 1) . '</span></span>';
    }
    $rsi = $r['rsi14'];
    $cls = $rsi === null ? '' : ((float)$rsi >= 70 ? 'hot' : ((float)$rsi <= 30 ? 'cold' : ''));
    $html .= '<span class="kv rsi ' . $cls . '"><span class="k">RSI</span> ' . ($rsi === null ? '–' : num($rsi, 0)) . '</span>';
    if (!empty($r['is_partial'])) $html .= '<span class="sub">bar in progress</span>';
    foreach ($pats as $p) $html .= '<span class="chip ' . strtolower($p['direction']) . '">' . h(pattern_label($p['pattern'])) . '</span>';
    return $html . '</td>';
}

echo folio_head('Review ' . $pf['name']);
echo folio_nav('clients', ['Clients' => './', $pf['client_name'] => 'client.php?c=' . $cid, $pf['name'] => 'folio.php?p=' . $pid . '&d=' . $d, 'Review' => null]);
?>
<main class="wrap review">
  <section class="fhead">
    <div>
      <h1>Technical review</h1>
      <p class="who"><?= h($pf['name']) ?> · indicators from the market module as of <?= h(nice_date($d)) ?></p>
      <p class="facts">
        <?php foreach (['Strong uptrend', 'Uptrend', 'Mixed', 'Weak', 'Downtrend', 'Not enough history'] as $lb): if (empty($labels[$lb])) continue; ?>
          <span><b class="<?= label_tone($lb) ?>"><?= $labels[$lb] ?></b> <?= h($lb) ?></span>
        <?php endforeach; ?>
        <?php $na = count($eq) - count($hl); if ($na > 0): ?><span class="wait"><b><?= $na ?></b> waiting for prices</span><?php endif; ?>
      </p>
    </div>
    <div class="tools"><?= date_form($d, ['p' => $pid, 'sort' => $sort !== 'score' ? $sort : null]) ?></div>
  </section>
  <?= flash() ?>
  <p class="note">Trend dots: price above (filled) or below (ring) the 50 SMA on daily, weekly and monthly bars, and the daily 200 SMA.
    Percentages are the distance from each SMA. Patterns are on the latest bar of each timeframe; scans are hits in the last 10 sessions.
    The verdict column is your own latest review note.</p>

  <?php if ($rows): ?>
  <p class="sortby">Order by <?= $sortLink('score', 'trend') ?> <?= $sortLink('weight', 'weight') ?> <?= $sortLink('gain', 'gain on cost') ?> <?= $sortLink('rsi', 'daily RSI') ?> <?= $sortLink('high', 'distance from high') ?></p>
  <div class="scroll">
  <table class="rv">
    <thead><tr><th scope="col">Stock</th><th scope="col">Trend</th><th scope="col">Daily <span class="sub">vs SMA 20 / 50 / 200</span></th>
      <th scope="col">Weekly <span class="sub">vs SMA 50</span></th><th scope="col">Monthly <span class="sub">vs SMA 50</span></th>
      <th scope="col" class="n">52-week</th><th scope="col">Scans &amp; flags</th><th scope="col" class="n">On cost</th><th scope="col">Your review</th></tr></thead>
    <tbody>
    <?php foreach ($rows as $a): $sid = (int)$a['security_id']; $h = $hl[$sid] ?? null; $notes = $notesBy[$a['key']] ?? []; $last = $notes[0] ?? null; ?>
      <tr>
        <td class="sym"><?= h($a['symbol']) ?><?= $a['exchange'] === 'BSE' ? '<span class="exb">BSE</span>' : '' ?><?= sym_actions($a['symbol'], $d, $a['name'], $h !== null, $a['exchange']) ?>
          <span class="ind"><?= h($a['name']) ?></span>
          <span class="sub"><?= $h ? num($h['close']) . ($h['date'] !== $d ? ' on ' . h(nice_date($h['date'], 'j M')) : '') : 'no prices yet' ?> · <?= $a['weight'] !== null ? num($a['weight'], 1) . '% of portfolio' : '' ?></span></td>
        <?php if (!$h): ?>
          <td colspan="6" class="wait"><?= h(LOAD_HINT) ?></td>
        <?php else: ?>
          <td class="trend"><?= trend_dots($h) ?><span class="lbl <?= label_tone($h['label']) ?>"><?= h($h['label']) ?></span></td>
          <?= tfcell($h['D'], [20, 50, 200], 'D', $h['pats']['D']) ?>
          <?= tfcell($h['W'], [50], 'W', $h['pats']['W']) ?>
          <?= tfcell($h['M'], [50], 'M', $h['pats']['M']) ?>
          <td class="n"><?= $h['from_hi'] !== null ? '<span class="' . tone($h['from_hi']) . '">' . pct($h['from_hi'], 1) . '</span><span class="sub">from high ' . num($h['hi52']) . '</span>' : '–' ?>
            <?= $h['from_lo'] !== null ? '<span class="sub">' . pct($h['from_lo'], 0) . ' over low</span>' : '' ?></td>
          <td class="flags">
            <?php $seen = []; foreach ($h['scans'] as $s): if (isset($seen[$s['scan_code']])) continue; $seen[$s['scan_code']] = 1; ?>
              <span class="scanhit" title="<?= h($s['name']) ?> on <?= h(nice_date($s['scan_date'], 'j M')) ?>"><span class="pchip"><?= (int)$s['priority'] ?></span><?= h($s['name']) ?></span>
            <?php endforeach; ?>
            <?php foreach ($h['alerts'] as [$kind, $txt]): ?><span class="flag <?= $kind ?>"><?= h($txt) ?></span><?php endforeach; ?>
          </td>
        <?php endif; ?>
        <td class="n <?= tone($a['pnl']) ?>"><?= pct($a['pnl_pct'], 1) ?><span class="sub"><?= money($a['pnl']) ?></span></td>
        <td class="yours">
          <?php if ($last): ?><div class="lastv"><?= verdict_chip($last['verdict']) ?><time><?= h(nice_date($last['note_date'], 'j M Y')) ?></time></div>
            <p class="nb"><?= h(mb_strimwidth($last['body'], 0, 140, '…')) ?></p><?php endif; ?>
          <details class="edit"><summary><?= $last ? 'New review' : 'Review' ?></summary>
            <?= note_form($cid, $pid, 'EQ', $sid, $self, true, 'Save review') ?>
            <?php if (count($notes) > 1): ?><ol class="notes small"><?php foreach (array_slice($notes, 1, 5) as $n): ?>
              <li><div class="nh"><time><?= h(nice_date($n['note_date'], 'j M Y')) ?></time><?= verdict_chip($n['verdict']) ?></div><p><?= nl($n['body']) ?></p></li>
            <?php endforeach; ?></ol><?php endif; ?>
          </details>
        </td>
      </tr>
    <?php endforeach; ?>
    </tbody>
  </table>
  </div>
  <?php else: ?>
    <p class="empty">No stocks in this portfolio on <?= h(nice_date($d)) ?>.</p>
  <?php endif; ?>

  <?php if ($mf): ?>
  <section aria-labelledby="h-mf">
    <h2 id="h-mf">Mutual funds</h2>
    <p class="note">The market module has no indicators for funds, so funds are reviewed on returns only.</p>
    <div class="scroll"><table class="rv">
      <thead><tr><th scope="col">Fund</th><th scope="col" class="n">NAV</th><th scope="col" class="n">On cost</th><th scope="col" class="n">XIRR</th>
        <th scope="col" class="n">Weight</th><th scope="col">Your review</th></tr></thead>
      <tbody>
      <?php foreach ($mf as $a): $notes = $notesBy[$a['key']] ?? []; $last = $notes[0] ?? null; ?>
        <tr>
          <td class="sym"><span class="mfname"><?= h($a['name']) ?></span><span class="ind"><?= h(mf_bucket($a['mf_category'])) ?></span></td>
          <td class="n"><?= $a['ltp'] !== null ? num($a['ltp'], 4) . '<span class="sub">' . h(nice_date($a['px_date'], 'j M')) . '</span>' : '<span class="wait">no NAV</span>' ?></td>
          <td class="n <?= tone($a['pnl']) ?>"><?= pct($a['pnl_pct'], 1) ?><span class="sub"><?= money($a['pnl']) ?></span></td>
          <td class="n"><?= $a['xirr'] !== null ? pct($a['xirr'], 1, false) : '–' ?></td>
          <td class="n"><?= $a['weight'] !== null ? num($a['weight'], 1) . '%' : '–' ?></td>
          <td class="yours">
            <?php if ($last): ?><div class="lastv"><?= verdict_chip($last['verdict']) ?><time><?= h(nice_date($last['note_date'], 'j M Y')) ?></time></div>
              <p class="nb"><?= h(mb_strimwidth($last['body'], 0, 140, '…')) ?></p><?php endif; ?>
            <details class="edit"><summary><?= $last ? 'New review' : 'Review' ?></summary><?= note_form($cid, $pid, 'MF', (int)$a['scheme_code'], $self, true, 'Save review') ?></details>
          </td>
        </tr>
      <?php endforeach; ?>
      </tbody>
    </table></div>
  </section>
  <?php endif; ?>
</main>
<?= folio_scripts() ?>
