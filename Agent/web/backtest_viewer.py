# --- bootstrap: Agent root on sys.path, .env loaded, rcstock/libs importable ---
import os as _os, sys as _sys
_sys.path.insert(0, _os.path.abspath(_os.path.join(_os.path.dirname(__file__), "..")))
import agent_env  # noqa: E402
# -------------------------------------------------------------------------------
# A simple Flask app to view backtest runs stored in the database.
# Shows list of runkeys on the left, and backtests for selected runkey on the
from flask import Flask, render_template_string, request
import json
import pandas as pd
import srv_mysql as aq
from urllib.parse import quote
import re
from datetime import date

app = Flask(__name__)

HTML = """
<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Backtest Runs</title>
  <style>
    body { font-family: Arial, sans-serif; margin: 0; }
    .layout { display: flex; height: 100vh; }
    .left {
      width: 320px; border-right: 1px solid #ddd; overflow-y: auto;
      padding: 14px; background: #fafafa;
    }
    .right { flex: 1; overflow-y: auto; padding: 18px; }
    .runkey {
      display: block; padding: 10px; border: 1px solid #e5e5e5; margin-bottom: 8px;
      border-radius: 8px; text-decoration: none; color: #111; background: #fff;
    }
    .runkey.active { border-color: #333; background: #f0f0f0; }
    .muted { color: #666; font-size: 12px; margin-top: 4px; }
    .row { border-bottom: 1px solid #ddd; padding: 10px 0; }
    .row-header { display: flex; align-items: center; justify-content: space-between; gap: 12px; }
    .row-main { display: flex; align-items: center; gap: 10px; flex-wrap: wrap; }
    .name { font-weight: bold; }
    .profit { margin-left: 10px; color: #0a7; }
    .toggle { cursor: pointer; margin-right: 8px; user-select: none; font-weight: bold; }
    .data { display: none; margin-top: 10px; }
    table { border-collapse: collapse; width: 100%; font-size: 12px; }
    th, td { border: 1px solid #ccc; padding: 4px 6px; text-align: left; }
    th { background: #f3f3f3; }
    .topbar { display: flex; justify-content: space-between; align-items: baseline; }

    /* filter UI */
    .filters {
      display: flex; gap: 10px; flex-wrap: wrap;
      align-items: end;
      padding: 12px;
      border: 1px solid #e5e5e5;
      border-radius: 10px;
      background: #fafafa;
      margin: 10px 0 16px;
    }
    .fgrp { display: flex; flex-direction: column; gap: 4px; }
    .fgrp label { font-size: 12px; color: #444; }
    .fgrp input, .fgrp select {
      padding: 7px 8px; border: 1px solid #ccc; border-radius: 8px;
      font-size: 12px; min-width: 160px; background: white;
    }
    .fbtns { display:flex; gap:8px; }
    .btn {
      padding: 8px 10px; border-radius: 8px; border: 1px solid #333;
      background: #111; color: white; font-size: 12px; cursor: pointer;
    }
    .btn.secondary {
      background: white; color: #111; border-color: #bbb;
      text-decoration: none; display: inline-flex; align-items:center;
    }
    .summaryline { font-size: 12px; color:#444; margin: 6px 0 0; }
  </style>
</head>
<body>
  <div class="layout">
    <!-- LEFT: runkeys -->
    <div class="left">
      <div class="topbar">
        <h3 style="margin:0">Run Keys</h3>
        <a href="/" style="font-size:12px">Latest</a>
      </div>
      <div class="muted">Click a runkey to view its backtests.</div>
      <hr style="border:none;border-top:1px solid #e5e5e5;margin:12px 0">

      {% for r in runkeys %}
        <a class="runkey {% if r.runkey == selected_runkey %}active{% endif %}"
           href="/run/{{ r.runkey|urlencode }}">
          <div><b>{{ r.runkey }}</b></div>
          <div class="muted">Backtests: {{ r.cnt }} | Total Profit: {{ r.total_profit }}</div>
        </a>
      {% endfor %}
    </div>

    <!-- RIGHT: backtests for selected runkey -->
    <div class="right">
      {% if selected_runkey %}
        <h2 style="margin-top:0">Run: {{ selected_runkey }}</h2>

        <!-- FILTERS -->
        <form class="filters" method="get" action="/run/{{ selected_runkey|urlencode }}">
          <div class="fgrp">
            <label>Date from</label>
            <input type="date" name="dfrom" value="{{ filters.dfrom or '' }}">
          </div>
          <div class="fgrp">
            <label>Date to</label>
            <input type="date" name="dto" value="{{ filters.dto or '' }}">
          </div>

          <div class="fgrp">
            <label>Price range</label>
            <select name="pr">
              <option value="">All</option>
              {% for opt in filter_options.price_ranges %}
                <option value="{{ opt }}" {% if filters.pr == opt %}selected{% endif %}>{{ opt }}</option>
              {% endfor %}
            </select>
          </div>

          <div class="fgrp">
            <label>Safe distance</label>
            <select name="safe">
              <option value="">All</option>
              {% for opt in filter_options.safe_stks %}
                <option value="{{ opt }}" {% if filters.safe == opt %}selected{% endif %}>{{ opt }}</option>
              {% endfor %}
            </select>
          </div>

          <div class="fbtns">
            <button class="btn" type="submit">Apply</button>
            <a class="btn secondary" href="/run/{{ selected_runkey|urlencode }}">Reset</a>
          </div>

          <div style="flex-basis:100%"></div>
          <div class="summaryline">
            Showing {{ rows|length }} of {{ total_rows }} backtests
            {% if filters.dfrom or filters.dto or filters.pr or filters.safe %}
              (filtered)
            {% endif %}
          </div>
        </form>

        {% if rows and rows|length > 0 %}
          {% for row in rows %}
            <div class="row">
              <div class="row-header">
                <div class="row-main">
                  <span class="name">{{ row.backtest_name }}</span>
                  <span class="profit">Profit: {{ row.profit }}</span>
                  {% if row.meta %}
                    <span class="muted">
                      {% if row.meta.date_from and row.meta.date_to %}
                        {{ row.meta.date_from }} → {{ row.meta.date_to }}
                      {% endif %}
                      {% if row.meta.price_range %}
                        | PR: {{ row.meta.price_range }}
                      {% endif %}
                      {% if row.meta.safe_stk is not none %}
                        | Safe: {{ row.meta.safe_stk }}
                      {% endif %}
                    </span>
                  {% endif %}
                </div>
                <span class="toggle" data-target="data-{{ loop.index }}">+</span>
              </div>
              <div class="data" id="data-{{ loop.index }}">
                {{ row.table | safe }}
              </div>
            </div>
          {% endfor %}
        {% else %}
          <p>No backtests found for this runkey.</p>
        {% endif %}
      {% else %}
        <h2 style="margin-top:0">Select a runkey</h2>
        <p class="muted">Choose a runkey from the left to load its backtests.</p>
      {% endif %}
    </div>
  </div>

  <script>
    document.querySelectorAll('.toggle').forEach(function(el) {
      el.addEventListener('click', function() {
        var target = document.getElementById(el.getAttribute('data-target'));
        if (!target) return;
        if (target.style.display === 'none' || target.style.display === '') {
          target.style.display = 'block';
          el.textContent = '-';
        } else {
          target.style.display = 'none';
          el.textContent = '+';
        }
      });
    });
  </script>
</body>
</html>
"""

# Jinja filter for URL encoding
@app.template_filter('urlencode')
def urlencode_filter(s):
    return quote(str(s))

# -------- parsing helpers --------

_RX = re.compile(
    r"_(\d{4}-\d{2}-\d{2})_to_(\d{4}-\d{2}-\d{2})_.*?price_range_([\-]?\d+(?:\.\d+)?)-([\-]?\d+(?:\.\d+)?)_.*?safe_stk_(\d+)",
    re.IGNORECASE
)

def parse_backtest_name(name: str):
    """
    Extract:
      date_from, date_to (YYYY-MM-DD)
      price_range: "A-B"
      safe_stk: int
    Returns dict (values may be None if pattern not found).
    """
    if not name:
        return {"date_from": None, "date_to": None, "price_range": None, "safe_stk": None}

    m = _RX.search(name)
    if not m:
        return {"date_from": None, "date_to": None, "price_range": None, "safe_stk": None}

    dfrom, dto, p1, p2, safe = m.groups()
    price_range = f"{p1}-{p2}"
    return {"date_from": dfrom, "date_to": dto, "price_range": price_range, "safe_stk": int(safe)}

def _to_date(s: str):
    try:
        if not s:
            return None
        y, m, d = s.split("-")
        return date(int(y), int(m), int(d))
    except Exception:
        return None

# -------- db helpers --------

def _fetchall(conn, query, params=None):
    """Works with both DB-API and SQLAlchemy-ish engines."""
    if hasattr(conn, "cursor"):
        cur = conn.cursor()
        cur.execute(query, params or ())
        rows = cur.fetchall()
        cur.close()
        return rows
    else:
        return pd.read_sql(query, conn, params=params).values.tolist()

def fetch_runkeys(limit=200):
    conn = aq.conn
    query = """
        SELECT runkey, COUNT(*) as cnt, COALESCE(SUM(profit),0) as total_profit
        FROM tblbtrun
        WHERE runkey IS NOT NULL AND runkey <> ''
        GROUP BY runkey
        ORDER BY MAX(id) DESC
        LIMIT %s
    """
    rows = _fetchall(conn, query, (limit,))
    return [{"runkey": r[0], "cnt": int(r[1]), "total_profit": float(r[2])} for r in rows]

def fetch_backtests_by_runkey(runkey):
    conn = aq.conn
    query = """
        SELECT backtest_name, profit, data
        FROM tblbtrun
        WHERE runkey = %s
        ORDER BY id DESC
    """
    rows = _fetchall(conn, query, (runkey,))

    results = []
    for backtest_name, profit, data_json in rows:
        meta = parse_backtest_name(backtest_name)

        table_html = ""
        if data_json:
            try:
                data_obj = json.loads(data_json)
                df = pd.DataFrame(data_obj)
                # Normalize epoch-ms timestamps (often show as 1767225600000) into ISO dates.
                for col in df.columns:
                    s = df[col]
                    if pd.api.types.is_numeric_dtype(s):
                        s_nonnull = s.dropna()
                        if not s_nonnull.empty:
                            min_v = s_nonnull.min()
                            max_v = s_nonnull.max()
                            if min_v > 0 and max_v >= 1e11:
                                dt = pd.to_datetime(s, unit="ms", errors="coerce")
                                if dt.notna().any():
                                    df[col] = dt.dt.strftime("%Y-%m-%d")
                table_html = df.to_html(index=False)
            except Exception:
                table_html = "<pre>Invalid data</pre>"

        results.append({
            "backtest_name": backtest_name,
            "profit": profit,
            "table": table_html,
            "meta": meta,
        })
    return results

def apply_filters(rows, dfrom=None, dto=None, pr=None, safe=None):
    dfrom_dt = _to_date(dfrom)
    dto_dt = _to_date(dto)
    safe_int = int(safe) if safe not in (None, "",) else None

    out = []
    for r in rows:
        meta = r.get("meta") or {}

        # date filter: compare on meta date_from/date_to (if available)
        if dfrom_dt or dto_dt:
            mf = _to_date(meta.get("date_from"))
            mt = _to_date(meta.get("date_to"))
            # if can't parse meta dates, drop it when date filtering is used
            if not mf or not mt:
                continue

            # keep if range overlaps requested window
            if dfrom_dt and mt < dfrom_dt:
                continue
            if dto_dt and mf > dto_dt:
                continue

        # price range filter
        if pr:
            if meta.get("price_range") != pr:
                continue

        # safe_stk filter
        if safe_int is not None:
            if meta.get("safe_stk") != safe_int:
                continue

        out.append(r)

    return out

def build_filter_options(rows):
    prs = []
    safes = []

    for r in rows:
        meta = r.get("meta") or {}
        if meta.get("price_range"):
            prs.append(meta["price_range"])
        if meta.get("safe_stk") is not None:
            safes.append(meta["safe_stk"])

    prs = sorted(set(prs), key=lambda x: (float(x.split("-")[0]), float(x.split("-")[1])) if "-" in x else (0, 0))
    safes = sorted(set(safes))
    return {"price_ranges": prs, "safe_stks": safes}

# -------- routes --------

@app.route('/')
def index():
    runkeys = fetch_runkeys()
    selected_runkey = runkeys[0]["runkey"] if runkeys else None

    rows_all = fetch_backtests_by_runkey(selected_runkey) if selected_runkey else []
    filter_options = build_filter_options(rows_all)

    # read filters from query string
    filters = {
        "dfrom": request.args.get("dfrom", ""),
        "dto": request.args.get("dto", ""),
        "pr": request.args.get("pr", ""),
        "safe": request.args.get("safe", ""),
    }
    rows = apply_filters(rows_all, **filters)

    return render_template_string(
        HTML,
        runkeys=runkeys,
        selected_runkey=selected_runkey,
        rows=rows,
        total_rows=len(rows_all),
        filters=filters,
        filter_options=filter_options
    )

@app.route('/run/<runkey>')
def show_run(runkey):
    runkeys = fetch_runkeys()

    rows_all = fetch_backtests_by_runkey(runkey)
    filter_options = build_filter_options(rows_all)

    filters = {
        "dfrom": request.args.get("dfrom", ""),
        "dto": request.args.get("dto", ""),
        "pr": request.args.get("pr", ""),
        "safe": request.args.get("safe", ""),
    }
    rows = apply_filters(rows_all, **filters)

    return render_template_string(
        HTML,
        runkeys=runkeys,
        selected_runkey=runkey,
        rows=rows,
        total_rows=len(rows_all),
        filters=filters,
        filter_options=filter_options
    )

if __name__ == '__main__':
    app.run(debug=True)
