<?php
// Report: 50 SMA cross trades for one stock (daily, weekly, monthly). Pick a stock; the trades are calculated once,
// saved by data date (sma_cross_run / sma_cross_trade) and shown from the saved result until Refresh is pressed.
declare(strict_types=1);
if (!defined('RC_REPORTS')) { http_response_code(404); exit; }
require_once __DIR__ . '/sma50_lib.php';

function s5_params(): array
{
    $src = $_SERVER['REQUEST_METHOD'] === 'POST' ? $_POST : $_GET;
    $sym = strtoupper(trim((string)($src['sym'] ?? '')));
    $ex = null;
    if (str_contains($sym, ':')) [$ex, $sym] = array_map('trim', explode(':', $sym, 2));
    if (($src['ex'] ?? '') === 'BSE') $ex = 'BSE';
    $sym = preg_replace('/[^A-Z0-9&\-_.]/', '', $sym);
    $run = (int)($src['run'] ?? 0) ?: null;
    $sort = ($_GET['sort'] ?? '') === 'ret' ? 'ret' : 'date';
    return compact('sym', 'ex', 'run', 'sort');
}

function s5_url(array $P, array $over = []): string
{
    return 'reports.php' . url(array_merge(['r' => 'sma50', 'sym' => $P['sym'] ?: null, 'ex' => $P['ex'] === 'BSE' ? 'BSE' : null,
        'run' => $P['run'], 'sort' => $P['sort'] === 'ret' ? 'ret' : null], $over));
}

/** Security for the picked symbol (an equity or an index with prices). */
function s5_security(array $P): ?array
{
    if ($P['sym'] === '') return null;
    $s = find_security($P['sym'], $P['ex']);
    if (!$s && function_exists('resolve_stock') && ($r = resolve_stock(($P['ex'] ? $P['ex'] . ':' : '') . $P['sym']))) {
        $s = q('SELECT * FROM security WHERE security_id = ?', [$r[0]])[0] ?? null;
    }
    return $s;
}

/** Saved run for the stock, calculating (and saving) when there is none for the latest data date. */
function s5_run(array $sec, ?int $run, bool &$fresh): ?array
{
    $sid = (int)$sec['security_id'];
    $fresh = false;
    if ($run) return sc_load($sid, $run);
    sc_ensure_tables();
    $asof = q1('SELECT MAX(trade_date) FROM price_daily WHERE security_id = ?', [$sid]);
    if (!$asof) return null;
    $rid = q1('SELECT run_id FROM sma_cross_run WHERE security_id = ? AND asof = ?', [$sid, $asof]);
    if (!$rid) { $rid = sc_compute($sid); $fresh = true; }
    return $rid ? sc_load($sid, (int)$rid) : null;
}

function s5_same_origin(): bool
{
    $host = $_SERVER['HTTP_HOST'] ?? '';
    $from = $_SERVER['HTTP_ORIGIN'] ?? ($_SERVER['HTTP_REFERER'] ?? '');
    if ($from === '') return true;
    $port = parse_url($from, PHP_URL_PORT);
    return parse_url($from, PHP_URL_HOST) . ($port ? ':' . $port : '') === $host;
}

function s5_yesno($v): string
{
    return $v === null ? '–' : ((int)$v === 1 ? '<span class="up">above</span>' : '<span class="down">below</span>');
}

/** Plain-language pointers from the winners-vs-rest comparison. */
function s5_lessons(array $cmp, string $tf): array
{
    $t = $cmp['top'];
    $r = $cmp['rest'];
    $out = [];
    $gap = fn($a, $b, $min) => $a !== null && $b !== null && abs($a - $b) >= $min;
    if ($gap($t['rsi'], $r['rsi'], 3)) {
        $out[] = sprintf('Big winners began with RSI around <b>%.0f</b> (others %.0f): %s.', $t['rsi'], $r['rsi'],
            $t['rsi'] > $r['rsi'] ? 'momentum was already strong at the cross' : 'they crossed from a calmer, less stretched RSI');
    }
    if ($gap($t['dist'], $r['dist'], 1)) {
        $out[] = sprintf('They closed <b>%s</b> above the 50 SMA on the cross day (others %s): %s.', pct($t['dist'], 1, false), pct($r['dist'], 1, false),
            $t['dist'] > $r['dist'] ? 'a decisive close through the line mattered' : 'entries close to the line worked better than chasing a big candle');
    }
    if ($gap($t['slope_up'], $r['slope_up'], 15)) {
        $out[] = sprintf('The 50 SMA itself was already rising in <b>%.0f%%</b> of big winners (others %.0f%%).', $t['slope_up'], $r['slope_up']);
    }
    if ($gap($t['vol'], $r['vol'], 0.25)) {
        $out[] = sprintf('Volume on the cross bar was <b>%.1fx</b> its 20-bar average (others %.1fx)%s.', $t['vol'], $r['vol'],
            $t['vol'] > $r['vol'] ? ': look for a volume push on the breakout' : '');
    }
    if ($tf === 'D' && $gap($t['wk'], $r['wk'], 15)) {
        $out[] = sprintf('The weekly close was above its own 50 SMA in <b>%.0f%%</b> of big winners (others %.0f%%): %s.', $t['wk'], $r['wk'],
            $t['wk'] > $r['wk'] ? 'take daily crosses in the direction of the weekly trend' : 'big daily moves came while the weekly trend was still repairing');
    }
    if ($tf !== 'M' && $gap($t['mo'], $r['mo'], 15)) {
        $out[] = sprintf('The monthly close was above its 50 SMA in <b>%.0f%%</b> of big winners (others %.0f%%).', $t['mo'], $r['mo']);
    }
    if ($gap($t['chop'], $r['chop'], 0.5)) {
        $out[] = sprintf('Before a big winner there were <b>%.1f</b> earlier crosses in the previous 20 bars (others %.1f)%s.', $t['chop'], $r['chop'],
            $t['chop'] < $r['chop'] ? ': a clean first cross beats a choppy zone of repeated crosses' : ': winners often came after a base of false starts');
    }
    return $out;
}

function s5_tf_section(string $tf, array $run, array $P): string
{
    $trades = $run['trades'][$tf] ?? [];
    $S = $run['summary'][$tf] ?? [];
    $unit = SC_UNIT[$tf];
    $best = null;
    $longest = null;
    foreach ($trades as $t) {
        if ($best === null || (float)$t['ret_pct'] > (float)$best['ret_pct']) $best = $t;
        if ($longest === null || (int)$t['bars'] > (int)$longest['bars']) $longest = $t;
    }
    $cmp = sc_compare($trades);
    $rows = $trades;
    if ($P['sort'] === 'ret') usort($rows, fn($a, $b) => (float)$b['ret_pct'] <=> (float)$a['ret_pct']);
    else $rows = array_reverse($rows);                         // newest first
    ob_start(); ?>
<section class="sc-tf" id="tf-<?= $tf ?>">
  <h2><?= SC_TF[$tf] ?> <span class="sub"><?= count($trades) ?> trade<?= count($trades) === 1 ? '' : 's' ?><?= !empty($S['first_bar']) ? ' since ' . h(nice_date($S['first_bar'], 'M Y')) : '' ?></span></h2>
  <?php if (!$trades): ?>
    <p class="empty">No 50 SMA bullish cross on the <?= strtolower(SC_TF[$tf]) ?> chart<?= $tf === 'M' ? ' (a monthly 50 SMA needs more than 4 years of history)' : '' ?>.</p>
  <?php else: ?>
  <div class="sc-top">
    <div class="sc-best">
      <span class="lbl">Top trade</span>
      <span class="big <?= tone($best['ret_pct']) ?>"><?= pct($best['ret_pct'], 1) ?></span>
      <span><?= h(nice_date($best['entry_date'], 'j M Y')) ?> @ <?= num($best['entry_price']) ?> →
        <?= $best['exit_date'] ? h(nice_date($best['exit_date'], 'j M Y')) . ' @ ' . num($best['exit_price']) : '<b>still running</b>, last ' . num($best['last_price']) ?></span>
      <span class="sub"><?= number_format((int)$best['bars']) ?> <?= $unit ?> · best point <?= pct($best['max_up_pct'], 1) ?> · deepest dip <?= pct($best['max_dn_pct'], 1) ?></span>
      <span class="sub">At entry: RSI <?= num($best['rsi_entry'], 0) ?> · <?= pct($best['dist_sma_pct'], 1) ?> above SMA · SMA slope <?= pct($best['sma_slope_pct'], 1) ?> · volume <?= $best['vol_ratio'] === null ? '–' : number_format((float)$best['vol_ratio'], 1) . 'x' ?></span>
    </div>
    <dl class="sc-stats">
      <div><dt>Win rate</dt><dd><?= $S['win_rate'] === null ? '–' : number_format($S['win_rate'], 0) . '%' ?></dd></div>
      <div><dt>Avg trade</dt><dd class="<?= tone($S['avg_ret']) ?>"><?= pct($S['avg_ret'], 1) ?></dd></div>
      <div><dt>Avg win / loss</dt><dd><span class="up"><?= pct($S['avg_win'], 1) ?></span> / <span class="down"><?= pct($S['avg_loss'], 1) ?></span></dd></div>
      <div><dt>Avg held</dt><dd><?= $S['avg_bars'] === null ? '–' : number_format($S['avg_bars'], 0) . ' ' . $unit ?></dd></div>
      <div><dt>Longest</dt><dd><?= number_format((int)$longest['bars']) ?> <?= $unit ?><span class="sub"><?= pct($longest['ret_pct'], 1) ?></span></dd></div>
      <div><dt>All trades compounded</dt><dd class="<?= tone($S['compound']) ?>"><?= pct($S['compound'], 0) ?></dd></div>
      <div><dt>Buy &amp; hold from 1st cross</dt><dd class="<?= tone($S['buy_hold']) ?>"><?= pct($S['buy_hold'], 0) ?></dd></div>
    </dl>
  </div>

  <?php if ($cmp): $lessons = s5_lessons($cmp, $tf); ?>
  <div class="sc-learn">
    <h3>How the big winners started <span class="sub">top <?= $cmp['k'] ?> trades by return vs the other <?= $cmp['rest']['n'] ?>, conditions on the cross bar</span></h3>
    <div class="scroll">
    <table class="sc-cmp">
      <thead><tr><th scope="col"></th><th class="n" scope="col">Avg return</th><th class="n" scope="col">Avg held</th><th class="n" scope="col">RSI</th>
        <th class="n" scope="col">Above SMA</th><th class="n" scope="col">SMA rising</th><th class="n" scope="col">Volume</th>
        <?php if ($tf === 'D'): ?><th class="n" scope="col">Weekly above</th><?php endif; ?>
        <?php if ($tf !== 'M'): ?><th class="n" scope="col">Monthly above</th><?php endif; ?>
        <th class="n" scope="col">Earlier crosses</th></tr></thead>
      <tbody>
      <?php foreach (['top' => 'Big winners', 'rest' => 'The rest'] as $k => $lbl): $g = $cmp[$k]; ?>
        <tr class="<?= $k === 'top' ? 'win' : '' ?>"><th scope="row"><?= $lbl ?> <span class="sub"><?= $g['n'] ?></span></th>
          <td class="n <?= tone($g['ret']) ?>"><?= pct($g['ret'], 1) ?></td>
          <td class="n"><?= $g['bars'] === null ? '–' : number_format($g['bars'], 0) ?></td>
          <td class="n"><?= num($g['rsi'], 0) ?></td>
          <td class="n"><?= pct($g['dist'], 1, false) ?></td>
          <td class="n"><?= $g['slope_up'] === null ? '–' : number_format($g['slope_up'], 0) . '%' ?></td>
          <td class="n"><?= $g['vol'] === null ? '–' : number_format($g['vol'], 1) . 'x' ?></td>
          <?php if ($tf === 'D'): ?><td class="n"><?= $g['wk'] === null ? '–' : number_format($g['wk'], 0) . '%' ?></td><?php endif; ?>
          <?php if ($tf !== 'M'): ?><td class="n"><?= $g['mo'] === null ? '–' : number_format($g['mo'], 0) . '%' ?></td><?php endif; ?>
          <td class="n"><?= $g['chop'] === null ? '–' : number_format($g['chop'], 1) ?></td></tr>
      <?php endforeach; ?>
      </tbody>
    </table>
    </div>
    <?php if ($lessons): ?><ul class="sc-lessons"><?php foreach ($lessons as $l): ?><li><?= $l ?></li><?php endforeach; ?></ul>
    <?php else: ?><p class="sub">Entry conditions of the big winners look much like the rest here: the edge came from holding, not from the setup.</p><?php endif; ?>
  </div>
  <?php endif; ?>

  <details class="sc-list" <?= $tf === 'D' ? '' : 'open' ?>>
    <summary>All <?= count($trades) ?> <?= strtolower(SC_TF[$tf]) ?> trades
      <span class="sub">(<?= $P['sort'] === 'ret' ? 'best first' : 'newest first' ?>,
        <a href="<?= h(s5_url($P, ['sort' => $P['sort'] === 'ret' ? null : 'ret'])) ?>#tf-<?= $tf ?>">sort by <?= $P['sort'] === 'ret' ? 'date' : 'return' ?></a>)</span></summary>
    <div class="scroll">
    <table class="sc-trades">
      <thead><tr><th class="n" scope="col">#</th><th scope="col">Bullish cross</th><th scope="col">Bearish cross</th><th class="n" scope="col">Held</th>
        <th class="n" scope="col">Return</th><th class="n" scope="col">Best</th><th class="n" scope="col">Worst</th>
        <th class="n" scope="col">RSI</th><th class="n" scope="col">Above SMA</th><th class="n" scope="col">SMA slope</th><th class="n" scope="col">Volume</th>
        <?php if ($tf === 'D'): ?><th scope="col">Weekly</th><?php endif; ?><?php if ($tf !== 'M'): ?><th scope="col">Monthly</th><?php endif; ?>
        <th class="n" scope="col">Earlier crosses</th></tr></thead>
      <tbody>
      <?php foreach ($rows as $t): $isBest = (int)$t['seq'] === (int)$best['seq']; ?>
        <tr class="<?= $isBest ? 'best' : '' ?><?= $t['exit_date'] === null ? ' running' : '' ?>">
          <td class="n"><?= (int)$t['seq'] ?></td>
          <td class="dt"><?= h(nice_date($t['entry_date'], 'j M Y')) ?><span class="sub">@ <?= num($t['entry_price']) ?></span></td>
          <td class="dt"><?php if ($t['exit_date']): ?><?= h(nice_date($t['exit_date'], 'j M Y')) ?><span class="sub">@ <?= num($t['exit_price']) ?></span>
            <?php else: ?><b>running</b><span class="sub">last <?= num($t['last_price']) ?></span><?php endif; ?></td>
          <td class="n"><?= number_format((int)$t['bars']) ?></td>
          <td class="n strong <?= tone($t['ret_pct']) ?>"><?= pct($t['ret_pct'], 1) ?></td>
          <td class="n up"><?= pct($t['max_up_pct'], 1) ?></td>
          <td class="n down"><?= pct($t['max_dn_pct'], 1) ?></td>
          <td class="n"><?= num($t['rsi_entry'], 0) ?></td>
          <td class="n"><?= pct($t['dist_sma_pct'], 1, false) ?></td>
          <td class="n <?= tone($t['sma_slope_pct']) ?>"><?= pct($t['sma_slope_pct'], 1) ?></td>
          <td class="n"><?= $t['vol_ratio'] === null ? '–' : number_format((float)$t['vol_ratio'], 1) . 'x' ?></td>
          <?php if ($tf === 'D'): ?><td><?= s5_yesno($t['wk_above']) ?></td><?php endif; ?>
          <?php if ($tf !== 'M'): ?><td><?= s5_yesno($t['mo_above']) ?></td><?php endif; ?>
          <td class="n"><?= (int)$t['prior_crosses'] ?></td>
        </tr>
      <?php endforeach; ?>
      </tbody>
    </table>
    </div>
  </details>
  <?php endif; ?>
</section>
<?php
    return ob_get_clean();
}

return [
    'csv' => function (): array {
        $P = s5_params();
        $sec = s5_security($P);
        $fresh = false;
        $run = $sec ? s5_run($sec, $P['run'], $fresh) : null;
        $out = [['Symbol', 'Timeframe', '#', 'Bullish cross', 'Entry close', 'Bearish cross', 'Exit close', 'Last close', 'Bars held', 'Return %',
                 'Best %', 'Worst %', 'RSI at entry', 'Above SMA %', 'SMA slope 5 bars %', 'Volume vs 20 bars', 'Weekly above 50 SMA',
                 'Monthly above 50 SMA', 'Earlier crosses (20 bars)', 'Data as of']];
        if (!$run) return $out;
        $yn = fn($v) => $v === null ? '' : ((int)$v ? 'yes' : 'no');
        foreach ($run['trades'] as $tf => $trades) {
            foreach ($trades as $t) {
                $out[] = [$sec['symbol'], SC_TF[$tf], $t['seq'], $t['entry_date'], $t['entry_price'], $t['exit_date'] ?? 'running', $t['exit_price'],
                    $t['last_price'], $t['bars'], $t['ret_pct'], $t['max_up_pct'], $t['max_dn_pct'], $t['rsi_entry'], $t['dist_sma_pct'],
                    $t['sma_slope_pct'], $t['vol_ratio'], $yn($t['wk_above']), $yn($t['mo_above']), $t['prior_crosses'], $run['asof']];
            }
        }
        return $out;
    },

    'render' => function (): string {
        $P = s5_params();
        $msg = '';
        if ($_SERVER['REQUEST_METHOD'] === 'POST') {             // Refresh: recalculate and save, then show the saved result
            if (!s5_same_origin()) { http_response_code(403); return '<p class="flash">Not allowed.</p>'; }
            $sec = s5_security($P);
            if ($sec) {
                $t0 = microtime(true);
                $rid = sc_compute((int)$sec['security_id']);
                header('Location: ' . s5_url(array_merge($P, ['run' => null]), ['msg' => $rid
                    ? sprintf('Recalculated %s in %.1f s.', $sec['symbol'], microtime(true) - $t0) : 'No price data to calculate.']), true, 303);
                exit;
            }
            $msg = 'Pick a stock first.';
        }
        $sec = s5_security($P);
        $fresh = false;
        $run = $sec ? s5_run($sec, $P['run'], $fresh) : null;
        $runs = $sec && has_table('sma_cross_run')
            ? q('SELECT run_id, asof, computed_at FROM sma_cross_run WHERE security_id = ? ORDER BY asof DESC LIMIT 30', [(int)$sec['security_id']]) : [];
        $syms = q("SELECT symbol, exchange, name FROM v_universe WHERE sec_type IN ('EQ', 'INDEX') ORDER BY symbol");
        $note = (string)($_GET['msg'] ?? '');
        ob_start(); ?>
<section class="rep-head">
  <div>
    <h1>50 SMA cross trades<?= $sec ? ': ' . h($sec['symbol']) : '' ?></h1>
    <p class="rule">Buy on the close that crosses <b>above</b> the 50 SMA, sell on the first close back <b>below</b> it, on the daily,
      weekly and monthly charts. Shows every such trade, the top run, and what the cross bar looked like for the big winners,
      so you can see how to catch the next one. Results are saved by data date; press <b>Refresh</b> to recalculate.</p>
  </div>
  <form method="get" class="rep-controls">
    <input type="hidden" name="r" value="sma50">
    <label>Stock <input type="text" name="sym" value="<?= h($sec ? ($sec['exchange'] === 'BSE' ? 'BSE:' : '') . $sec['symbol'] : $P['sym']) ?>"
      list="sc-syms" placeholder="e.g. TCS" size="14" autocomplete="off" required <?= $sec ? '' : 'autofocus' ?>></label>
    <datalist id="sc-syms"><?php foreach ($syms as $s): ?><option value="<?= h(($s['exchange'] === 'BSE' ? 'BSE:' : '') . $s['symbol']) ?>"><?= h($s['name'] ?? '') ?></option><?php endforeach; ?></datalist>
    <button type="submit" class="btn go">Analyse</button>
    <?php if ($run): ?><a class="btn" href="<?= h(s5_url($P, ['run' => (int)$run['run_id'], 'csv' => 1])) ?>">Download CSV</a><?php endif; ?>
  </form>
</section>
<?php if ($msg !== '' || $note !== ''): ?><p class="flash"><?= h($msg ?: $note) ?></p><?php endif; ?>

<?php if ($P['sym'] === ''): ?>
  <p class="empty">Type a stock symbol above (suggestions list the tracked stocks), or use <b>50 SMA trades</b> on a stock page.</p>
<?php elseif (!$sec): ?>
  <p class="empty">No stock called “<?= h($P['sym']) ?>”.</p>
<?php elseif (!$run): ?>
  <p class="empty"><?= h($sec['symbol']) ?> has no price history yet. <?= h(LOAD_HINT) ?></p>
<?php else:
    $latest = q1('SELECT MAX(trade_date) FROM price_daily WHERE security_id = ?', [(int)$sec['security_id']]); ?>
<section class="sc-run">
  <div>
    <a class="sym" href="<?= h(stock_url($sec['symbol'], $sec['exchange'])) ?>"><?= h($sec['symbol']) ?></a>
    <?= sym_actions($sec['symbol'], null, $sec['name'], true, $sec['exchange']) ?>
    <span class="ind"><?= h($sec['name'] ?? '') ?></span>
  </div>
  <div class="sc-meta">
    <span>Data to <b><?= h(nice_date($run['asof'], 'j M Y')) ?></b> · calculated <?= h(date('j M Y, H:i', strtotime($run['computed_at']))) ?><?= $fresh ? ' (just now)' : ' (saved result)' ?></span>
    <?php if ($latest && $latest > $run['asof']): ?><span class="flag sl">Newer prices to <?= h(nice_date($latest, 'j M')) ?>: refresh</span><?php endif; ?>
    <?php if (count($runs) > 1): ?>
      <form method="get" class="inline"><input type="hidden" name="r" value="sma50"><input type="hidden" name="sym" value="<?= h($sec['symbol']) ?>">
        <?php if ($sec['exchange'] === 'BSE'): ?><input type="hidden" name="ex" value="BSE"><?php endif; ?>
        <label>Saved <select name="run" onchange="this.form.submit()"><?php foreach ($runs as $r): ?>
          <option value="<?= (int)$r['run_id'] ?>"<?= (int)$r['run_id'] === (int)$run['run_id'] ? ' selected' : '' ?>><?= h(nice_date($r['asof'], 'j M Y')) ?></option><?php endforeach; ?></select></label>
      </form>
    <?php endif; ?>
    <form method="post" action="<?= h(s5_url($P, ['run' => null, 'sort' => null])) ?>" class="inline">
      <input type="hidden" name="sym" value="<?= h($sec['symbol']) ?>"><?php if ($sec['exchange'] === 'BSE'): ?><input type="hidden" name="ex" value="BSE"><?php endif; ?>
      <button type="submit" class="btn">Refresh</button>
    </form>
  </div>
  <nav class="sc-jump" aria-label="Timeframes"><?php foreach (SC_TF as $k => $v): ?>
    <a href="#tf-<?= $k ?>"><?= $v ?> <span class="sub"><?= count($run['trades'][$k]) ?></span></a><?php endforeach; ?></nav>
</section>
<?php foreach (array_keys(SC_TF) as $tf) echo s5_tf_section($tf, $run, $P); ?>
<p class="foot-note">Entry and exit at the closing price of the crossing bar; no costs. A trade without a bearish cross yet is <b>running</b>, valued at the
  latest close (on weekly and monthly charts the latest bar may still be forming). Best / worst use the highs and lows while the trade was open.
  “Weekly / Monthly above” is the last <i>completed</i> higher-timeframe bar before the cross, so there is no look-ahead. “Earlier crosses” counts
  bullish crosses in the 20 bars before: high numbers mean a choppy zone around the line.</p>
<?php endif;
        return ob_get_clean();
    },
];
