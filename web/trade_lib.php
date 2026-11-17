<?php
/**
 * Trade log - shared helpers for trade.php / trade_api.php (rcstock\web).
 *
 * Tables (main DB, rcstock):
 *   tbltradelog      one row per trade (name is unique)
 *   tbltradelog_leg  legs: CASH / FUT / OPT, Buy or Sell, entry and (manual) exit
 *   tbltradelog_day  one row per trading day of a trade: open / high / low / close P&L, the auto remark and your remark
 * Prices: F&O legs from the NSE bhavcopy tblfo (opn hgh low, and the LAST TRADED price lst - same as the broker's LTP;
 *         NSE's closing price cls only when the contract did not trade), underlying in cash; cash legs from the market
 * module's security + price_daily. End-of-day data only, so the day's "high" / "low" P&L is the best / worst case
 * using each leg's day high and low (an upper bound - the legs may not have peaked at the same moment).
 */
declare(strict_types=1);

require_once __DIR__ . DIRECTORY_SEPARATOR . 'oc_lib.php';

const TL_CE = "('CE','C','CALL')";
/** F&O price of the day: last traded (LastPric, as Dhan / ICICI show it); NSE's closing price when it did not trade. */
const TL_PX = 'COALESCE(NULLIF(lst, 0), cls)';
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
    $pdo->exec('CREATE TABLE IF NOT EXISTS ' . tl_t('tbltradediary') . " (
        dt         DATE         NOT NULL PRIMARY KEY,
        html       MEDIUMTEXT   NULL COMMENT 'the page (rich text, pasted images inline)',
        plain      MEDIUMTEXT   NULL COMMENT 'plain text copy - for search',
        words      INT          NOT NULL DEFAULT 0,
        created_at DATETIME     DEFAULT CURRENT_TIMESTAMP,
        updated_at DATETIME     DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP
    ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='trade diary - one page per day (web/trade.php)'");
    $pdo->exec('CREATE TABLE IF NOT EXISTS ' . tl_t('tbltradenote') . " (
        id         INT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
        title      VARCHAR(200) NOT NULL,
        html       MEDIUMTEXT   NULL COMMENT 'the page (rich text, pasted images inline)',
        plain      MEDIUMTEXT   NULL COMMENT 'plain text copy - for search',
        words      INT          NOT NULL DEFAULT 0,
        created_at DATETIME     DEFAULT CURRENT_TIMESTAMP,
        updated_at DATETIME     DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
        UNIQUE KEY uq_tradenote_title (title)
    ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='diary notes with their own title, not tied to a day (web/trade.php)'");
    $pdo->exec('CREATE TABLE IF NOT EXISTS ' . tl_t('tblportfolio_txn') . " (
        id         INT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
        dt         DATE          NOT NULL,
        sym        VARCHAR(40)   NOT NULL,
        side       ENUM('B','S') NOT NULL,
        qty        DECIMAL(16,4) NOT NULL COMMENT 'shares, always positive',
        price      DECIMAL(14,4) NOT NULL DEFAULT 0 COMMENT 'average price of the trade',
        ref        VARCHAR(80)   NOT NULL DEFAULT '' COMMENT 'trade / order reference',
        broker     VARCHAR(40)   NOT NULL COMMENT 'RAX = adjustment entry',
        adj_broker VARCHAR(40)   NOT NULL DEFAULT '' COMMENT 'RAX only: the broker holding it adjusts (blank = own RAX bucket)',
        note       VARCHAR(255)  NOT NULL DEFAULT '',
        created_at DATETIME      DEFAULT CURRENT_TIMESTAMP,
        updated_at DATETIME      DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
        KEY ix_pf_sym (sym), KEY ix_pf_broker (broker), KEY ix_pf_dt (dt)
    ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='portfolio trades, cash stocks (web/trade.php)'");
}

// ------------------------------------------------------------------ portfolio (cash stocks, weighted average cost)

const PF_ADJ = 'RAX';
/** Broker "deleted" = soft delete: trade / portfolio trade kept but left out of lists, KPIs, insights and holdings. */
const TL_DELETED = 'deleted';

/** The broker a transaction counts under: its own, or for a RAX adjustment the broker it adjusts. */
function pf_bucket(array $t): string
{
    if (strtoupper((string)$t['broker']) === PF_ADJ) return $t['adj_broker'] !== '' ? (string)$t['adj_broker'] : PF_ADJ;
    return (string)$t['broker'];
}

/**
 * Positions per broker and symbol from the transactions, in date order, weighted average cost:
 *   buy        avg = (qty x avg + q x price) / (qty + q)
 *   sell       realised += (price - avg) x q, avg unchanged (back to 0 when the holding is gone)
 *   RAX buy    same as a buy (opening balance, transfer in, bonus / split at price 0) - not a trade
 *   RAX sell   takes the qty out at the average cost - no realised P&L
 * Returns [bucket][sym] => [qty, avg, realised, buys, sells, adj, first_dt, last_dt, short (sold more than held)].
 */
function pf_positions(array $txns): array
{
    usort($txns, static fn($a, $b) => [$a['dt'], (int)$a['id']] <=> [$b['dt'], (int)$b['id']]);
    $P = [];
    foreach ($txns as $t) {
        $b = pf_bucket($t);
        $s = (string)$t['sym'];
        $p = &$P[$b][$s];
        $p ??= ['qty' => 0.0, 'avg' => 0.0, 'realised' => 0.0, 'buys' => 0, 'sells' => 0, 'adj' => 0, 'first_dt' => $t['dt'], 'last_dt' => $t['dt'], 'short' => false];
        $q = (float)$t['qty'];
        $px = (float)$t['price'];
        $adj = strtoupper((string)$t['broker']) === PF_ADJ;
        $p['last_dt'] = $t['dt'];
        if ($p['qty'] <= 1e-9 && $p['qty'] >= -1e-9) $p['first_dt'] = $t['dt'];
        if ($adj) $p['adj']++; elseif ($t['side'] === 'B') $p['buys']++; else $p['sells']++;
        if ($t['side'] === 'B') {
            $new = $p['qty'] + $q;
            $p['avg'] = $new > 1e-9 ? ($p['qty'] * $p['avg'] + $q * $px) / $new : 0.0;
            $p['qty'] = $new;
        } else {
            if ($q > $p['qty'] + 1e-9) $p['short'] = true;
            if (!$adj) $p['realised'] += ($px - $p['avg']) * $q;
            $p['qty'] -= $q;
            if (abs($p['qty']) < 1e-9) { $p['qty'] = 0.0; $p['avg'] = 0.0; }
        }
        unset($p);
    }
    return $P;
}

/** Last two closes of a cash symbol from the market module: [dt, close, prev_close] or null. */
function pf_ltp(string $sym): ?array
{
    $sid = tl_security_id($sym);
    if (!$sid || !tl_mkt('price_daily')) return null;
    $r = oc_q('SELECT trade_date AS dt, close AS c FROM ' . tl_mkt('price_daily') . ' WHERE security_id = ? ORDER BY trade_date DESC LIMIT 2', [$sid]);
    if (!$r) return null;
    return ['dt' => substr((string)$r[0]['dt'], 0, 10), 'c' => (float)$r[0]['c'], 'pc' => isset($r[1]) ? (float)$r[1]['c'] : null];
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
    $rows = oc_q('SELECT dt, opn, hgh, low, ' . TL_PX . ' AS px, cash FROM ' . tl_fo() . ' WHERE sym = ? AND expdt = ? AND dt BETWEEN ? AND ?'
        . $stk . ' AND ' . tl_opt_sql($opt) . ' ORDER BY dt', $p);
    foreach ($rows as $r) {
        $c = (float)$r['px'];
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

// ------------------------------------------------------------------ app-level export to a folder

const TL_EXPORT_DEFAULT = 'C:\\Users\\Hp\\ramsc-od\\OneDrive\\Data\\appdata\\trade';

/** Export folder: TRADE_DATA_DIR in web\.env, else the default. */
function tl_export_dir(): string
{
    return rtrim(oc_setting('TRADE_DATA_DIR', TL_EXPORT_DEFAULT), "\\/ ");
}

/** Numbers stored as DECIMAL come back as strings - make them numbers in the JSON (text columns stay text). */
function tl_json_row(array $r): array
{
    static $text = ['name', 'broker', 'strategy', 'description', 'tags', 'lesson', 'sym', 'opt', 'remark', 'ref', 'note', 'my_remark', 'auto_remark',
        'best_leg', 'worst_leg', 'underlying', 'label', 'adj_broker', 'kind', 'side', 'status'];
    foreach ($r as $k => $v) {
        if (is_string($v) && !in_array($k, $text, true) && is_numeric($v)) $r[$k] = $v + 0;
    }
    return $r;
}

/** A safe file-name part (Windows): letters, digits, - and _ only. */
function tl_slug(string $s): string
{
    $s = trim(preg_replace('/[^A-Za-z0-9]+/', '-', $s), '-');
    return substr($s !== '' ? $s : 'trade', 0, 60);
}

/** Write a file only when its content changed (keeps OneDrive / Dropbox quiet). Returns 'new' | 'updated' | 'same'. */
function tl_put(string $file, string $data): string
{
    $old = is_file($file) ? file_get_contents($file) : null;
    if ($old === $data) return 'same';
    if (file_put_contents($file, $data) === false) throw new RuntimeException("Could not write $file");
    return $old === null ? 'new' : 'updated';
}

/** Remove the files in $dir that match $pattern and were not written in this run (only the export's own files). */
function tl_prune(string $dir, string $pattern, array $keep): int
{
    $n = 0;
    foreach (scandir($dir) ?: [] as $f) {
        if (preg_match($pattern, $f) && !isset($keep[$f]) && is_file($dir . DIRECTORY_SEPARATOR . $f)) {
            if (@unlink($dir . DIRECTORY_SEPARATOR . $f)) $n++;
        }
    }
    return $n;
}

function tl_mkdir(string $d): void
{
    if (!is_dir($d) && !@mkdir($d, 0777, true) && !is_dir($d)) throw new RuntimeException("Could not create the folder $d");
}

/**
 * Export everything to $root:
 *   diary\YYYY-MM-DD.html               one page per diary day (opens in a browser, pictures included)
 *   notes\<title>_note<N>.html          one page per note (diary pages with their own title)
 *   trades\<start>_<name>_id<N>.json    one file per trade: the trade, its legs and its daily journal
 *   portfolio.json                      portfolio trades + positions per broker (weighted average cost)
 *   export.json                         when and what was exported
 * Files are rewritten only when they changed; diary / trade files for days / trades no longer in the app are removed.
 */
/** A diary day / note as a stand-alone page that opens in a browser (pictures are inside the html). */
function tl_page_html(string $tabTitle, string $heading, string $meta, string $html): string
{
    return "<!doctype html>\n<html lang=\"en\"><head><meta charset=\"utf-8\"><meta name=\"viewport\" content=\"width=device-width, initial-scale=1\">\n"
        . '<title>' . htmlspecialchars($tabTitle) . "</title>\n<style>body{max-width:860px;margin:24px auto;padding:0 16px;font:15px/1.6 'Segoe UI',system-ui,Arial,sans-serif;color:#18202b}"
        . 'h1.d{font-size:22px;margin:0 0 4px}.m{color:#6b7684;font-size:12px;margin-bottom:18px}img{max-width:100%;height:auto;border-radius:6px}'
        . 'blockquote{margin:.4em 0;padding:4px 12px;border-left:3px solid #2f6fde;background:#f0f3f7}td,th{border:1px solid #e3e7ed;padding:4px 8px}'
        . "table{border-collapse:collapse}pre{background:#f0f3f7;padding:8px 10px;border-radius:6px;white-space:pre-wrap}</style></head>\n<body>\n"
        . '<h1 class="d">' . htmlspecialchars($heading) . "</h1>\n<div class=\"m\">" . htmlspecialchars($meta) . "</div>\n"
        . $html . "\n</body></html>\n";
}

function tl_export(string $root): array
{
    $S = DIRECTORY_SEPARATOR;
    $J = JSON_PRETTY_PRINT | JSON_UNESCAPED_UNICODE | JSON_UNESCAPED_SLASHES | JSON_PRESERVE_ZERO_FRACTION;
    tl_mkdir($root);
    $count = static fn() => ['new' => 0, 'updated' => 0, 'same' => 0, 'removed' => 0, 'files' => 0];
    $res = ['dir' => $root, 'diary' => $count(), 'notes' => $count(), 'trades' => $count(), 'portfolio' => null];

    // diary
    $dd = $root . $S . 'diary';
    tl_mkdir($dd);
    $keep = [];
    foreach (oc_q('SELECT dt, html, words, updated_at FROM ' . tl_t('tbltradediary') . ' ORDER BY dt', [], false) as $r) {
        $dt = substr((string)$r['dt'], 0, 10);
        $title = date('l, d-M-Y', strtotime($dt));
        $page = tl_page_html('Diary ' . $dt, $title, 'Trade diary · ' . (int)$r['words'] . ' words · last edited ' . $r['updated_at'], (string)$r['html']);
        $f = "$dt.html";
        $res['diary'][tl_put($dd . $S . $f, $page)]++;
        $keep[$f] = true;
    }
    $res['diary']['files'] = count($keep);
    $res['diary']['removed'] = tl_prune($dd, '/^\d{4}-\d{2}-\d{2}\.html$/', $keep);

    // notes (diary pages with their own title)
    $nd = $root . $S . 'notes';
    tl_mkdir($nd);
    $keep = [];
    foreach (oc_q('SELECT id, title, html, words, created_at, updated_at FROM ' . tl_t('tbltradenote') . ' ORDER BY id', [], false) as $r) {
        $page = tl_page_html((string)$r['title'], (string)$r['title'],
            'Trade note · ' . (int)$r['words'] . ' words · created ' . $r['created_at'] . ' · last edited ' . $r['updated_at'], (string)$r['html']);
        $f = tl_slug((string)$r['title']) . '_note' . (int)$r['id'] . '.html';
        $res['notes'][tl_put($nd . $S . $f, $page)]++;
        $keep[$f] = true;
    }
    $res['notes']['files'] = count($keep);
    $res['notes']['removed'] = tl_prune($nd, '/_note\d+\.html$/', $keep);

    // trades
    $td = $root . $S . 'trades';
    tl_mkdir($td);
    $keep = [];
    $legs = []; $days = [];
    foreach (oc_q('SELECT * FROM ' . tl_t('tbltradelog_leg') . ' ORDER BY trade_id, entry_dt, id', [], false) as $L) {
        $L['label'] = substr(tl_leg_label($L), 2);
        $legs[(int)$L['trade_id']][] = tl_json_row($L);
    }
    foreach (oc_q('SELECT * FROM ' . tl_t('tbltradelog_day') . ' ORDER BY trade_id, dt', [], false) as $d) {
        $d = tl_json_row($d);
        $d['legs_json'] = $d['legs_json'] ? (json_decode((string)$d['legs_json'], true) ?? $d['legs_json']) : null;
        $days[(int)$d['trade_id']][] = $d;
    }
    foreach (oc_q('SELECT * FROM ' . tl_t('tbltradelog') . ' ORDER BY id', [], false) as $t) {
        $id = (int)$t['id'];
        $doc = ['trade' => tl_json_row($t), 'legs' => $legs[$id] ?? [], 'days' => $days[$id] ?? []];
        $f = ($t['start_dt'] ? substr((string)$t['start_dt'], 0, 10) : 'nodate') . '_' . tl_slug((string)$t['name']) . "_id$id.json";
        $res['trades'][tl_put($td . $S . $f, json_encode($doc, $J) . "\n")]++;
        $keep[$f] = true;
    }
    $res['trades']['files'] = count($keep);
    $res['trades']['removed'] = tl_prune($td, '/_id\d+\.json$/', $keep);

    // portfolio
    $tx = oc_q('SELECT * FROM ' . tl_t('tblportfolio_txn') . ' ORDER BY dt, id', [], false);
    $pos = [];
    foreach (pf_positions($tx) as $bucket => $syms) {
        foreach ($syms as $sym => $p) {
            $pos[] = ['broker' => $bucket, 'sym' => $sym, 'qty' => $p['qty'], 'avg' => round($p['avg'], 4), 'invested' => round($p['qty'] * $p['avg'], 2),
                'realised' => round($p['realised'], 2), 'first_dt' => $p['first_dt'], 'last_dt' => $p['last_dt'], 'sold_more_than_held' => $p['short']];
        }
    }
    $pf = ['method' => 'weighted average cost; broker RAX = adjustment entry (adj_broker = the broker it adjusts)',
        'positions' => $pos, 'trades' => array_map('tl_json_row', $tx)];
    $res['portfolio'] = ['trades' => count($tx), 'positions' => count($pos), 'file' => tl_put($root . $S . 'portfolio.json', json_encode($pf, $J) . "\n")];

    $res['at'] = date('Y-m-d H:i:s');
    file_put_contents($root . $S . 'export.json', json_encode(['exported_at' => $res['at'], 'from' => 'rcstock web/trade.php'] + $res, $J) . "\n");
    return $res;
}
