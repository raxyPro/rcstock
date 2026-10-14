from __future__ import annotations

# --- bootstrap: Agent root on sys.path, .env loaded, rcstock/libs importable ---
import os as _os, sys as _sys
_sys.path.insert(0, _os.path.abspath(_os.path.join(_os.path.dirname(__file__), "..")))
import agent_env  # noqa: E402
# -------------------------------------------------------------------------------

import html
import json
from datetime import datetime
from typing import Any, Dict

import pandas as pd


def nifty_json_file_to_html(
    in_path: str = "nifty_perf.json",
    out_path: str = "nifty_perf.html",
    title: str = "NIFTY FO Daily Report",
) -> str:
    """
    Reads `in_path` (JSON) from the same directory, converts it into a user-friendly HTML report,
    writes to `out_path`, and returns out_path.

    Usage:
        nifty_json_file_to_html()  # reads nifty_perf.json -> writes nifty_perf.html
        nifty_json_file_to_html("nifty_day.json", "nifty_day.html")
    """
    with open(in_path, "r", encoding="utf-8") as f:
        payload: Dict[str, Any] = json.load(f)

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

    oi_html = oi_df.to_html(index=False, escape=True) if not oi_df.empty else "<p class='muted'>No OI rows.</p>"

    # ---------- PERFORMERS (TIDY -> PIVOT) ----------
    perf_df = pd.DataFrame(payload.get("performers") or [])
    perf_html = "<p class='muted'>No PL performers.</p>"

    if not perf_df.empty:
        for c in ["expiry", "side", "bucket", "opt", "rank"]:
            if c in perf_df.columns:
                perf_df[c] = perf_df[c].astype(str)

        def _fmt_num(x: Any) -> str:
            try:
                if x is None or (isinstance(x, float) and pd.isna(x)):
                    return ""
                fx = float(x)
                return str(int(fx)) if fx.is_integer() else f"{fx:.2f}"
            except Exception:
                return str(x)

        def _fmt_pl(x: Any) -> str:
            try:
                if x is None or (isinstance(x, float) and pd.isna(x)):
                    return ""
                fx = float(x)
                return f"{fx:+,.2f}".rstrip("0").rstrip(".")
            except Exception:
                return str(x)

        perf_df["cell"] = (
            perf_df.get("stk").map(_fmt_num).fillna("")
            + perf_df.get("opt").fillna("")
            + " ("
            + perf_df.get("pl").map(_fmt_pl).fillna("")
            + ")"
        )

        perf_df["col_name"] = perf_df.apply(
            lambda r: (
                ("Top 3 OTM " if str(r.get("bucket", "")).upper() == "TOP" else "Bottom 3 OTM ")
                + str(r.get("side", "")).upper()
            ),
            axis=1,
        )

        # If rank missing or non-numeric, make a safe numeric rank for sorting
        if "rank" not in perf_df.columns:
            perf_df["rank_num"] = 999
        else:
            perf_df["rank_num"] = pd.to_numeric(perf_df["rank"], errors="coerce").fillna(999).astype(int)

        grouped = (
            perf_df.sort_values(["expiry", "col_name", "rank_num"])
            .groupby(["expiry", "col_name"])["cell"]
            .apply(lambda s: "<br>".join([html.escape(x) for x in s.tolist()]))
            .reset_index()
        )

        pivot = grouped.pivot(index="expiry", columns="col_name", values="cell").reset_index()
        pivot = pivot.rename(columns={"expiry": "Expiry"})

        want_cols = ["Expiry", "Top 3 OTM CE", "Bottom 3 OTM CE", "Top 3 OTM PE", "Bottom 3 OTM PE"]
        for c in want_cols:
            if c not in pivot.columns:
                pivot[c] = ""
        pivot = pivot[want_cols]

        perf_html = pivot.to_html(index=False, escape=False)

    # ---------- DEBUG ----------
    dbg = payload.get("debug") or {}
    dbg_pre = html.escape(json.dumps(dbg, indent=2, ensure_ascii=False))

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
      Source: {html.escape(in_path)} | Generated on {html.escape(datetime.now().strftime("%Y-%m-%d %H:%M:%S"))}
    </div>
  </div>
</body>
</html>
"""

    with open(out_path, "w", encoding="utf-8") as f:
        f.write(html_doc)

    return out_path



if __name__ == "__main__":
    nifty_json_file_to_html()