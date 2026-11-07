<?php
/**
 * Shared code for the backtest pages: bt.php (hub: saved runs) and every bt-*.php (one backtest each).
 *
 * Results are saved in DB_NAME (rcstock) in two tables, created on first use:
 *   bt_run    one row per run: type, name, symbol, parameters (JSON), summary (JSON)
 *   bt_trade  its trades: entry / exit day, exit reason, credit, exit value, P&L, detail (legs + day-by-day path, JSON)
 * Market data: tblfo (NSE F&O bhavcopy), found through oc_lib.php.
 *
 * To add a backtest: write bt-<code>.php (form + engine, saves through bt_save_run) and add it to BT_TYPES.
 */
declare(strict_types=1);
require_once __DIR__ . '/oc_lib.php';

const BT_TYPES = [
    'ss' => ['file' => 'bt-ss.php', 'name' => 'Short straddle / strangle',
        'desc' => 'Sell CE + PE around ATM, optional hedge wings. SL / PT as % of the credit. Intraday or hold to expiry.'],
    'stdl' => ['file' => 'bt-stdl.php', 'name' => 'Straddle tracker',
        'desc' => 'Each day of the chosen expiries: ATM straddle cost at the open, its value at the day close and at expiry, with the underlying move. A report - not saved.'],
];

const BT_CE = "('CE','C','CALL')";
const BT_PE = "('PE','P','PUT')";

function bt_t(string $t): string
{
    return '`' . str_replace('`', '', oc_main_db()) . "`.`$t`";
}

function bt_fo(): string
{
    return oc_table('tblfo');
}

function bt_schema(): void
{
    static $done = false;
    if ($done) return;
    $done = true;
    $pdo = oc_pdo(false);
    $pdo->exec('CREATE TABLE IF NOT EXISTS ' . bt_t('bt_run') . " (
        id         INT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
        bt_type    VARCHAR(20)   NOT NULL COMMENT 'ss = short straddle, ...',
        name       VARCHAR(160)  NOT NULL,
        sym        VARCHAR(30)   NOT NULL,
        params     LONGTEXT      NOT NULL COMMENT 'JSON',
        summary    LONGTEXT      NULL     COMMENT 'JSON',
        n_trades   INT           NOT NULL DEFAULT 0,
        total_pnl  DECIMAL(16,2) NOT NULL DEFAULT 0,
        date_from  DATE          NULL,
        date_to    DATE          NULL,
        note       VARCHAR(500)  NULL,
        created_at DATETIME      DEFAULT CURRENT_TIMESTAMP,
        KEY ix_btrun_type (bt_type, sym)
    ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='saved backtest runs (bt.php)'");
    $pdo->exec('CREATE TABLE IF NOT EXISTS ' . bt_t('bt_trade') . " (
        id          INT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
        run_id      INT UNSIGNED  NOT NULL,
        seq         INT           NOT NULL,
        expdt       DATE          NULL,
        entry_dt    DATE          NOT NULL,
        exit_dt     DATE          NULL,
        exit_reason VARCHAR(20)   NULL,
        label       VARCHAR(200)  NULL,
        credit      DECIMAL(12,2) NULL COMMENT 'net premium per unit at entry',
        exit_value  DECIMAL(12,2) NULL COMMENT 'net premium per unit at exit',
        pnl         DECIMAL(14,2) NOT NULL DEFAULT 0,
        detail      LONGTEXT      NULL COMMENT 'legs and day-by-day path, JSON',
        KEY ix_bttrade_run (run_id, seq)
    ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='trades of bt_run'");
}

// ------------------------------------------------------------------ JSON helpers
function bt_out($data): void
{
    header('Content-Type: application/json; charset=utf-8');
    header('Cache-Control: no-store');
    echo json_encode(['ok' => true, 'data' => $data], JSON_UNESCAPED_SLASHES | JSON_PRESERVE_ZERO_FRACTION | JSON_INVALID_UTF8_SUBSTITUTE);
    exit;
}

function bt_fail(string $msg, int $code = 400): void
{
    header('Content-Type: application/json; charset=utf-8');
    http_response_code($code);
    echo json_encode(['ok' => false, 'error' => $msg], JSON_UNESCAPED_SLASHES);
    exit;
}

function bt_body(): array
{
    $j = json_decode((string)file_get_contents('php://input'), true);
    return is_array($j) ? $j : $_POST;
}

function bt_d($v): string
{
    return substr((string)$v, 0, 10);
}

// ------------------------------------------------------------------ market data
/** Every option expiry of a symbol: [expdt => ['monthly' => bool, 'first' => d, 'last' => d]], cached until tblfo gets a newer day. */
function bt_expiries(string $sym): array
{
    $fo = bt_fo();
    $latest = bt_d(oc_q1("SELECT MAX(dt) FROM $fo"));
    $dir = rtrim(sys_get_temp_dir(), '/\\') . DIRECTORY_SEPARATOR . 'oc_cache';
    $file = $dir . DIRECTORY_SEPARATOR . 'btexp_' . preg_replace('/[^A-Z0-9_-]/', '_', $sym) . '_' . md5($fo . $latest) . '.json';
    if (is_file($file)) {
        $j = json_decode((string)file_get_contents($file), true);
        if (is_array($j) && $j) return $j;
    }
    $out = [];
    foreach (oc_q("SELECT expdt, MIN(dt) AS first, MAX(dt) AS last,
                          MAX(CASE WHEN UPPER(opt) IN ('XX','FUT') THEN 1 ELSE 0 END) AS fut,
                          MAX(CASE WHEN UPPER(opt) IN " . BT_CE . " THEN 1 ELSE 0 END) AS opt
                   FROM $fo WHERE sym = ? GROUP BY expdt ORDER BY expdt", [$sym]) as $r) {
        if (!(int)$r['opt']) continue;
        $out[bt_d($r['expdt'])] = ['monthly' => (bool)(int)$r['fut'], 'first' => bt_d($r['first']), 'last' => bt_d($r['last'])];
    }
    ksort($out);
    if ($out) {
        if (!is_dir($dir)) @mkdir($dir, 0777, true);
        @file_put_contents($file, json_encode($out));
    }
    return $out;
}

/** The expiry before $e: the previous monthly for $rule 'monthly', the previous of any kind for 'any'. */
function bt_prev_expiry(array $E, string $e, string $rule): ?string
{
    $prev = null;
    foreach ($E as $x => $info) {
        if ($x >= $e) break;
        if ($rule === 'any' || $info['monthly']) $prev = $x;
    }
    return $prev;
}

/** Underlying close per day (tblfo.cash) between two dates. */
function bt_spots(string $sym, string $from, string $to): array
{
    $s = [];
    foreach (oc_q('SELECT dt, MAX(cash) AS cash FROM ' . bt_fo() . ' WHERE sym = ? AND dt BETWEEN ? AND ? AND cash > 0 GROUP BY dt ORDER BY dt',
        [$sym, $from, $to]) as $r) {
        $s[bt_d($r['dt'])] = (float)$r['cash'];
    }
    return oc_spot_merge($sym, $s, $from, $to)[0];                 // tblcm close first, F&O underlying otherwise
}

// ------------------------------------------------------------------ results
/** Summary stats over trades (each with pnl, exit_dt, exit_reason, credit, entry_dt). */
function bt_summary(array $trades): array
{
    $n = count($trades);
    $s = ['trades' => $n, 'wins' => 0, 'losses' => 0, 'win_rate' => null, 'total' => 0.0, 'avg' => null, 'avg_win' => null, 'avg_loss' => null,
        'best' => null, 'worst' => null, 'max_dd' => 0.0, 'profit_factor' => null, 'avg_days' => null, 'by_reason' => [],
        'max_win_streak' => 0, 'max_loss_streak' => 0];
    if (!$n) return $s;
    usort($trades, static fn($a, $b) => [$a['exit_dt'] ?? $a['entry_dt'], $a['entry_dt']] <=> [$b['exit_dt'] ?? $b['entry_dt'], $b['entry_dt']]);
    $gw = 0.0; $gl = 0.0; $cum = 0.0; $peak = 0.0; $days = 0; $ws = 0; $ls = 0;
    foreach ($trades as $t) {
        $p = (float)$t['pnl'];
        $s['total'] += $p;
        if ($p > 0) { $s['wins']++; $gw += $p; $ws++; $ls = 0; } elseif ($p < 0) { $s['losses']++; $gl += -$p; $ls++; $ws = 0; }
        $s['max_win_streak'] = max($s['max_win_streak'], $ws);
        $s['max_loss_streak'] = max($s['max_loss_streak'], $ls);
        $s['best'] = $s['best'] === null ? $p : max($s['best'], $p);
        $s['worst'] = $s['worst'] === null ? $p : min($s['worst'], $p);
        $cum += $p; $peak = max($peak, $cum); $s['max_dd'] = min($s['max_dd'], $cum - $peak);
        $days += (int)round((strtotime($t['exit_dt'] ?? $t['entry_dt']) - strtotime($t['entry_dt'])) / 86400);
        $r = $t['exit_reason'] ?? '';
        $s['by_reason'][$r] = $s['by_reason'][$r] ?? ['n' => 0, 'pnl' => 0.0];
        $s['by_reason'][$r]['n']++;
        $s['by_reason'][$r]['pnl'] = round($s['by_reason'][$r]['pnl'] + $p, 2);
    }
    $s['total'] = round($s['total'], 2);
    $s['avg'] = round($s['total'] / $n, 2);
    $s['win_rate'] = round($s['wins'] / $n * 100, 1);
    $s['avg_win'] = $s['wins'] ? round($gw / $s['wins'], 2) : null;
    $s['avg_loss'] = $s['losses'] ? round(-$gl / $s['losses'], 2) : null;
    $s['profit_factor'] = $gl > 0 ? round($gw / $gl, 2) : null;
    $s['max_dd'] = round($s['max_dd'], 2);
    $s['avg_days'] = round($days / $n, 1);
    return $s;
}

/** Save a run and its trades; returns the run id. */
function bt_save_run(string $type, string $name, string $sym, array $params, array $summary, array $trades): int
{
    bt_schema();
    $pdo = oc_pdo(false);
    $from = $trades ? min(array_map(static fn($t) => $t['entry_dt'], $trades)) : null;
    $to = $trades ? max(array_map(static fn($t) => $t['exit_dt'] ?? $t['entry_dt'], $trades)) : null;
    $pdo->beginTransaction();
    try {
        $st = $pdo->prepare('INSERT INTO ' . bt_t('bt_run') . ' (bt_type, name, sym, params, summary, n_trades, total_pnl, date_from, date_to)
                             VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)');
        $st->execute([$type, mb_substr($name, 0, 160), $sym, json_encode($params, JSON_UNESCAPED_SLASHES), json_encode($summary, JSON_UNESCAPED_SLASHES),
            count($trades), $summary['total'] ?? 0, $from, $to]);
        $id = (int)$pdo->lastInsertId();
        foreach (array_chunk($trades, 200) as $chunk) {
            $sql = 'INSERT INTO ' . bt_t('bt_trade') . ' (run_id, seq, expdt, entry_dt, exit_dt, exit_reason, label, credit, exit_value, pnl, detail) VALUES '
                . implode(',', array_fill(0, count($chunk), '(?,?,?,?,?,?,?,?,?,?,?)'));
            $args = [];
            foreach ($chunk as $t) {
                array_push($args, $id, $t['seq'], $t['expdt'] ?? null, $t['entry_dt'], $t['exit_dt'] ?? null, $t['exit_reason'] ?? null,
                    mb_substr((string)($t['label'] ?? ''), 0, 200), $t['credit'] ?? null, $t['exit_value'] ?? null, $t['pnl'],
                    json_encode($t['detail'] ?? null, JSON_UNESCAPED_SLASHES | JSON_PRESERVE_ZERO_FRACTION));
            }
            $pdo->prepare($sql)->execute($args);
        }
        $pdo->commit();
    } catch (Throwable $e) {
        $pdo->rollBack();
        throw $e;
    }
    return $id;
}

/** A saved run with its trades, as the result view (bt_view.js) expects it. */
function bt_load_run(int $id): ?array
{
    bt_schema();
    $r = oc_q('SELECT * FROM ' . bt_t('bt_run') . ' WHERE id = ?', [$id], false);
    if (!$r) return null;
    $r = $r[0];
    $trades = array_map(static function ($t) {
        return ['seq' => (int)$t['seq'], 'expdt' => $t['expdt'] ? bt_d($t['expdt']) : null, 'entry_dt' => bt_d($t['entry_dt']),
            'exit_dt' => $t['exit_dt'] ? bt_d($t['exit_dt']) : null, 'exit_reason' => $t['exit_reason'], 'label' => $t['label'],
            'credit' => $t['credit'] === null ? null : (float)$t['credit'], 'exit_value' => $t['exit_value'] === null ? null : (float)$t['exit_value'],
            'pnl' => (float)$t['pnl'], 'detail' => json_decode((string)$t['detail'], true)];
    }, oc_q('SELECT * FROM ' . bt_t('bt_trade') . ' WHERE run_id = ? ORDER BY seq', [$id], false));
    return bt_run_row($r) + ['trades' => $trades];
}

function bt_run_row(array $r): array
{
    return ['id' => (int)$r['id'], 'type' => $r['bt_type'], 'type_name' => BT_TYPES[$r['bt_type']]['name'] ?? $r['bt_type'],
        'name' => $r['name'], 'sym' => $r['sym'], 'params' => json_decode((string)$r['params'], true),
        'summary' => json_decode((string)$r['summary'], true), 'n_trades' => (int)$r['n_trades'], 'total_pnl' => (float)$r['total_pnl'],
        'from' => $r['date_from'] ? bt_d($r['date_from']) : null, 'to' => $r['date_to'] ? bt_d($r['date_to']) : null,
        'note' => $r['note'], 'created_at' => (string)$r['created_at']];
}

/** The shared <style> of the bt pages. */
function bt_style(): string
{
    return <<<'CSS'
<style>
:root {
  --bg: #f3f5f8; --card: #fff; --ink: #172033; --muted: #667085; --line: #e2e6ec; --soft: #f6f8fb; --soft2: #eef2f7;
  --accent: #1f5fbf; --buy: #0d8457; --buy-bg: #e3f4ec; --sell: #c2372a; --sell-bg: #fbe8e5; --sel: #fff3c4;
  --s1: #1f5fbf; --s2: #0d8457; --s3: #c2372a; --s4: #b7791f; --s5: #7a3fb0; --s6: #138a9e;
  --sans: "Segoe UI", system-ui, Roboto, Arial, sans-serif;
}
@media (prefers-color-scheme: dark) {
  :root:not([data-theme="light"]) {
    --bg: #0f1216; --card: #171b21; --ink: #e5e8ec; --muted: #98a1ad; --line: #2a3038; --soft: #1d2229; --soft2: #232932;
    --accent: #5b9bf0; --buy: #3ccf91; --buy-bg: #11301f; --sell: #ff6e61; --sell-bg: #3a1a17; --sel: #3d3511;
    --s1: #5b9bf0; --s2: #3ccf91; --s3: #ff6e61; --s4: #e0a84a; --s5: #b58ae6; --s6: #4cc3d6;
  }
}
* { box-sizing: border-box; }
[hidden] { display: none !important; }
body { margin: 0; background: var(--bg); color: var(--ink); font: 13px/1.4 var(--sans); }
button, input, select, textarea { font: inherit; color: var(--ink); }
input, select, textarea { background: var(--card); border: 1px solid var(--line); border-radius: 6px; padding: 5px 7px; }
button { cursor: pointer; border: 1px solid var(--line); background: var(--soft); border-radius: 6px; padding: 5px 12px; }
button.primary { background: var(--accent); border-color: var(--accent); color: #fff; font-weight: 600; }
button.danger { color: var(--sell); }
button.ghost { background: transparent; } button.tiny { padding: 1px 8px; font-size: 12px; }
button:disabled { opacity: .5; cursor: default; }
a { color: var(--accent); text-decoration: none; } a:hover { text-decoration: underline; }
.muted { color: var(--muted); } .small { font-size: 12px; } .pos { color: var(--buy); } .neg { color: var(--sell); }
header { background: var(--card); border-bottom: 1px solid var(--line); padding: 10px 16px; display: flex; align-items: center; gap: 14px; flex-wrap: wrap; }
header h1 { font-size: 16px; margin: 0; }
main { max-width: 1500px; margin: 0 auto; padding: 12px 16px 40px; }
.card { background: var(--card); border: 1px solid var(--line); border-radius: 10px; margin-bottom: 12px; }
.card-h { display: flex; align-items: center; gap: 10px; flex-wrap: wrap; padding: 8px 12px; border-bottom: 1px solid var(--line); }
.card-h h2 { font-size: 14px; margin: 0; } .grow { flex: 1; }
.card-b { padding: 10px 12px; }
.form { display: grid; grid-template-columns: repeat(auto-fill, minmax(150px, 1fr)); gap: 10px 12px; align-items: end; }
.form label { display: block; font-size: 11px; color: var(--muted); text-transform: uppercase; letter-spacing: .4px; margin-bottom: 3px; }
.form input, .form select { width: 100%; }
.form .run { display: flex; gap: 8px; }
.desc { margin-top: 8px; font-size: 12px; color: var(--muted); }
.scroll { overflow-x: auto; }
table.t { border-collapse: collapse; width: 100%; font-variant-numeric: tabular-nums; }
table.t th, table.t td { padding: 4px 8px; border-bottom: 1px solid var(--line); text-align: right; white-space: nowrap; }
table.t th { font-size: 11px; color: var(--muted); font-weight: 600; text-transform: uppercase; letter-spacing: .3px; background: var(--soft); }
table.t td.l, table.t th.l { text-align: left; }
table.t td.gl, table.t th.gl { border-left: 2px solid var(--line); }
table.click tbody tr { cursor: pointer; } table.click tbody tr:hover td { background: var(--soft); }
table.t tr.sel td { background: var(--sel) !important; }
table.t tr.sub td { background: var(--soft); white-space: normal; }
.two { display: grid; grid-template-columns: 2fr 1fr; gap: 12px; }
@media (max-width: 1000px) { .two { grid-template-columns: 1fr; } }
.chart svg { width: 100%; height: 240px; display: block; }
.legend { display: flex; gap: 14px; flex-wrap: wrap; font-size: 12px; margin: 4px 0 0; }
.legend i { display: inline-block; width: 14px; height: 3px; border-radius: 2px; vertical-align: middle; margin-right: 5px; }
.kpis { display: flex; gap: 8px; flex-wrap: wrap; }
.kpi { background: var(--soft); border-radius: 8px; padding: 5px 12px; min-width: 100px; }
.kpi .k { font-size: 10px; color: var(--muted); text-transform: uppercase; letter-spacing: .3px; } .kpi .v { font-weight: 700; font-size: 15px; font-variant-numeric: tabular-nums; }
.chips { display: flex; gap: 6px; flex-wrap: wrap; }
.chip { background: var(--soft2); border-radius: 999px; padding: 1px 9px; font-size: 12px; }
.seg { display: inline-flex; } .seg button { border-radius: 0; margin-left: -1px; } .seg button:first-child { border-radius: 6px 0 0 6px; margin-left: 0; }
.seg button:last-child { border-radius: 0 6px 6px 0; } .seg button.on { background: var(--accent); border-color: var(--accent); color: #fff; }
.error { padding: 10px 12px; border-radius: 8px; background: var(--sell-bg); color: var(--sell); font-weight: 600; margin-bottom: 12px; }
.ok { padding: 8px 12px; border-radius: 8px; background: var(--buy-bg); color: var(--buy); font-weight: 600; margin-bottom: 12px; }
.loading { opacity: .5; pointer-events: none; }
.exbox { margin-top: 12px; border: 1px solid var(--line); border-radius: 8px; }
.exh { display: flex; align-items: center; gap: 6px; flex-wrap: wrap; padding: 6px 10px; background: var(--soft); border-radius: 8px 8px 0 0; }
.exlist { display: flex; flex-wrap: wrap; gap: 6px; padding: 8px 10px; max-height: 190px; overflow-y: auto; }
.ex { display: inline-flex; align-items: center; gap: 5px; border: 1px solid var(--line); border-radius: 999px; padding: 2px 10px 2px 6px; cursor: pointer;
  font-size: 12px; user-select: none; background: var(--card); font-variant-numeric: tabular-nums; }
.ex input { margin: 0; } .ex.on { background: var(--accent); border-color: var(--accent); color: #fff; }
.ex .m { font-size: 10px; font-weight: 700; padding: 0 4px; border-radius: 4px; background: var(--soft2); color: var(--muted); }
.ex.on .m { background: rgba(255,255,255,.25); color: #fff; } .ex.live { border-style: dashed; }
.exyr { width: 100%; font-size: 11px; color: var(--muted); text-transform: uppercase; letter-spacing: .4px; margin-top: 2px; }
.types { display: grid; grid-template-columns: repeat(auto-fill, minmax(260px, 1fr)); gap: 10px; }
.type { border: 1px solid var(--line); border-radius: 10px; padding: 10px 12px; background: var(--card); display: block; color: var(--ink); }
.type:hover { border-color: var(--accent); text-decoration: none; } .type b { color: var(--accent); }
.reason { font-size: 11px; font-weight: 600; padding: 0 6px; border-radius: 4px; background: var(--soft2); }
.reason.SL, .reason.SL-gap { background: var(--sell-bg); color: var(--sell); } .reason.PT { background: var(--buy-bg); color: var(--buy); }
</style>
CSS;
}
