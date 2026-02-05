"""
NIFTY FO Review (Cash + Options OI + PL Performers)
Refactored: processing and output/printing separated

Outputs:
- JSON (default; optional --json [outfile.json])

Notes:
- Core processing functions do NOT print.
- Performers are stored in TWO forms:
  1) performers_raw (tidy rows, one row per contract)
  2) performers (wide display, 1 row per expiry with 4 buckets)

No new dependencies (uses stdlib json).
"""

import json
import calendar
from datetime import date, datetime
from decimal import Decimal
from typing import Any, Dict, List, Optional, Tuple

import pandas as pd
import agent_sql as asql


# -----------------------------
# Formatting helpers
# -----------------------------
def _format_top_strikes(rows, n=2):
    out = []
    for i in range(n):
        if i < len(rows):
            r = rows[i]
            if isinstance(r, dict):
                out.append((r.get("stk"), r.get("oi")))
            else:
                out.append((r[0], r[1]) if len(r) >= 2 else (None, None))
        else:
            out.append((None, None))
    return out


def _fmt(v):
    if v is None:
        return ""
    if isinstance(v, (int, float)) and float(v).is_integer():
        return str(int(v))
    return str(v)


def _fmt_stk(v):
    if v is None:
        return ""
    try:
        f = float(v)
        return str(int(f)) if f.is_integer() else str(f)
    except Exception:
        return str(v)


def _fmt_pl(v):
    # Signed, comma-separated, no decimals; default +0
    if v is None:
        return "+0"
    try:
        n = int(round(float(v)))
        return f"{n:+,d}"
    except Exception:
        return "+0"


def _to_float(x):
    if x is None:
        return None
    if isinstance(x, Decimal):
        return float(x)
    try:
        return float(x)
    except Exception:
        return None


def _to_str_date(x):
    if x is None:
        return ""
    try:
        return x.isoformat()
    except Exception:
        return str(x)


# -----------------------------
# Performers: RAW tidy DataFrame
# -----------------------------
def performers_table_df(perf_map: dict) -> pd.DataFrame:
    """
    RAW / TIDY performers table:
    One row per contract, with columns:
      expiry, side, bucket, rank, cont, opt, stk, pl, expdt
    """
    rows = []
    bucket_order = ["ce_top3", "ce_bot3", "pe_top3", "pe_bot3"]

    for expiry in sorted(perf_map.keys()):
        p = perf_map.get(expiry, {}) or {}

        for bucket in bucket_order:
            contracts = p.get(bucket, []) or []

            side = "CE" if bucket.startswith("ce_") else "PE"
            bucket_label = "TOP" if bucket.endswith("top3") else "BOTTOM"

            for i, r in enumerate(contracts, start=1):
                rows.append(
                    {
                        "expiry": str(expiry),
                        "side": side,
                        "bucket": bucket_label,
                        "rank": i,
                        "cont": r.get("cont"),
                        "opt": r.get("opt"),
                        "stk": _to_float(r.get("stk")),
                        "pl": _to_float(r.get("pl")),
                        "expdt": _to_str_date(r.get("expdt")),
                    }
                )

    if not rows:
        return pd.DataFrame(columns=["expiry", "side", "bucket", "rank", "cont", "opt", "stk", "pl", "expdt"])
    return pd.DataFrame(rows)


# -----------------------------
# Date + expiry helpers
# -----------------------------
def _normalize_dt(dt_in) -> date:
    if isinstance(dt_in, date) and not isinstance(dt_in, datetime):
        return dt_in
    if isinstance(dt_in, datetime):
        return dt_in.date()
    if isinstance(dt_in, str):
        return pd.to_datetime(dt_in, errors="coerce").date()
    return pd.to_datetime(dt_in, errors="coerce").date()


def _last_thursday(d: date) -> date:
    last_day = calendar.monthrange(d.year, d.month)[1]
    cur = d.replace(day=last_day)
    while cur.weekday() != 3:  # Thu=3
        cur = cur.replace(day=cur.day - 1)
    return cur


def _select_month_exp(d: date) -> date:
    """
    NSE monthly expiry: last Thursday of month.
    If expiry already passed (< d), roll to next month last Thursday.
    """
    exp = _last_thursday(d)
    if exp < d:
        # first day next month
        next_month_first = (pd.Timestamp(d).replace(day=1) + pd.offsets.MonthBegin(1)).date()
        exp = _last_thursday(next_month_first)
    return exp


# -----------------------------
# DB availability helpers
# -----------------------------
def _has_any_fo_data(conn) -> bool:
    cur = conn.cursor()
    cur.execute("SELECT 1 FROM tblfo WHERE sym='NIFTY' LIMIT 1")
    row = cur.fetchone()
    cur.close()
    return row is not None


def _get_fo_available_date(conn, dt: date) -> Optional[date]:
    """Nearest FO dt <= requested dt for NIFTY."""
    cur = conn.cursor()
    cur.execute(
        """
        SELECT MAX(dt) FROM tblfo
        WHERE sym='NIFTY' AND dt <= %s
        """,
        (dt,),
    )
    row = cur.fetchone()
    cur.close()
    return row[0] if row and row[0] else None


# -----------------------------
# Core processing (NO PRINTS)
# -----------------------------
def compute_cash_summary(conn, dt: date) -> Dict[str, Any]:
    """
    Uses tblyahoo NIFTY spot to compute open/gap/range/day-type summary.
    Returns dict with:
      - ok (bool)
      - msg (str) if not ok
      - fields: opn, hgh, low, cls, pcls, gap_text, gap_pct, day_type, range_pct, bias
      - summary_text (str)
    """
    cur = conn.cursor(dictionary=True)

    cur.execute(
        """
        SELECT dt, opn, hgh, low, cls
        FROM tblyahoo
        WHERE sym='NIFTY' AND dt=%s
        """,
        (dt,),
    )
    nifty = cur.fetchone()
    if not nifty:
        cur.close()
        return {"ok": False, "msg": f"No NIFTY data available for {dt}"}

    opn, hgh, low, cls = nifty["opn"], nifty["hgh"], nifty["low"], nifty["cls"]

    cur.execute(
        """
        SELECT cls FROM tblyahoo
        WHERE sym='NIFTY' AND dt < %s
        ORDER BY dt DESC LIMIT 1
        """,
        (dt,),
    )
    prev = cur.fetchone()
    cur.close()

    pcls = prev["cls"] if prev else None

    gap_text = "flat open"
    gap_pct = None
    if pcls:
        gap_pct = ((opn - pcls) / pcls) * 100
        if gap_pct > 0.3:
            gap_text = "gap-up opening"
        elif gap_pct < -0.3:
            gap_text = "gap-down opening"

    range_pct = ((hgh - low) / opn) * 100 if opn else None
    if range_pct is None:
        day_type = "unknown"
    elif range_pct > 1.2:
        day_type = "highly volatile session"
    elif abs(cls - opn) / opn > 0.5 / 100:
        day_type = "directional trending day"
    else:
        day_type = "range-bound session"

    bias = "bullish" if cls >= opn else "bearish"

    open_line = f"Nifty Open: {gap_text}"
    if gap_pct is not None and pcls is not None:
        open_line += f" | Open {opn:.2f} vs Prev Close {pcls:.2f} ({gap_pct:+.2f}%)"
    else:
        open_line += f" | Open {opn:.2f}"

    movement_line = (
        f"Nifty Movement: {day_type} | Range {low:.2f} to {hgh:.2f} "
        f"({range_pct:.2f}%)"
        if range_pct is not None
        else f"Nifty Movement: {day_type}"
    )

    close_chg = cls - opn
    close_pct = (close_chg / opn) * 100 if opn else 0
    final_line = (
        f"Final Movement: Close {cls:.2f} vs Open {opn:.2f} "
        f"({close_chg:+.2f}, {close_pct:+.2f}%) | Bias {bias}"
    )

    summary_text = "\n".join([open_line, movement_line, final_line])

    return {
        "ok": True,
        "dt": str(dt),
        "opn": opn,
        "hgh": hgh,
        "low": low,
        "cls": cls,
        "pcls": pcls,
        "gap_text": gap_text,
        "gap_pct": gap_pct,
        "range_pct": range_pct,
        "day_type": day_type,
        "bias": bias,
        "summary_text": summary_text,
    }


def compute_oi_summary(conn, fo_dt: date) -> Tuple[pd.DataFrame, List[date], Dict[str, Any]]:
    """
    Builds OI summary df per expiry and returns:
      (oi_df, kept_exps, debug_info)

    kept_exps are expiry dates that pass threshold.
    """
    cur = conn.cursor(dictionary=True)
    oi_sql = """
        SELECT expdt, stk, opt, SUM(oi) oi, SUM(chg_oi) chg_oi
        FROM tblfo
        WHERE dt=%s AND sym='NIFTY' AND opt IN ('CE','PE')
        GROUP BY expdt, stk, opt
        ORDER BY expdt ASC
    """
    cur.execute(oi_sql, (fo_dt,))
    oi_rows = cur.fetchall()
    cur.close()

    by_exp: Dict[date, Dict[str, List[dict]]] = {}
    for r in oi_rows:
        exp = r["expdt"]
        opt = r["opt"]
        by_exp.setdefault(exp, {"CE": [], "PE": []})
        by_exp[exp][opt].append(r)

    df_cols = ["exp", "ce_top", "pe_top", "ce_top_2", "pe_top_2", "ce_gn", "ce_ls", "pe_gn", "pe_ls"]
    df_rows = []
    kept_exps: List[date] = []

    for exp in sorted(by_exp.keys()):
        ce_rows = sorted(by_exp[exp]["CE"], key=lambda r: float(r["oi"] or 0), reverse=True)
        pe_rows = sorted(by_exp[exp]["PE"], key=lambda r: float(r["oi"] or 0), reverse=True)

        ce_top_oi = float(ce_rows[0]["oi"] or 0) if ce_rows else 0.0
        pe_top_oi = float(pe_rows[0]["oi"] or 0) if pe_rows else 0.0

        # keep your threshold logic unchanged
        if ce_top_oi <= 5000 or pe_top_oi <= 5000:
            continue

        kept_exps.append(exp)
        ce_top = _format_top_strikes(ce_rows, 2)
        pe_top = _format_top_strikes(pe_rows, 2)

        def _max_min_chg(rws):
            if not rws:
                return (None, None), (None, None)
            max_row = max(rws, key=lambda r: float(r["chg_oi"] or 0))
            min_row = min(rws, key=lambda r: float(r["chg_oi"] or 0))
            return (max_row.get("stk"), max_row.get("chg_oi")), (min_row.get("stk"), min_row.get("chg_oi"))

        ce_gain, ce_loss = _max_min_chg(ce_rows)
        pe_gain, pe_loss = _max_min_chg(pe_rows)

        df_rows.append(
            {
                "exp": exp.strftime("%Y-%m-%d") if hasattr(exp, "strftime") else str(exp),
                "ce_top": _fmt(ce_top[0][0]),
                "pe_top": _fmt(pe_top[0][0]),
                "ce_top_2": _fmt(ce_top[1][0]),
                "pe_top_2": _fmt(pe_top[1][0]),
                "ce_gn": _fmt(ce_gain[0]),
                "ce_ls": _fmt(ce_loss[0]),
                "pe_gn": _fmt(pe_gain[0]),
                "pe_ls": _fmt(pe_loss[0]),
            }
        )

    oi_df = pd.DataFrame(df_rows, columns=df_cols)
    dbg = {
        "oi_sql": " ".join(oi_sql.split()),
        "oi_rows_fetched": len(oi_rows),
        "oi_summary_rows_kept": len(df_rows),
        "kept_exps_count": len(kept_exps),
    }
    return oi_df, kept_exps, dbg


def compute_pl_performers(conn, fo_dt: date, kept_exps: List[date], cash_open: Optional[float]) -> Tuple[Dict[str, dict], Dict[str, Any]]:
    """
    Builds perf_map per expiry:
      perf_map[exp_txt] = {ce_top3, ce_bot3, pe_top3, pe_bot3}

    Returns (perf_map, debug_info)
    """
    perf_map: Dict[str, dict] = {}

    if not kept_exps:
        return perf_map, {"pl_rows_fetched": 0, "kept_exps_count": 0}

    cur2 = conn.cursor(dictionary=True)
    pl_sql = """
        SELECT expdt, cont, opt, stk, pl
        FROM tblfo
        WHERE dt=%s AND sym='NIFTY' AND expdt IN ({})
    """.format(",".join(["%s"] * len(kept_exps)))

    cur2.execute(pl_sql, (fo_dt, *kept_exps))
    perf_rows = cur2.fetchall()
    cur2.close()

    by_exp_pl: Dict[date, List[dict]] = {}
    for r in perf_rows:
        exp = r["expdt"]
        by_exp_pl.setdefault(exp, []).append(r)

    for exp in kept_exps:
        rows = [r for r in by_exp_pl.get(exp, []) if r.get("pl") is not None]
        if not rows:
            continue

        ce_rows = [r for r in rows if (r.get("opt") == "CE")]
        pe_rows = [r for r in rows if (r.get("opt") == "PE")]

        # OTM filtering (keep same rule)
        if cash_open is not None:
            ce_rows = [r for r in ce_rows if r.get("stk") is not None and float(r["stk"]) > float(cash_open)]
            pe_rows = [r for r in pe_rows if r.get("stk") is not None and float(r["stk"]) < float(cash_open)]

        ce_top3 = sorted(ce_rows, key=lambda r: float(r["pl"] or 0), reverse=True)[:3]
        ce_bot3 = sorted(ce_rows, key=lambda r: float(r["pl"] or 0))[:3]
        pe_top3 = sorted(pe_rows, key=lambda r: float(r["pl"] or 0), reverse=True)[:3]
        pe_bot3 = sorted(pe_rows, key=lambda r: float(r["pl"] or 0))[:3]

        exp_txt = exp.strftime("%Y-%m-%d") if hasattr(exp, "strftime") else str(exp)
        perf_map[exp_txt] = {"ce_top3": ce_top3, "ce_bot3": ce_bot3, "pe_top3": pe_top3, "pe_bot3": pe_bot3}

    dbg = {"pl_sql": " ".join(pl_sql.split()), "pl_rows_fetched": len(perf_rows), "kept_exps_count": len(kept_exps)}
    return perf_map, dbg


def process_nifty_day(dt_in, conn) -> Dict[str, Any]:
    """
    Master processing for 'day' mode.
    Returns a single dict: fully JSON-serializable via to_jsonable().
    """
    dt = _normalize_dt(dt_in)

    cash = compute_cash_summary(conn, dt)
    if not cash.get("ok"):
        # Return early: no cash data -> cannot do rest
        return {
            "ok": False,
            "requested_dt": str(dt),
            "fo_dt_used": None,
            "fallback": None,
            "cash": cash,
            "oi_summary": [],
            "performers": [],
            "debug": {},
        }

    # FO availability checks
    if not _has_any_fo_data(conn):
        return {
            "ok": False,
            "requested_dt": str(dt),
            "fo_dt_used": None,
            "fallback": None,
            "cash": cash,
            "oi_summary": [],
            "performers": [],
            "debug": {"msg": "No FO data available for NIFTY in tblfo"},
        }

    fo_dt = _get_fo_available_date(conn, dt)
    if not fo_dt:
        return {
            "ok": False,
            "requested_dt": str(dt),
            "fo_dt_used": None,
            "fallback": None,
            "cash": cash,
            "oi_summary": [],
            "performers": [],
            "debug": {"msg": f"No FO data available for NIFTY on or before {dt}"},
        }

    fallback = fo_dt != dt

    oi_df, kept_exps, dbg_oi = compute_oi_summary(conn, fo_dt)
    perf_map, dbg_pl = compute_pl_performers(conn, fo_dt, kept_exps, cash_open=cash.get("opn"))

    perf_df = performers_table_df(perf_map)

    return {
        "ok": True,
        "requested_dt": str(dt),
        "fo_dt_used": str(fo_dt),
        "fallback": bool(fallback),
        "cash": cash,
        "oi_summary": oi_df.to_dict(orient="records"),
        "performers": perf_df.to_dict(orient="records"),
        "debug": {
            "oi": dbg_oi,
            "pl": dbg_pl,
        },
    }


def process_nifty_week(dt_in, conn) -> Dict[str, Any]:
    """
    'week' mode: same as your original weekly output, but JSON-friendly.
    Note: It uses tblyahoo only + monthly expiry selection.
    """
    dt = _normalize_dt(dt_in)

    cur = conn.cursor(dictionary=True)
    cur.execute(
        """
        SELECT dt, cls
        FROM tblyahoo
        WHERE sym='NIFTY' AND dt <= %s
        ORDER BY dt DESC
        LIMIT 8
        """,
        (dt,),
    )
    rows = cur.fetchall()
    cur.close()

    if len(rows) < 2:
        return {"ok": False, "requested_dt": str(dt), "msg": "Not enough NIFTY data to compute weekly movement", "rows": []}

    rows = list(reversed(rows))
    rows = rows[-8:]

    df_cols = ["dt", "exp", "mv", "ce_top", "pe_top", "ce_top_2", "pe_top_2", "ce_gn", "ce_ls", "pe_gn", "pe_ls"]
    df_rows = []

    for i in range(1, len(rows)):
        d = rows[i]["dt"]
        prev_cls = rows[i - 1]["cls"]
        cur_cls = rows[i]["cls"]
        nifty_move = (cur_cls - prev_cls) if prev_cls is not None else None

        exp_dt = _select_month_exp(d)

        # monthly OI for that day/exp
        cur2 = conn.cursor(dictionary=True)
        sql = """
            SELECT stk, opt, SUM(oi) oi, SUM(chg_oi) chg_oi
            FROM tblfo
            WHERE dt=%s AND sym='NIFTY' AND opt IN ('CE','PE') AND expdt=%s
            GROUP BY stk, opt
            ORDER BY opt, oi DESC
        """
        cur2.execute(sql, (d, exp_dt))
        rws = cur2.fetchall()
        cur2.close()

        ce_rows = [r for r in rws if r.get("opt") == "CE"]
        pe_rows = [r for r in rws if r.get("opt") == "PE"]

        ce_top = _format_top_strikes(ce_rows, 2)
        pe_top = _format_top_strikes(pe_rows, 2)

        def _max_min_chg(rws2):
            if not rws2:
                return (None, None), (None, None)
            max_row = max(rws2, key=lambda r: float(r["chg_oi"] or 0))
            min_row = min(rws2, key=lambda r: float(r["chg_oi"] or 0))
            return (max_row.get("stk"), max_row.get("chg_oi")), (min_row.get("stk"), min_row.get("chg_oi"))

        ce_gain, ce_loss = _max_min_chg(ce_rows)
        pe_gain, pe_loss = _max_min_chg(pe_rows)

        df_rows.append(
            {
                "dt": d.strftime("%Y-%m-%d") if hasattr(d, "strftime") else str(d),
                "exp": exp_dt.strftime("%Y-%m-%d") if hasattr(exp_dt, "strftime") else str(exp_dt),
                "mv": f"{nifty_move:.2f}" if nifty_move is not None else "",
                "ce_top": _fmt(ce_top[0][0]),
                "pe_top": _fmt(pe_top[0][0]),
                "ce_top_2": _fmt(ce_top[1][0]),
                "pe_top_2": _fmt(pe_top[1][0]),
                "ce_gn": _fmt(ce_gain[0]),
                "ce_ls": _fmt(ce_loss[0]),
                "pe_gn": _fmt(pe_gain[0]),
                "pe_ls": _fmt(pe_loss[0]),
            }
        )

    df = pd.DataFrame(df_rows, columns=df_cols)
    return {"ok": True, "requested_dt": str(dt), "rows": df.to_dict(orient="records")}


# -----------------------------
# Rendering / Output (SEPARATE)
# -----------------------------
def render_console_day(result: Dict[str, Any], compact: bool = True) -> str:
    """
    Returns a single string to print for 'day' mode.
    """
    if not result.get("ok"):
        cash = result.get("cash", {})
        msg = cash.get("msg") or result.get("debug", {}).get("msg") or "Unknown error"
        return f"[ERROR] {msg}"

    lines = []
    lines.append(f"FO Date Used: {result.get('fo_dt_used')} (fallback={'YES' if result.get('fallback') else 'NO'})")
    lines.append(result["cash"]["summary_text"])
    lines.append("")

    oi_cols = ["exp", "ce_top", "ce_top_2", "pe_top", "pe_top_2", "ce_gn", "ce_ls", "pe_gn", "pe_ls"]
    oi = result.get("oi_summary", [])
    oi_df_print = pd.DataFrame(oi, columns=oi_cols)
    if not oi_df_print.empty:
        if "exp" in oi_df_print.columns:
            oi_df_print["exp"] = oi_df_print["exp"].astype(str)
        for c in oi_cols:
            if c != "exp" and c in oi_df_print.columns:
                oi_df_print[c] = pd.to_numeric(oi_df_print[c], errors="ignore")
        oi_df_print = oi_df_print.sort_values("exp")

    perf_cols = ["Expiry", "Top 3 OTM CE", "Bottom 3 OTM CE", "Top 3 OTM PE", "Bottom 3 OTM PE"]
    perf = result.get("performers", [])
    perf_df_print = pd.DataFrame(perf, columns=perf_cols)
    if not perf_df_print.empty and "Expiry" in perf_df_print.columns:
        perf_df_print = perf_df_print.sort_values("Expiry")

    with pd.option_context(
        "display.max_rows", None,
        "display.max_columns", None,
        "display.width", None,
        "display.max_colwidth", 60 if compact else None,
    ):
        if oi_df_print.empty:
            lines.append("No OI summary rows (threshold filtered or missing).")
        else:
            lines.append(oi_df_print.to_string(index=False))
        lines.append("")
        if perf_df_print.empty:
            lines.append("No PL data available for top performers")
        else:
            perf_df_disp = perf_df_print.copy()
            for col in perf_df_disp.columns:
                perf_df_disp[col] = perf_df_disp[col].astype(str).str.replace("\n", " | ")
            lines.append(perf_df_disp.to_string(index=False))

    return "\n".join(lines)


def render_console_week(result: Dict[str, Any]) -> str:
    if not result.get("ok"):
        return f"[ERROR] {result.get('msg', 'Unknown error')}"
    df = pd.DataFrame(result.get("rows", []))
    return df.to_string(index=False) if not df.empty else "No rows"


def to_jsonable(obj: Any) -> Any:
    if isinstance(obj, (date, datetime)):
        return obj.isoformat()
    if isinstance(obj, pd.DataFrame):
        return obj.to_dict(orient="records")
    if isinstance(obj, dict):
        return {k: to_jsonable(v) for k, v in obj.items()}
    if isinstance(obj, list):
        return [to_jsonable(x) for x in obj]
    return obj


def render_json(result: Dict[str, Any], pretty: bool = True) -> str:
    payload = to_jsonable(result)
    return json.dumps(payload, indent=2 if pretty else None, ensure_ascii=False, default=str)


def write_output(path: str, content: str) -> None:
    with open(path, "w", encoding="utf-8") as f:
        f.write(content)


# -----------------------------
# Public API wrappers
# -----------------------------
def analyze_nifty_day(dt_in, conn) -> Dict[str, Any]:
    return process_nifty_day(dt_in, conn)


def analyze_nifty_week(dt_in, conn) -> Dict[str, Any]:
    return process_nifty_week(dt_in, conn)

import html
import json
from datetime import datetime
from typing import Any, Dict, List, Optional

import pandas as pd


def nifty_json_to_html(
    payload: Dict[str, Any],
    out_path: str = "nifty_day.html",
    title: str = "NIFTY FO Daily Report",
) -> str:
    """
    Convert your DAY JSON payload (same structure you pasted) into a user-friendly HTML report.

    - Uses only stdlib + pandas
    - Writes HTML to `out_path`
    - Returns out_path

    Sections:
      1) Header + meta (requested_dt, fo_dt_used, fallback)
      2) Cash summary (preformatted)
      3) OI Summary table
      4) PL Performers (pivoted into readable table)
      5) Debug (collapsible)

    Usage:
        data = json.load(open("nifty_day.json","r",encoding="utf-8"))
        nifty_json_to_html(data, "nifty_day.html")
    """
    ok = bool(payload.get("ok"))
    requested_dt = str(payload.get("requested_dt", ""))
    fo_dt_used = str(payload.get("fo_dt_used", ""))
    fallback = "YES" if payload.get("fallback") else "NO"

    cash = payload.get("cash") or {}
    cash_text = str(cash.get("summary_text", "") or "")
    cash_text_esc = html.escape(cash_text)

    # ---------- OI SUMMARY ----------
    oi_cols = ["exp", "ce_top", "ce_top_2", "pe_top", "pe_top_2", "ce_gn", "ce_ls", "pe_gn", "pe_ls"]
    oi_df = pd.DataFrame(payload.get("oi_summary") or [], columns=oi_cols)
    if not oi_df.empty and "exp" in oi_df.columns:
        oi_df["exp"] = oi_df["exp"].astype(str)
        oi_df = oi_df.sort_values("exp").reset_index(drop=True)

    # render with safe HTML
    oi_html = oi_df.to_html(index=False, escape=True) if not oi_df.empty else "<p class='muted'>No OI rows.</p>"

    # ---------- PERFORMERS (TIDY -> PIVOT) ----------
    perf = payload.get("performers") or []
    perf_df = pd.DataFrame(perf)

    perf_html = "<p class='muted'>No PL performers.</p>"
    if not perf_df.empty:
        # Defensive types
        for c in ["expiry", "side", "bucket"]:
            if c in perf_df.columns:
                perf_df[c] = perf_df[c].astype(str)

        # Create display cell: "25700CE (+929.5)" (signed)
        def _fmt_num(x: Any) -> str:
            try:
                if x is None or (isinstance(x, float) and pd.isna(x)):
                    return ""
                # remove .0 if integer-like
                fx = float(x)
                return str(int(fx)) if fx.is_integer() else f"{fx:.2f}"
            except Exception:
                return str(x)

        def _fmt_pl(x: Any) -> str:
            try:
                if x is None or (isinstance(x, float) and pd.isna(x)):
                    return ""
                fx = float(x)
                # show commas, 2 decimals only if needed
                return f"{fx:+,.2f}".rstrip("0").rstrip(".")
            except Exception:
                return f"{x}"

        perf_df["cell"] = (
            perf_df.get("stk").map(_fmt_num).fillna("")
            + perf_df.get("opt").fillna("")
            + " ("
            + perf_df.get("pl").map(_fmt_pl).fillna("")
            + ")"
        )

        # Pivot into the classic 4 columns with 3 rows per expiry
        # columns: Expiry | Top 3 OTM CE | Bottom 3 OTM CE | Top 3 OTM PE | Bottom 3 OTM PE
        # where each cell is 3 lines (rank 1..3)
        perf_df["col_name"] = perf_df.apply(
            lambda r: (
                ("Top 3 OTM " if r.get("bucket") == "TOP" else "Bottom 3 OTM ")
                + str(r.get("side", "")).upper()
            ),
            axis=1,
        )

        # ensure rank exists
        if "rank" not in perf_df.columns:
            perf_df["rank"] = 1

        # group -> join as <br>
        grouped = (
            perf_df.sort_values(["expiry", "col_name", "rank"])
            .groupby(["expiry", "col_name"])["cell"]
            .apply(lambda s: "<br>".join([html.escape(x) for x in s.tolist()]))
            .reset_index()
        )

        pivot = grouped.pivot(index="expiry", columns="col_name", values="cell").reset_index()
        pivot = pivot.rename(columns={"expiry": "Expiry"})
        # order columns if present
        want_cols = ["Expiry", "Top 3 OTM CE", "Bottom 3 OTM CE", "Top 3 OTM PE", "Bottom 3 OTM PE"]
        for c in want_cols:
            if c not in pivot.columns:
                pivot[c] = ""
        pivot = pivot[want_cols]

        perf_html = pivot.to_html(index=False, escape=False)

    # ---------- DEBUG ----------
    dbg = payload.get("debug") or {}
    dbg_pre = html.escape(json.dumps(dbg, indent=2, ensure_ascii=False))

    # ---------- Build HTML ----------
    status_badge = "OK" if ok else "ERROR"
    status_class = "ok" if ok else "bad"

    html_doc = f"""<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8"/>
  <meta name="viewport" content="width=device-width, initial-scale=1"/>
  <title>{html.escape(title)}</title>
  <style>
    body {{
      font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, Arial, sans-serif;
      margin: 20px;
      color: #222;
      background: #fff;
    }}
    .container {{ max-width: 1100px; margin: 0 auto; }}
    .header {{ display:flex; align-items:flex-start; justify-content:space-between; gap:12px; flex-wrap:wrap; }}
    h1 {{ margin:0; font-size: 22px; }}
    .meta {{ color:#555; margin-top:6px; }}
    .badge {{
      padding: 6px 10px;
      border-radius: 999px;
      font-weight: 600;
      font-size: 12px;
      border: 1px solid #ddd;
      background: #f6f6f6;
    }}
    .badge.ok {{ border-color: #bfe3bf; background: #eef9ee; }}
    .badge.bad {{ border-color: #f1b5b5; background: #fdecec; }}
    .block {{ margin: 16px 0; }}
    .card {{
      border: 1px solid #e0e0e0;
      border-radius: 10px;
      padding: 12px 14px;
      background: #fafafa;
    }}
    .mono {{
      font-family: ui-monospace, SFMono-Regular, Menlo, Consolas, "Liberation Mono", monospace;
      white-space: pre-wrap;
      margin: 0;
    }}
    table {{
      border-collapse: collapse;
      width: 100%;
      margin-top: 8px;
      font-size: 14px;
    }}
    th, td {{
      border: 1px solid #d6d6d6;
      padding: 8px 10px;
      vertical-align: top;
      text-align: left;
    }}
    th {{
      background: #f1f1f1;
      position: sticky;
      top: 0;
      z-index: 1;
    }}
    .muted {{ color:#777; }}
    details summary {{
      cursor: pointer;
      user-select: none;
      font-weight: 600;
    }}
    .footer {{
      margin-top: 18px;
      color: #888;
      font-size: 12px;
    }}
  </style>
</head>
<body>
  <div class="container">
    <div class="header">
      <div>
        <h1>{html.escape(title)}</h1>
        <div class="meta">
          Requested Date: <b>{html.escape(requested_dt)}</b> |
          FO Date Used: <b>{html.escape(fo_dt_used)}</b> |
          Fallback: <b>{html.escape(fallback)}</b>
        </div>
      </div>
      <div class="badge {status_class}">{status_badge}</div>
    </div>

    <div class="block">
      <h3>Cash Summary</h3>
      <div class="card"><pre class="mono">{cash_text_esc}</pre></div>
    </div>

    <div class="block">
      <h3>OI Summary</h3>
      {oi_html}
    </div>

    <div class="block">
      <h3>PL Performers</h3>
      <div class="muted" style="margin-bottom:6px;">(Top/Bottom 3 OTM contracts per expiry)</div>
      {perf_html}
    </div>

    <div class="block">
      <details>
        <summary>Debug</summary>
        <div class="card" style="margin-top:10px;"><pre class="mono">{dbg_pre}</pre></div>
      </details>
    </div>

    <div class="footer">
      Generated on {html.escape(datetime.now().strftime("%Y-%m-%d %H:%M:%S"))}
    </div>
  </div>
</body>
</html>
"""

    with open(out_path, "w", encoding="utf-8") as f:
        f.write(html_doc)

    return out_path

# -----------------------------
# MAIN
# -----------------------------
if __name__ == "__main__":
    import sys

    # Usage:
    #   python agent_nifty_review.py 2026-02-04 day
    #   python agent_nifty_review.py 2026-02-04 week
    # Optional:
    #   python agent_nifty_review.py 2026-02-04 day --json out.json
    if len(sys.argv) < 3:
        print("Usage: python agent_nifty_review.py <YYYY-MM-DD> <day|week> [--json [outfile.json]]")
        raise SystemExit(1)

    dt_arg = sys.argv[1]
    mode = sys.argv[2].lower()
    json_flag = "--json" in sys.argv

    out_json_path = None
    if json_flag:
        try:
            idx = sys.argv.index("--json")
            if idx + 1 < len(sys.argv) and not sys.argv[idx + 1].startswith("--"):
                out_json_path = sys.argv[idx + 1]
        except Exception:
            out_json_path = None

    # Always persist JSON output here (per request).
    default_json_path = "nifty_perf.json"
    

    conn = asql.getConn()

    if mode == "week":
        res = analyze_nifty_week(dt_arg, conn)

        js = render_json(res, pretty=True)
        write_output(default_json_path, js)
        if out_json_path:
            write_output(out_json_path, js)
            print(f"[OK] Wrote JSON -> {out_json_path}")
        else:
            print(js)

    else:
        res = analyze_nifty_day(dt_arg, conn)

        js = render_json(res, pretty=True)
        write_output(default_json_path, js)
        if out_json_path:
            write_output(out_json_path, js)
            print(f"[OK] Wrote JSON -> {out_json_path}")
        else:
            print(js)
