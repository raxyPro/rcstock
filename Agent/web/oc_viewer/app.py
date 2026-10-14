# --- bootstrap: Agent root on sys.path, .env loaded, rcstock/libs importable ---
import os as _os, sys as _sys
_sys.path.insert(0, _os.path.abspath(_os.path.join(_os.path.dirname(__file__), "..", "..")))
import agent_env  # noqa: E402
# -------------------------------------------------------------------------------
from flask import Flask, render_template, request, jsonify
from sqlalchemy import create_engine, text
import pandas as pd
import os
from datetime import date

app = Flask(__name__)
print("*-------------Flask app initialized")
# ----------------------------
# Debug logging helpers
# ----------------------------
def _debug_log(label, payload):
    # Use Flask logger so it respects debug level/config.
    try:
        app.logger.debug("%s: %s", label, payload)
    except Exception:
        print(f"{label}: {payload}")

# ----------------------------
# DB CONFIG (edit these)
# ----------------------------
DB_USER = os.environ.get("DB_USER", "rax")
DB_PASS = os.environ.get("DB_PASS", "512")
DB_HOST = os.environ.get("DB_HOST", "127.0.0.1")
DB_PORT = os.environ.get("DB_PORT", "3306")
DB_NAME = os.environ.get("DB_NAME", "stockdata")

# Example: mysql+pymysql://root:password@127.0.0.1:3306/your_db
ENGINE = create_engine(
    f"mysql+pymysql://{DB_USER}:{DB_PASS}@{DB_HOST}:{DB_PORT}/{DB_NAME}",
    pool_pre_ping=True
)

# ----------------------------
# Helpers
# ----------------------------
PINNED = ["NIFTY", "BANKNIFTY"]  # show these on top if present
OC_BASE_SYM = "NIFTY"   # option-chain date comes from this symbol in tblyahoo
EXPIRY_CACHE = {}


def get_symbols():
    q = text("SELECT DISTINCT sym FROM tblyahoo ORDER BY sym")
    with ENGINE.connect() as conn:
        rows = conn.execute(q).fetchall()
    syms = [r[0] for r in rows if r[0]]
    # pinned first
    pinned_present = [s for s in PINNED if s in syms]
    remaining = [s for s in syms if s not in pinned_present]
    return pinned_present + remaining

def _fmt_expdt(value):
    if value is None:
        return None
    if hasattr(value, "strftime"):
        return value.strftime("%Y-%m-%d")
    return str(value)

def load_expiry_cache():
    q = text("""
        SELECT sym, expdt
        FROM tblfodates
        WHERE expdt IS NOT NULL
        GROUP BY sym, expdt
        ORDER BY sym, expdt
    """)
    cache = {}
    with ENGINE.connect() as conn:
        rows = conn.execute(q).fetchall()
    print("*-------------Expiry rows fetched:", len(rows))
    for sym, expdt in rows:
        if not sym or not expdt:
            continue
        cache.setdefault(sym, []).append(_fmt_expdt(expdt))
    return cache

# eager load at startup
EXPIRY_CACHE = load_expiry_cache()

def _trade_row_dict(r):
    qty_lots = int(r[7]) if r[7] is not None else 0
    lot_size = int(r[8]) if r[8] is not None else 0
    entry_price = float(r[9]) if r[9] is not None else None
    pl = float(r[11]) if r[11] is not None else None
    denom = None
    if entry_price is not None and qty_lots and lot_size:
        denom = entry_price * qty_lots * lot_size
    pl_pct = (pl / denom) * 100 if denom else None
    return {
        "id": r[0],
        "dt": _fmt_expdt(r[1]),
        "sym": r[2],
        "expdt": _fmt_expdt(r[3]),
        "opt": r[4],
        "stk": float(r[5]) if r[5] is not None else None,
        "side": r[6],
        "qty_lots": qty_lots,
        "lot_size": lot_size,
        "entry_price": entry_price,
        "exit_price": float(r[10]) if r[10] is not None else None,
        "pl": pl,
        "pl_pct": pl_pct,
        "created_at": str(r[12]) if r[12] is not None else None,
    }
print("*-------------Expiry cache loaded")
@app.get("/")
def index():
    symbols = get_symbols()
    return render_template("index.html", symbols=symbols)

@app.get("/api/oc_dates")
def api_oc_dates():
    sym = request.args.get("sym", "").strip()
    expdt = request.args.get("expdt", "").strip()
    if not sym or not expdt:
        return jsonify({"ok": False, "error": "sym and expdt are required"}), 400
    # Option-chain dates must come from tblfodates for the selected sym/expdt
    # Only January 2026, latest first
    q = text("""
        SELECT dt
        FROM tblfodates
        WHERE sym = :sym AND expdt = :expdt
        ORDER BY dt desc
    """)
    with ENGINE.connect() as conn:
        rows = conn.execute(q, {"sym": sym, "expdt": expdt}).fetchall()
    dates = [_fmt_expdt(r[0]) for r in rows]
    _debug_log("api_oc_dates request", {"sym": sym, "expdt": expdt})
    _debug_log("api_oc_dates response", {"count": len(dates)})
    return jsonify({"ok": True, "sym": sym, "expdt": expdt, "dates": dates})

@app.get("/api/eod")
def api_eod():
    sym = request.args.get("sym", "").strip()
    if not sym:
        return jsonify({"ok": False, "error": "sym is required"}), 400

    q = text("""
        SELECT dt, opn, hgh, low, cls, vol
        FROM tblyahoo
        WHERE sym = :sym
        ORDER BY dt
    """)
    with ENGINE.connect() as conn:
        df = pd.read_sql(q, conn, params={"sym": sym})

    # JSON for plotly candlestick
    data = df.to_dict(orient="records")
    return jsonify({"ok": True, "sym": sym, "data": data})

@app.get("/api/cash")
def api_cash():
    sym = request.args.get("sym", "").strip()
    dt = request.args.get("dt", "").strip()  # required for option-chain mode
    if not sym:
        return jsonify({"ok": False, "error": "sym is required"}), 400

    if dt:
        q = text("""
            SELECT dt, opn, hgh, low, cls, vol
            FROM tblyahoo
            WHERE sym = :sym AND dt = :dt
            LIMIT 1
        """)
        qprev = text("""
            SELECT dt, cls
            FROM tblyahoo
            WHERE sym = :sym AND dt < :dt
            ORDER BY dt DESC
            LIMIT 1
        """)
        with ENGINE.connect() as conn:
            latest = conn.execute(q, {"sym": sym, "dt": dt}).fetchone()
            prev = conn.execute(qprev, {"sym": sym, "dt": dt}).fetchone()

        if not latest:
            return jsonify({"ok": True, "sym": sym, "data": None})

        latest_cls = latest[4]
        prev_cls = prev[1] if prev else None

    else:
        # your old behaviour (latest 2 rows) if dt not provided
        q = text("""
            SELECT dt, opn, hgh, low, cls, vol
            FROM tblyahoo
            WHERE sym = :sym
            ORDER BY dt DESC
            LIMIT 2
        """)
        with ENGINE.connect() as conn:
            rows = conn.execute(q, {"sym": sym}).fetchall()
        if not rows:
            return jsonify({"ok": True, "sym": sym, "data": None})
        latest = rows[0]
        prev = rows[1] if len(rows) > 1 else None
        latest_cls = latest[4]
        prev_cls = prev[4] if prev else None

    chg = None
    chg_pct = None
    if latest_cls is not None and prev_cls not in (None, 0):
        chg = latest_cls - prev_cls
        chg_pct = (chg / prev_cls) * 100

    data = {
        "dt": _fmt_expdt(latest[0]),
        "opn": latest[1],
        "hgh": latest[2],
        "low": latest[3],
        "cls": latest_cls,
        "vol": latest[5],
        "chg": chg,
        "chg_pct": chg_pct,
        "pcls": prev_cls
    }
    _debug_log("api_cash request", {"sym": sym, "dt": dt})
    _debug_log("api_cash response", {"sym": sym, "dt": data.get("dt"), "ok": True, "has_data": data is not None})
    return jsonify({"ok": True, "sym": sym, "data": data})


@app.get("/api/expiries")
def api_expiries():
    sym = request.args.get("sym", "").strip()
    if not sym:
        return jsonify({"ok": False, "error": "sym is required"}), 400

    expiries = EXPIRY_CACHE.get(sym, [])
    return jsonify({"ok": True, "sym": sym, "expiries": expiries})

@app.get("/api/expiries/all")
def api_expiries_all():
    data = {sym: exps for sym, exps in EXPIRY_CACHE.items()}
    return jsonify({"ok": True, "expiries": data})

@app.post("/api/trades/intraday/create")
def api_trades_intraday_create():
    data = request.get_json(silent=True) or {}
    dt = (data.get("dt") or "").strip()
    sym = (data.get("sym") or "").strip()
    expdt = (data.get("expdt") or "").strip()
    opt = (data.get("opt") or "").strip().upper()
    stk = data.get("stk")
    side = (data.get("side") or "").strip().upper()
    qty = data.get("qty")

    if not dt or not sym or not expdt or not opt or stk is None or not side:
        return jsonify({"ok": False, "error": "dt, sym, expdt, opt, stk, side are required"}), 400
    if side not in ("BUY", "SELL"):
        return jsonify({"ok": False, "error": "side must be BUY or SELL"}), 400
    if opt not in ("CE", "PE"):
        return jsonify({"ok": False, "error": "opt must be CE or PE"}), 400

    try:
        qty_lots = int(qty or 1)
    except Exception:
        return jsonify({"ok": False, "error": "qty must be an integer"}), 400
    if qty_lots <= 0:
        return jsonify({"ok": False, "error": "qty must be >= 1"}), 400

    # lookup option prices
    q = text("""
        SELECT opn, cls, lot
        FROM tblfo
        WHERE sym LIKE :sym AND expdt = :expdt AND dt = :dt AND stk = :stk AND opt = :opt
        LIMIT 1
    """)
    with ENGINE.connect() as conn:
        row = conn.execute(q, {
            "sym": f"{sym}%",
            "expdt": expdt,
            "dt": dt,
            "stk": stk,
            "opt": opt
        }).fetchone()

    if not row:
        return jsonify({"ok": False, "error": "Option row not found for selection"}), 400

    entry_price = row[0]
    exit_price = row[1]
    lot_size = row[2] if row[2] is not None else 1
    if entry_price is None or exit_price is None:
        return jsonify({"ok": False, "error": "Option prices missing for selection"}), 400

    if side == "BUY":
        pl = (exit_price - entry_price) * qty_lots * lot_size
    else:
        pl = (entry_price - exit_price) * qty_lots * lot_size

    q_ins = text("""
        INSERT INTO tbltrades_intraday
            (dt, sym, expdt, opt, stk, side, qty, qty_lots, lot_size, entry_price, exit_price, pl)
        VALUES
            (:dt, :sym, :expdt, :opt, :stk, :side, :qty, :qty_lots, :lot_size, :entry_price, :exit_price, :pl)
    """)
    q_sel = text("""
        SELECT id, dt, sym, expdt, opt, stk, side, qty_lots, lot_size, entry_price, exit_price, pl, created_at
        FROM tbltrades_intraday
        WHERE id = :id
    """)

    qty_units = qty_lots * lot_size
    with ENGINE.begin() as conn:
        res = conn.execute(q_ins, {
            "dt": dt,
            "sym": sym,
            "expdt": expdt,
            "opt": opt,
            "stk": stk,
            "side": side,
            "qty": qty_units,
            "qty_lots": qty_lots,
            "lot_size": lot_size,
            "entry_price": entry_price,
            "exit_price": exit_price,
            "pl": pl
        })
        trade_id = res.lastrowid
        trade_row = conn.execute(q_sel, {"id": trade_id}).fetchone()

    trade = _trade_row_dict(trade_row) if trade_row else None
    return jsonify({"ok": True, "trade": trade})

@app.post("/api/trades/intraday/delete")
def api_trades_intraday_delete():
    data = request.get_json(silent=True) or {}
    trade_id = data.get("id")
    try:
        trade_id = int(trade_id)
    except Exception:
        return jsonify({"ok": False, "error": "id must be an integer"}), 400

    q_del = text("DELETE FROM tbltrades_intraday WHERE id = :id")
    with ENGINE.begin() as conn:
        res = conn.execute(q_del, {"id": trade_id})
        rows = res.rowcount or 0

    if rows == 0:
        return jsonify({"ok": False, "error": "Trade not found"}), 404
    return jsonify({"ok": True, "deleted": trade_id})

@app.post("/api/trades/intraday/clear")
def api_trades_intraday_clear():
    data = request.get_json(silent=True) or {}
    dt = (data.get("dt") or "").strip()
    sym = (data.get("sym") or "").strip()
    expdt = (data.get("expdt") or "").strip()
    if not dt or not sym or not expdt:
        return jsonify({"ok": False, "error": "dt, sym, expdt are required"}), 400

    q_del = text("""
        DELETE FROM tbltrades_intraday
        WHERE dt = :dt AND sym = :sym AND expdt = :expdt
    """)
    with ENGINE.begin() as conn:
        res = conn.execute(q_del, {"dt": dt, "sym": sym, "expdt": expdt})
        rows = res.rowcount or 0

    return jsonify({"ok": True, "deleted": rows})

@app.get("/api/trades/intraday")
def api_trades_intraday_list():
    dt = request.args.get("dt", "").strip()
    sym = request.args.get("sym", "").strip()
    expdt = request.args.get("expdt", "").strip()
    if not dt or not sym or not expdt:
        return jsonify({"ok": False, "error": "dt, sym, expdt are required"}), 400

    q = text("""
        SELECT id, dt, sym, expdt, opt, stk, side, qty_lots, lot_size, entry_price, exit_price, pl, created_at
        FROM tbltrades_intraday
        WHERE dt = :dt AND sym = :sym AND expdt = :expdt
        ORDER BY created_at
    """)
    with ENGINE.connect() as conn:
        rows = conn.execute(q, {"dt": dt, "sym": sym, "expdt": expdt}).fetchall()

    trades = [_trade_row_dict(r) for r in rows]
    return jsonify({"ok": True, "trades": trades})

@app.get("/api/optionchain")
def api_optionchain():
    print("*--------------api_optionchain called")
    sym = request.args.get("sym", "").strip()
    expdt = request.args.get("expdt", "").strip()
    dt = request.args.get("dt", "").strip()

    # filters
    count = int(request.args.get("count", 10))          # strikes each side
    min_price = float(request.args.get("min_price", 0)) # premium filter (lst)

    if not sym or not expdt or not dt:
        return jsonify({"ok": False, "error": "sym, expdt and dt are required"}), 400
    _debug_log("api_optionchain request", {
        "sym": sym, "expdt": expdt, "dt": dt,
        "count": count, "min_price": min_price
    })

    # 1) cash open (for ATM reference) from NIFTY (or the same symbol if you prefer)
    q_cash = text("""
        SELECT opn
        FROM tblyahoo
        WHERE sym = :cash_sym AND dt = :dt
        LIMIT 1
    """)
    with ENGINE.connect() as conn:
        cash_open = conn.execute(q_cash, {"cash_sym": sym, "dt": dt}).scalar()

    # 2) load FO for that sym/expdt/dt
    q = text("""
        SELECT
            stk, opt,
            opn, hgh, low, cls, lst,
            oi, chg_oi,
            tvol, tval,
            notrn,
            lot,
            dt
        FROM tblfo
        WHERE sym LIKE :sym AND expdt = :expdt AND dt = :dt
        ORDER BY stk, opt
    """)
    
    with ENGINE.connect() as conn:
        # quick debug count to see if any raw rows exist for this selection
        cnt = conn.execute(
            text("SELECT COUNT(*) FROM tblfo WHERE sym LIKE :sym AND expdt = :expdt AND dt = :dt"),
            {"sym": f"{sym}%", "expdt": expdt, "dt": dt}
        ).scalar()
        _debug_log("api_optionchain raw tblfo rows", {
            "sym": sym, "expdt": expdt, "dt": dt, "count": int(cnt or 0)
        })
        print(q, {"sym": f"{sym}%", "expdt": expdt, "dt": dt})
        df = pd.read_sql(q, conn, params={"sym": f"{sym}%", "expdt": expdt, "dt": dt})

    print("*--------------optionchain raw rows loaded:", len(df))
    if df.empty:
        _debug_log("api_optionchain response", {"ok": True, "rows": 0, "sym": sym, "expdt": expdt, "dt": dt})
        return jsonify({
            "ok": True, "sym": sym, "expdt": expdt, "dt": dt,
            "cash_open": cash_open, "atm_strike": None, "rows": []
        })

    def norm_opt(x):
        if not isinstance(x, str):
            return ""
        u = x.upper()
        if "CE" in u or u == "C" or "CALL" in u:
            return "CE"
        if "PE" in u or u == "P" or "PUT" in u:
            return "PE"
        if u.startswith("C"):
            return "CE"
        if u.startswith("P"):
            return "PE"
        return u

    df["opt_n"] = df["opt"].apply(norm_opt)

    # Pivot chain: one row per strike with CE_ and PE_ cols
    ce_cols = ["opn", "hgh", "low", "cls", "lst", "oi", "chg_oi", "tvol", "tval", "notrn", "lot"]
    pe_cols = ["opn", "hgh", "low", "cls", "lst", "oi", "chg_oi", "tvol", "tval", "notrn", "lot"]

    ce = df[df["opt_n"] == "CE"][["stk"] + ce_cols].rename(columns={c: f"CE_{c}" for c in ce_cols})
    pe = df[df["opt_n"] == "PE"][["stk"] + pe_cols].rename(columns={c: f"PE_{c}" for c in pe_cols})

    chain = pd.merge(ce, pe, on="stk", how="outer").sort_values("stk").reset_index(drop=True)
    if "CE_lot" in chain.columns or "PE_lot" in chain.columns:
        chain["lot"] = chain.get("CE_lot")
        if "PE_lot" in chain.columns:
            chain["lot"] = chain["lot"].fillna(chain["PE_lot"])
    if "lot" in chain.columns:
        chain["lot"] = chain["lot"].fillna(1)

    # 3) premium filter (lst)
    if min_price > 0:
        ce_ok = chain["CE_lst"].fillna(0) >= min_price
        pe_ok = chain["PE_lst"].fillna(0) >= min_price
        chain = chain[ce_ok | pe_ok].copy()

    if chain.empty:
        _debug_log("api_optionchain response", {"ok": True, "rows": 0, "sym": sym, "expdt": expdt, "dt": dt})
        return jsonify({
            "ok": True, "sym": sym, "expdt": expdt, "dt": dt,
            "cash_open": cash_open, "atm_strike": None, "rows": []
        })

    # 4) find ATM strike (closest to cash open)
    atm_strike = None
    if cash_open is not None:
        chain["dist"] = (chain["stk"] - float(cash_open)).abs()
        atm_row = chain.loc[chain["dist"].idxmin()]
        atm_strike = float(atm_row["stk"])

        # 5) take ±count strikes around ATM
        strikes = chain["stk"].dropna().unique()
        strikes = sorted([float(s) for s in strikes])
        atm_idx = min(range(len(strikes)), key=lambda i: abs(strikes[i] - float(cash_open)))

        lo = max(0, atm_idx - count)
        hi = min(len(strikes) - 1, atm_idx + count)
        keep = set(strikes[lo:hi+1])

        chain = chain[chain["stk"].astype(float).isin(keep)].copy()

    # cleanup
    if "dist" in chain.columns:
        chain.drop(columns=["dist"], inplace=True)

    rows = chain.sort_values("stk").to_dict(orient="records")

    _debug_log("api_optionchain response", {
        "ok": True,
        "sym": sym,
        "expdt": expdt,
        "dt": dt,
        "rows": len(rows),
        "atm_strike": atm_strike
    })
    return jsonify({
        "ok": True,
        "sym": sym,
        "expdt": expdt,
        "dt": dt,
        "cash_open": cash_open,
        "atm_strike": atm_strike,
        "rows": rows
    })


@app.get("/api/fo_dates")
def api_fo_dates():
    sym = request.args.get("sym", "").strip()
    expdt = request.args.get("expdt", "").strip()
    if not sym or not expdt:
        return jsonify({"ok": False, "error": "sym and expdt are required"}), 400

    q = text("""
        SELECT DISTINCT dt
        FROM tblfo
        WHERE sym = :sym AND expdt = :expdt AND dt IS NOT NULL
        ORDER BY dt
    """)
    with ENGINE.connect() as conn:
        rows = conn.execute(q, {"sym": sym, "expdt": expdt}).fetchall()
    dates = [_fmt_expdt(r[0]) for r in rows]
    return jsonify({"ok": True, "sym": sym, "expdt": expdt, "dates": dates})


if __name__ == "__main__":
    # Run: python app.py
    app.run(host="0.0.0.0", port=5000, debug=True)
