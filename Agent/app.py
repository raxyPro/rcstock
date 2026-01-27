from flask import Flask, render_template, request, jsonify
from sqlalchemy import create_engine, text
import pandas as pd
import os
from datetime import date

app = Flask(__name__)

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
    for sym, expdt in rows:
        if not sym or not expdt:
            continue
        cache.setdefault(sym, []).append(_fmt_expdt(expdt))
    return cache

@app.get("/")
def index():
    symbols = get_symbols()
    return render_template("index.html", symbols=symbols)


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
    if not sym:
        return jsonify({"ok": False, "error": "sym is required"}), 400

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
    latest_cls = latest[4] if latest[4] is not None else None
    prev_cls = prev[4] if prev and prev[4] is not None else None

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
    }
    return jsonify({"ok": True, "sym": sym, "data": data})

@app.get("/api/expiries")
def api_expiries():
    sym = request.args.get("sym", "").strip()
    if not sym:
        return jsonify({"ok": False, "error": "sym is required"}), 400

    global EXPIRY_CACHE
    if not EXPIRY_CACHE:
        EXPIRY_CACHE = load_expiry_cache()

    expiries = EXPIRY_CACHE.get(sym, [])
    today = date.today().strftime("%Y-%m-%d")
    expiries = [d for d in expiries if d >= today]
    return jsonify({"ok": True, "sym": sym, "expiries": expiries})

@app.get("/api/expiries/all")
def api_expiries_all():
    global EXPIRY_CACHE
    if not EXPIRY_CACHE:
        EXPIRY_CACHE = load_expiry_cache()
    today = date.today().strftime("%Y-%m-%d")
    data = {sym: [d for d in exps if d >= today] for sym, exps in EXPIRY_CACHE.items()}
    return jsonify({"ok": True, "expiries": data})


@app.get("/api/optionchain")
def api_optionchain():
    sym = request.args.get("sym", "").strip()
    expdt = request.args.get("expdt", "").strip()
    dt = request.args.get("dt", "").strip()

    if not sym or not expdt or not dt:
        return jsonify({"ok": False, "error": "sym, expdt and dt are required"}), 400

    # Most common option chain layout:
    # group by strike (stk) and split by opt = 'CE'/'PE' (or 'CALL'/'PUT' depending your data)
    q = text("""
        SELECT
            stk,
            opt,
            opn, hgh, low, cls, lst,
            oi, chg_oi,
            tvol, tval,
            notrn,
            dt
        FROM tblfo
        WHERE sym = :sym AND expdt = :expdt AND dt = :dt
        ORDER BY stk, opt
    """)
    with ENGINE.connect() as conn:
        df = pd.read_sql(q, conn, params={"sym": sym, "expdt": expdt, "dt": dt})

    if df.empty:
        return jsonify({"ok": True, "sym": sym, "expdt": expdt, "rows": []})

    # Normalize opt values (if your table uses different values, adjust here)
    # We'll treat anything containing 'C' as CALL and 'P' as PUT as a fallback.
    def norm_opt(x):
        if not isinstance(x, str):
            return ""
        u = x.upper()
        if "CE" in u or u == "C" or "CALL" in u:
            return "CE"
        if "PE" in u or u == "P" or "PUT" in u:
            return "PE"
        # fallback: first letter
        if u.startswith("C"):
            return "CE"
        if u.startswith("P"):
            return "PE"
        return u

    df["opt_n"] = df["opt"].apply(norm_opt)

    # Pivot into chain: one row per strike with CE columns + PE columns
    ce = df[df["opt_n"] == "CE"].copy()
    pe = df[df["opt_n"] == "PE"].copy()

    ce_cols = ["opn", "hgh", "low", "cls", "lst", "oi", "chg_oi", "tvol", "tval", "notrn"]
    pe_cols = ["opn", "hgh", "low", "cls", "lst", "oi", "chg_oi", "tvol", "tval", "notrn"]

    ce = ce[["stk"] + ce_cols].rename(columns={c: f"CE_{c}" for c in ce_cols})
    pe = pe[["stk"] + pe_cols].rename(columns={c: f"PE_{c}" for c in pe_cols})

    chain = pd.merge(ce, pe, on="stk", how="outer").sort_values("stk")

    rows = chain.to_dict(orient="records")
    return jsonify({"ok": True, "sym": sym, "expdt": expdt, "dt": dt, "rows": rows})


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
