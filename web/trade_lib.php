<?php
/**
 * Trade log - shared helpers for trade.php / trade_api.php (rcstock\web).
 *
 * Tables (main DB, rcstock):
 *   tbltradelog      one row per trade (name is unique)
 *   tbltradelog_leg  legs: CASH / FUT / OPT, Buy or Sell, entry and (manual) exit
 *   tbltradelog_day  one row per trading day of a trade: open / high / low / close P&L, the auto remark and your remark
 * Prices: F&O legs from the NSE bhavcopy tblfo (opn hgh low cls, underlying in cash); cash legs from the market
 * module's security + price_daily. End-of-day data only, so the day's "high" / "low" P&L is the best / worst case
 * using each leg's day high and low (an upper bound - the legs may not have peaked at the same moment).
 */
declare(strict_types=1);

require_once __DIR__ . DIRECTORY_SEPARATOR . 'oc_lib.php';

const TL_CE = "('CE','C','CALL')";
const TL_PE = "('PE','P','PUT')";

function tl_t(string $t): string { return '`' . oc_main_db() . "`.`$t`"; }
function tl_fo(): string { return oc_table('tblfo'); }

/** price_daily / security: the market module's tables - main DB first, then FO_DB_NAME. */
function tl_mkt(string $table): ?string
{
    static $c = [];
    if (array_key_exists($table, $c)) return $c[$table];
    foreach (array_unique([oc_main_db(), oc_setting('FO_DB_NAME', 'stockdata')]) as $db) {
        if (oc_q1('SELECT COUNT(*) FROM information_schema.tables WHERE table_schema = ? AND table_name = ?', [$db, $table])) {
            return $c[$table] = "`$db`.`$table`";
        }
    }
    return $c[$table] = null;
}

function tl_opt_sql(string $opt): string
{
    $o = strtoupper($opt);
    if ($o === 'CE') return 'UPPER(opt) IN ' . TL_CE;
    if ($o === 'PE') return 'UPPER(opt) IN ' . TL_PE;
    return "UPPER(opt) IN ('XX','FUT','')";
}

function tl_setup(): void
{
    static $done = false;
    if ($done) return;
    $done = true;
    $pdo = oc_pdo();
    $pdo->exec('CREATE TABLE IF NOT EXISTS ' . tl_t('tbltradelog') . " (
        id            INT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
        name          VARCHAR(120)  NOT NULL,
        broker        VARCHAR(60)   NOT NULL DEFAULT '',
        strategy      VARCHAR(80)   NOT NULL DEFAULT '',
        description   TEXT          NULL,
        tags          VARCHAR(255)  NOT NULL DEFAULT '' COMMENT 'comma separated',
        capital       DECIMAL(16,2) NULL COMMENT 'money blocked (margin / cash) - for return %',
        max_loss      DECIMAL(16,2) NULL COMMENT 'planned stop for the whole trade (positive number)',
        target        DECIMAL(16,2) NULL COMMENT 'planned profit for the whole trade',
        status        ENUM('OPEN','CLOSED') NOT NULL DEFAULT 'OPEN',
        start_dt      DATE          NULL COMMENT 'first entry date of any leg',
        end_dt        DATE          NULL COMMENT 'last exit date, once every leg is closed',
        pl            DECIMAL(16,2) NULL COMMENT 'P&L at the last data day (booked when closed)',
        pl_high       DECIMAL(16,2) NULL COMMENT 'best P&L seen (from day highs)',
        pl_low        DECIMAL(16,2) NULL COMMENT 'worst P&L seen (from day lows)',
        data_dt       DATE          NULL COMMENT 'daily rows built up to this data day',
        lesson        TEXT          NULL COMMENT 'lesson learned',
        followed_plan TINYINT       NULL COMMENT '1 yes / 0 no',
        rating        TINYINT       NULL COMMENT '1-5 execution score',
        created_at    DATETIME      DEFAULT CURRENT_TIMESTAMP,
        updated_at    DATETIME      DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
        UNIQUE KEY uq_tradelog_name (name),
        KEY ix_tradelog_status (status), KEY ix_tradelog_strategy (strategy)
    ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='trade log (web/trade.php)'");
    $pdo->exec('CREATE TABLE IF NOT EXISTS ' . tl_t('tbltradelog_leg') . " (
        id         INT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
        trade_id   INT UNSIGNED  NOT NULL,
        kind       ENUM('CASH','FUT','OPT') NOT NULL,
        side       ENUM('B','S') NOT NULL,
        sym        VARCHAR(40)   NOT NULL,
        expdt      DATE          NULL,
        stk        DECIMAL(12,2) NULL,
        opt        CHAR(2)       NULL COMMENT 'CE | PE | XX (future)',
        lot        INT           NOT NULL DEFAULT 1,
        lots       DECIMAL(10,2) NULL,
        qty        DECIMAL(14,2) NOT NULL COMMENT 'units (shares / lots x lot size)',
        entry_dt   DATE          NOT NULL,
        entry_px   DECIMAL(14,4) NOT NULL,
        exit_dt    DATE          NULL,
        exit_px    DECIMAL(14,4) NULL,
        remark     VARCHAR(500)  NOT NULL DEFAULT '',
        last_dt    DATE          NULL,
        last_px    DECIMAL(14,4) NULL,
        pl         DECIMAL(16,2) NULL,
        created_at DATETIME      DEFAULT CURRENT_TIMESTAMP,
        KEY ix_tradelog_leg (trade_id)
    ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='legs of tbltradelog'");
    $pdo->exec('CREATE TABLE IF NOT EXISTS ' . tl_t('tbltradelog_day') . " (
        trade_id    INT UNSIGNED  NOT NULL,
        dt          DATE          NOT NULL,
        open_pl     DECIMAL(16,2) NULL,
        high_pl     DECIMAL(16,2) NULL,
        low_pl      DECIMAL(16,2) NULL,
        close_pl    DECIMAL(16,2) NULL,
        day_pl      DECIMAL(16,2) NULL,
        best_leg    VARCHAR(200)  NULL,
        worst_leg   VARCHAR(200)  NULL,
        underlying  VARCHAR(500)  NULL,
        legs_json   TEXT          NULL,
        auto_remark TEXT          NULL,
        my_remark   TEXT          NULL,
        updated_at  DATETIME      DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
        PRIMARY KEY (trade_id, dt)
    ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='daily P&L and remarks of tbltradelog'");
}

// ------------------------------------------------------------------ data dates and lookups

function tl_latest(): string
{
    static $d = null;
    if ($d !== null) return $d;
    $fo = (string)(oc_q1('SELECT MAX(dt) FROM ' . tl_fo()) ?? '');
    $pd = tl_mkt('price_daily') ? (string)(oc_q1('SELECT MAX(trade_date) FROM ' . tl_mkt('price_daily')) ?? '') : '';
    return $d = substr(max($fo, $pd), 0, 10);
}

function tl_fo_latest(): string
{
    static $d = null;
    return $d ?? ($d = substr((string)(oc_q1('SELECT MAX(dt) FROM ' . tl_fo()) ?? ''), 0, 10));
}

/** The F&O trading day on or before $dt (or the first one after it, if none before). */
function tl_fo_day(string $dt): ?string
{
    $d = oc_q1('SELECT MAX(dt) FROM ' . tl_fo() . ' WHERE dt <= ?', [$dt]);
    if (!$d) $d = oc_q1('SELECT MIN(dt) FROM ' . tl_fo() . ' WHERE dt >= ?', [$dt]);
    return $d ? substr((string)$d, 0, 10) : null;
}

function tl_security_id(string $sym): ?int
{
    $sec = tl_mkt('security');
    if (!$sec) return null;
    $id = oc_q1("SELECT security_id FROM $sec WHERE symbol = ? ORDER BY (exchange='NSE') DESC, (sec_type='EQ') DESC LIMIT 1", [$sym]);
    return $id ? (int)$id : null;
}

/** Daily bars of one leg's instrument: [dt => [o,h,l,c,u]] (u = underlying close), from $from to $to. */
function tl_series(array $L, string $from, string $to): array
{
    $out = [];
    if ($L['kind'] === 'CASH') {
        $sid = tl_security_id((string)$L['sym']);
        if (!$sid || !tl_mkt('price_daily')) return [];
        $rows = oc_q('SELECT trade_date AS dt, open AS o, high AS h, low AS l, close AS c FROM ' . tl_mkt('price_daily')
            . ' WHERE security_id = ? AND trade_date BETWEEN ? AND ? ORDER BY trade_date', [$sid, $from, $to]);
        foreach ($rows as $r) {
            $c = (float)$r['c'];
            $out[substr((string)$r['dt'], 0, 10)] = [(float)$r['o'], (float)$r['h'], (float)$r['l'], $c, $c];
        }
        return $out;
    }
    $opt = $L['kind'] === 'FUT' ? 'XX' : strtoupper((string)$L['opt']);
    $p = [$L['sym'], $L['expdt'], $from, $to];
    $stk = '';
    if ($opt !== 'XX') { $stk = ' AND stk = ?'; $p[] = (float)$L['stk']; }
    $rows = oc_q('SELECT dt, opn, hgh, low, cls, cash FROM ' . tl_fo() . ' WHERE sym = ? AND expdt = ? AND dt BETWEEN ? AND ?'
        . $stk . ' AND ' . tl_opt_sql($opt) . ' ORDER BY dt', $p);
    foreach ($rows as $r) {
        $c = (float)$r['cls'];
        $o = (float)($r['opn'] ?: $c); $h = (float)($r['hgh'] ?: $c); $l = (float)($r['low'] ?: $c);
        if ($o == 0.0 && $h == 0.0) { $o = $h = $l = $c; }          // untraded strike: bhavcopy has only the settle price
        $out[substr((string)$r['dt'], 0, 10)] = [$o, $h, $l, $c, (float)$r['cash']];
    }
    return $out;
}

function tl_leg_label(array $L): string
{
    $s = $L['side'] === 'B' ? 'B' : 'S';
    if ($L['kind'] === 'CASH') return "$s {$L['sym']} cash";
    $e = $L['expdt'] ? strtoupper(date('d-M', strtotime((string)$L['expdt']))) : '';
    if ($L['kind'] === 'FUT') return "$s {$L['sym']} FUT $e";
    return "$s {$L['sym']} $e " . rtrim(rtrim(number_format((float)$L['stk'], 2, '.', ''), '0'), '.') . ' ' . $L['opt'];
}

function tl_inr(float $v, bool $sign = true): string
{
    $neg = $v < 0;
    $n = number_format(abs(round($v)), 0, '.', '');
    // Indian grouping
    $last3 = substr($n, -3);
    $rest = substr($n, 0, -3);
    if ($rest !== '' && $rest !== false) $last3 = preg_replace('/\B(?=(\d{2})+(?!\d))/', ',', $rest) . ',' . $last3;
    return ($neg ? '-' : ($sign && $v > 0 ? '+' : '')) . '₹' . $last3;
}

function tl_num(float $v): string
{
    return rtrim(rtrim(number_format($v, 2, '.', ','), '0'), '.');
}

// ------------------------------------------------------------------ daily P&L engine

/** Rebuild the daily rows, the legs' last prices and the trade summary. Your remarks are kept. */
function tl_rebuild(int $tid): void
{
    tl_setup();
    $T = oc_q('SELECT * FROM ' . tl_t('tbltradelog') . ' WHERE id = ?', [$tid], false);
    if (!$T) return;
    $T = $T[0];
    $legs = oc_q('SELECT * FROM ' . tl_t('tbltradelog_leg') . ' WHERE trade_id = ? ORDER BY entry_dt, id', [$tid], false);
    $latest = tl_latest();
    $pdo = oc_pdo(false);

    $ser = [];
    $days = [];
    foreach ($legs as $i => $L) {
        $end = $L['exit_dt'] ?: $latest;                                     // a closed leg runs to its exit day
        if (!$L['exit_dt'] && $L['kind'] !== 'CASH' && $L['expdt'] && $L['expdt'] < $end) $end = (string)$L['expdt'];
        $from = date('Y-m-d', strtotime($L['entry_dt'] . ' -12 days'));
        $ser[$i] = tl_series($L, $from, max($end, (string)$L['entry_dt']));
        $legs[$i]['_end'] = $end;
        foreach ($ser[$i] as $d => $_) {
            if ($d >= $L['entry_dt'] && $d <= $end) $days[$d] = true;
        }
        $days[(string)$L['entry_dt']] = true;                              // entry day always shows, even without data
        if ($L['exit_dt']) $days[(string)$L['exit_dt']] = true;
    }
    ksort($days);
    $days = array_keys($days);

    $rows = [];
    $prevTrade = 0.0;
    $prevLeg = [];   // leg index => close P&L of the previous day
    $lastPx = [];    // leg index => [px, dt]
    $hi = null; $lo = null; $slHit = false; $tgHit = false;
    foreach ($days as $d) {
        $open = $high = $low = $close = 0.0;
        $legInfo = []; $moves = []; $und = []; $events = []; $alerts = [];
        foreach ($legs as $i => $L) {
            $sg = $L['side'] === 'B' ? 1.0 : -1.0;
            $q = (float)$L['qty'];
            $e = (float)$L['entry_px'];
            if ($d < $L['entry_dt']) continue;
            if ($L['exit_dt'] && $d > $L['exit_dt']) {                     // already booked
                $bk = $sg * $q * ((float)$L['exit_px'] - $e);
                $open += $bk; $high += $bk; $low += $bk; $close += $bk;
                continue;
            }
            if ($d > $legs[$i]['_end']) {                                   // expired, not closed yet: hold last price
                $px = $lastPx[$i][0] ?? $e;
                $v = $sg * $q * ($px - $e);
                $open += $v; $high += $v; $low += $v; $close += $v;
                $legInfo[] = ['id' => (int)$L['id'], 'px' => $px, 'pl' => round($v, 2), 'day' => 0.0, 'note' => 'expired'];
                continue;
            }
            $bar = $ser[$i][$d] ?? null;
            if ($bar === null) {                                            // no data that day: carry the last close
                $c = $lastPx[$i][0] ?? $e;
                $bar = [$c, $c, $c, $c, null];
            }
            [$o, $h, $l, $c, $u] = $bar;
            $isEntry = $d === $L['entry_dt'];
            $isExit = $L['exit_dt'] && $d === $L['exit_dt'];
            if ($isEntry) { $o = $e; $h = max($h, $e); $l = min($l, $e); }
            if ($isExit) { $c = (float)$L['exit_px']; $h = max($h, $c); $l = min($l, $c); }
            $vo = $sg * $q * ($o - $e);
            $vh = $sg * $q * (($sg > 0 ? $h : $l) - $e);
            $vl = $sg * $q * (($sg > 0 ? $l : $h) - $e);
            $vc = $sg * $q * ($c - $e);
            $open += $vo; $high += $vh; $low += $vl; $close += $vc;
            $dayChg = $vc - ($prevLeg[$i] ?? 0.0);
            $prevLeg[$i] = $vc;
            if (!$isExit) $lastPx[$i] = [$c, $d];
            $moves[] = ['label' => tl_leg_label($L), 'chg' => $dayChg];
            $legInfo[] = ['id' => (int)$L['id'], 'px' => round($c, 2), 'pl' => round($vc, 2), 'day' => round($dayChg, 2)];
            if ($isEntry) $events[] = 'opened ' . tl_leg_label($L) . ' @ ' . tl_num($e);
            if ($isExit) $events[] = 'closed ' . tl_leg_label($L) . ' @ ' . tl_num((float)$L['exit_px']) . ' (' . tl_inr($vc) . ')';
            if ($L['kind'] !== 'CASH' && !$L['exit_dt'] && $L['expdt'] && $d === (string)$L['expdt']) {
                $alerts[] = tl_leg_label($L) . ' expires today - close it at ' . tl_num($c);
            }
            // underlying move
            $us = (string)$L['sym'];
            if (!isset($und[$us]) && $u !== null && $u > 0) {
                $prevU = null;
                foreach ($ser[$i] as $dd => $b) { if ($dd >= $d) break; if ($b[4] > 0) $prevU = $b[4]; }
                $und[$us] = [$u, $prevU];
            }
        }
        $dayPl = $close - $prevTrade;
        $prevTrade = $close;
        $hi = $hi === null ? $high : max($hi, $high);
        $lo = $lo === null ? $low : min($lo, $low);
        usort($moves, static fn($a, $b) => $b['chg'] <=> $a['chg']);
        $best = $moves ? $moves[0] : null;
        $worst = count($moves) > 1 ? $moves[count($moves) - 1] : null;
        $uparts = [];
        foreach ($und as $s => [$u, $pu]) {
            $uparts[] = $pu ? sprintf('%s %s → %s (%s%.2f%%)', $s, tl_num($pu), tl_num($u), $u >= $pu ? '+' : '', ($u - $pu) / $pu * 100)
                            : "$s " . tl_num($u);
        }
        // plan levels: flag the first day they are touched, then again only if the trade is still beyond them at the close
        if ($T['max_loss'] !== null && (float)$T['max_loss'] > 0 && $low <= -(float)$T['max_loss']) {
            if (!$slHit) { $alerts[] = 'max loss ' . tl_inr(-(float)$T['max_loss']) . ' touched'; $slHit = true; }
            elseif ($close <= -(float)$T['max_loss']) $alerts[] = 'still beyond max loss';
        }
        if ($T['target'] !== null && (float)$T['target'] > 0 && $high >= (float)$T['target']) {
            if (!$tgHit) { $alerts[] = 'target ' . tl_inr((float)$T['target']) . ' reached'; $tgHit = true; }
        }

        $txt = sprintf('Started the day at %s, went up to %s and down to %s, closed at %s (day %s).',
            tl_inr($open), tl_inr($high), tl_inr($low), tl_inr($close), tl_inr($dayPl));
        if ($best && count($moves) > 1) {
            $txt .= ' Best leg: ' . $best['label'] . ' ' . tl_inr($best['chg']) . '; weakest: ' . $worst['label'] . ' ' . tl_inr($worst['chg']) . '.';
        } elseif ($best) {
            $txt .= ' Leg ' . $best['label'] . ' ' . tl_inr($best['chg']) . '.';
        }
        if ($uparts) $txt .= ' Underlying: ' . implode('; ', $uparts) . '.';
        if ($events) $txt .= ' ' . ucfirst(implode('; ', $events)) . '.';
        if ($alerts) $txt .= ' ⚠ ' . implode('; ', $alerts) . '.';
        $rows[$d] = [
            round($open, 2), round($high, 2), round($low, 2), round($close, 2), round($dayPl, 2),
            $best ? mb_substr($best['label'] . ' ' . tl_inr($best['chg']), 0, 200) : null,
            $worst ? mb_substr($worst['label'] . ' ' . tl_inr($worst['chg']), 0, 200) : null,
            $uparts ? mb_substr(implode('; ', $uparts), 0, 500) : null,
            json_encode($legInfo), $txt,
        ];
    }

    $pdo->beginTransaction();
    try {
        $up = $pdo->prepare('INSERT INTO ' . tl_t('tbltradelog_day') . ' (trade_id, dt, open_pl, high_pl, low_pl, close_pl, day_pl, best_leg, worst_leg, underlying, legs_json, auto_remark)
            VALUES (?,?,?,?,?,?,?,?,?,?,?,?) ON DUPLICATE KEY UPDATE open_pl=VALUES(open_pl), high_pl=VALUES(high_pl), low_pl=VALUES(low_pl),
            close_pl=VALUES(close_pl), day_pl=VALUES(day_pl), best_leg=VALUES(best_leg), worst_leg=VALUES(worst_leg), underlying=VALUES(underlying),
            legs_json=VALUES(legs_json), auto_remark=VALUES(auto_remark)');
        foreach ($rows as $d => $r) $up->execute(array_merge([$tid, $d], $r));
        // days no longer in the trade: drop them unless you wrote a remark there
        $existing = oc_q('SELECT dt, my_remark FROM ' . tl_t('tbltradelog_day') . ' WHERE trade_id = ?', [$tid], false);
        foreach ($existing as $x) {
            $d = substr((string)$x['dt'], 0, 10);
            if (isset($rows[$d])) continue;
            if (trim((string)$x['my_remark']) === '') {
                $pdo->prepare('DELETE FROM ' . tl_t('tbltradelog_day') . ' WHERE trade_id = ? AND dt = ?')->execute([$tid, $d]);
            } else {
                $pdo->prepare('UPDATE ' . tl_t('tbltradelog_day') . ' SET open_pl=NULL, high_pl=NULL, low_pl=NULL, close_pl=NULL, day_pl=NULL,
                    best_leg=NULL, worst_leg=NULL, underlying=NULL, legs_json=NULL, auto_remark=? WHERE trade_id = ? AND dt = ?')
                    ->execute(['No position on this day.', $tid, $d]);
            }
        }
        // legs: last price and P&L
        $ul = $pdo->prepare('UPDATE ' . tl_t('tbltradelog_leg') . ' SET last_px = ?, last_dt = ?, pl = ? WHERE id = ?');
        foreach ($legs as $i => $L) {
            $sg = $L['side'] === 'B' ? 1.0 : -1.0;
            if ($L['exit_dt']) {
                $px = (float)$L['exit_px']; $pdt = $L['exit_dt'];
            } else {
                $px = $lastPx[$i][0] ?? (float)$L['entry_px']; $pdt = $lastPx[$i][1] ?? $L['entry_dt'];
            }
            $ul->execute([$px, $pdt, round($sg * (float)$L['qty'] * ($px - (float)$L['entry_px']), 2), $L['id']]);
        }
        // trade summary; closed when every leg has an exit
        $allClosed = $legs && !array_filter($legs, static fn($L) => !$L['exit_dt']);
        $start = $legs ? min(array_column($legs, 'entry_dt')) : null;
        $end = $allClosed ? max(array_column($legs, 'exit_dt')) : null;
        $pl = $rows ? end($rows)[3] : null;
        $pdo->prepare('UPDATE ' . tl_t('tbltradelog') . ' SET status = ?, start_dt = ?, end_dt = ?, pl = ?, pl_high = ?, pl_low = ?, data_dt = ? WHERE id = ?')
            ->execute([$allClosed ? 'CLOSED' : 'OPEN', $start, $end, $pl, $hi === null ? null : round($hi, 2), $lo === null ? null : round($lo, 2), $latest, $tid]);
        $pdo->commit();
    } catch (Throwable $e) {
        $pdo->rollBack();
        throw $e;
    }
}

/** Open trades whose daily rows are behind the latest data day get rebuilt. */
function tl_refresh_open(): int
{
    tl_setup();
    $latest = tl_latest();
    $ids = oc_q('SELECT id FROM ' . tl_t('tbltradelog') . " WHERE status = 'OPEN' AND (data_dt IS NULL OR data_dt < ?)", [$latest], false);
    foreach ($ids as $r) tl_rebuild((int)$r['id']);
    return count($ids);
}
