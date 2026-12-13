"""runprg.py - Batch Runner to execute chartpat.py, dailypat.py, genchart.py (or other symbol analyzers)
across a stock universe and consolidate all outputs into a single CSV file and consolidated PDF.

Usage:
    python runprg.py chartpat.py
    python runprg.py chartpat.py --universe FNO
    python runprg.py dailypat.py --universe NIFTY50 --from 2026-11-17 --to 2026-11-23 --only-triggered
    python runprg.py genchart.py --universe NIFTY50 --period D --from 2024-01-01
    python runprg.py genchart.py --universe NIFTY50 --period W --from 2020-01-01
    python runprg.py genchart.py --universe NFO --period D --from 2022-01-01
"""

import argparse
import datetime as dt
import importlib.util
import inspect
import os
import sys
import warnings
import mysql.connector
import pandas as pd

try:
    from PIL import Image
except ImportError:
    Image = None

warnings.filterwarnings("ignore", message=".*pandas only supports SQLAlchemy connectable.*")

# ==============================================================================
# 1. DEFINE YOUR DEFAULT UNIVERSE OF STOCKS HERE
# ==============================================================================
CUSTOM_UNIVERSE = [
    # --- Key Benchmark & Sectoral Indices (rcstock.security symbol format) ---
    "NIFTY 50",
    "NIFTY BANK",
    "NIFTY FIN SERVICE",
    "NIFTY IT",
    "NIFTY AUTO",
    "NIFTY PHARMA",
    "NIFTY FMCG",
    "NIFTY METAL",
    "NIFTY ENERGY",
    "NIFTY REALTY",
    "NIFTY PSU BANK",
    "NIFTY PVT BANK",
    "NIFTY INFRA",
    "NIFTY MEDIA",
    "NIFTY HEALTHCARE",
    "NIFTY OIL AND GAS",
    "NIFTY CONSUMER DURABLES",

    # --- Nifty 50 Constituent Stocks (NSE Symbols) ---
    "ADANIENT", "ADANIPORTS", "APOLLOHOSP", "ASIANPAINT", "AXISBANK",
    "BAJAJ-AUTO", "BAJFINANCE", "BAJAJFINSV", "BEL", "BHARTIARTL",
    "CIPLA", "COALINDIA", "DRREDDY", "EICHERMOT", "ETERNAL",
    "GRASIM", "HCLTECH", "HDFCBANK", "HDFCLIFE", "HEROMOTOCO",
    "HINDALCO", "HINDUNILVR", "ICICIBANK", "INDUSINDBK", "INFY",
    "ITC", "JIOFIN", "JSWSTEEL", "KOTAKBANK", "LT",
    "M&M", "MARUTI", "NESTLEIND", "NTPC", "ONGC",
    "POWERGRID", "RELIANCE", "SBILIFE", "SHRIRAMFIN", "SBIN",
    "SUNPHARMA", "TCS", "TATACONSUM", "TATAMOTORS", "TATASTEEL",
    "TECHM", "TITAN", "TRENT", "ULTRACEMCO", "WIPRO"
]

# --- REPLACE lines 68-75 in runprg.py ---
from dotenv import find_dotenv, load_dotenv

LOCAL_ENV = find_dotenv(usecwd=True) or os.path.join(os.path.dirname(os.path.abspath(__file__)), ".env")
load_dotenv(LOCAL_ENV, override=True)

BASE_DIR = os.getenv("BASE_DIR", r"C:\Users\Hp\Dropbox\AppDev\rcstock").strip()
GEMINI_DIR = os.path.join(BASE_DIR, "gemini")
MARKET_ENV = os.getenv("MARKET_ENV", os.path.join(BASE_DIR, "market", ".env")).strip()
TRADE_ENV = os.getenv("TRADE_ENV", os.path.join(BASE_DIR, "trade", ".env")).strip()
WEB_ENV = os.getenv("WEB_ENV", os.path.join(BASE_DIR, "web", ".env")).strip()
DATA_DIR = os.getenv("DATA_DIR", r"C:\Users\Hp\ramsc-od\OneDrive\Data").strip()
OUTPUT_DIR = os.path.join(DATA_DIR, "output", "batch")


# ==============================================================================
# 2. DATABASE & UNIVERSE RESOLVER
# ==============================================================================
def load_env(filepath: str) -> dict:
    cfg = {}
    if not os.path.exists(filepath):
        return cfg
    with open(filepath, "r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            k, v = line.split("=", 1)
            cfg[k.strip()] = v.strip().strip('"').strip("'")
    return cfg


# --- REPLACE get_rcstock_conn() and get_stockdata_conn() in runprg.py ---
def get_rcstock_conn():
    env = load_env(MARKET_ENV)
    return mysql.connector.connect(
        host=os.getenv("DB_HOST") or env.get("DB_HOST", "localhost"),
        port=int(os.getenv("DB_PORT") or env.get("DB_PORT", 3306)),
        user=os.getenv("DB_USER") or env.get("DB_USER"),
        password=os.getenv("DB_PASS") or env.get("DB_PASS"),
        database=os.getenv("DB_NAME") or env.get("DB_NAME", "rcstock"),
        use_pure=True,
    )


def get_stockdata_conn():
    env = load_env(TRADE_ENV) or load_env(WEB_ENV)
    host = os.getenv("FO_DB_HOST") or env.get("FO_DB_HOST") or os.getenv("DB_HOST") or env.get("DB_HOST")
    user = os.getenv("FO_DB_USER") or env.get("FO_DB_USER") or os.getenv("DB_USER") or env.get("DB_USER")
    if not host or not user:
        return None
    return mysql.connector.connect(
        host=host,
        port=int(os.getenv("FO_DB_PORT") or env.get("FO_DB_PORT") or os.getenv("DB_PORT") or env.get("DB_PORT", 3306)),
        user=user,
        password=os.getenv("FO_DB_PASS") or env.get("FO_DB_PASS") or os.getenv("DB_PASS") or env.get("DB_PASS"),
        database=os.getenv("FO_DB_NAME") or env.get("FO_DB_NAME", "stockdata"),
        use_pure=True,
    )

def resolve_universe(cn_rc, universe_code: str) -> list[str]:
    u = universe_code.strip().upper()
    if u == "CUSTOM":
        return [s.strip().upper() for s in CUSTOM_UNIVERSE if s.strip()]

    if u == "ALL":
        df = pd.read_sql("SELECT DISTINCT symbol FROM v_universe WHERE sec_type = 'EQ' ORDER BY symbol", cn_rc)
        return df["symbol"].tolist()

    if u == "FNO":
        cn_fo = get_stockdata_conn()
        if cn_fo is None:
            raise RuntimeError("Cannot load FNO universe: trade/.env or web/.env missing.")
        try:
            fo_df = pd.read_sql(
                "SELECT DISTINCT sym FROM tblfo WHERE dt = (SELECT MAX(dt) FROM tblfo) AND opt = 'XX'",
                cn_fo,
            )
            syms = fo_df["sym"].dropna().unique().tolist()
            placeholders = ",".join(["%s"] * len(syms))
            df = pd.read_sql(
                f"SELECT DISTINCT symbol FROM security WHERE sec_type = 'EQ' AND active = 1 AND symbol IN ({placeholders}) ORDER BY symbol",
                cn_rc,
                params=syms,
            )
            return df["symbol"].tolist()
        finally:
            cn_fo.close()

    # Index code in index_master (matches both 'NIFTY50' and 'NIFTY 50', 'NIFTYIT' and 'NIFTY IT', etc.)
    u_norm = u.replace(" ", "").replace("-", "")
    sql = """
        SELECT DISTINCT s.symbol
        FROM security s
        JOIN index_membership im ON im.security_id = s.security_id
        JOIN index_master idx ON idx.index_id = im.index_id
        WHERE (UPPER(idx.code) = %s OR REPLACE(REPLACE(UPPER(idx.code), ' ', ''), '-', '') = %s)
          AND im.valid_to IS NULL
          AND s.active = 1
        ORDER BY s.symbol
    """
    df = pd.read_sql(sql, cn_rc, params=[u, u_norm])
    if not df.empty:
        return df["symbol"].tolist()

    # Show available index codes in the error message if still not found
    avail = pd.read_sql("SELECT code FROM index_master ORDER BY code", cn_rc)["code"].tolist()
    raise ValueError(
        f"Unknown or empty universe '{universe_code}'. Use CUSTOM, FNO, ALL, or one of: {avail}"
    )


# ==============================================================================
# 3. DYNAMIC SCRIPT LOADER & BATCH EXECUTOR
# ==============================================================================
def load_program_module(script_name: str):
    if not script_name.endswith(".py"):
        script_name = f"{script_name}.py"
    script_path = script_name if os.path.isabs(script_name) else os.path.join(GEMINI_DIR, script_name)
    if not os.path.exists(script_path):
        raise FileNotFoundError(f"Program not found: {script_path}")

    mod_name = os.path.splitext(os.path.basename(script_path))[0]
    spec = importlib.util.spec_from_file_location(mod_name, script_path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)

    if not hasattr(module, "analyze_symbol"):
        raise AttributeError(f"{script_name} must define analyze_symbol(cn, symbol, ...)")
    return module, mod_name


def invoke_analyzer(module, cn_rc, sym: str, args) -> list[dict]:
    """Passes only supported keyword arguments to module.analyze_symbol based on its signature."""
    sig = inspect.signature(module.analyze_symbol)
    candidate_kwargs = {
        "as_of_date": args.date,
        "from_date": args.from_date,
        "to_date": args.to_date,
        "period": args.period,
        "include_partial": args.include_partial,
    }
    supported_kwargs = {
        k: v for k, v in candidate_kwargs.items()
        if k in sig.parameters and v is not None
    }
    if "include_partial" in sig.parameters:
        supported_kwargs["include_partial"] = args.include_partial

    rows = module.analyze_symbol(cn_rc, sym, **supported_kwargs)

    # Normalize Triggered_Count for pattern scanners like dailypat.py that return 'Pattern'
    for r in rows:
        if "Triggered_Count" not in r and "Pattern" in r:
            r["Triggered_Count"] = 0 if str(r.get("Pattern", "None")) == "None" else 1
    return rows


# ==============================================================================
# 4. CHART PDF CONSOLIDATOR
# ==============================================================================
def consolidate_charts_to_pdf(
    df: pd.DataFrame,
    out_pdf_path: str,
    charts_per_pdf: int | None = None,
) -> list[tuple[str, int]]:
    """Collects generated chart images from df and merges them into one or more PDFs."""
    chart_col = next(
        (c for c in ["Chart_File", "Chart_Path", "Image_Path", "Chart"] if c in df.columns),
        None,
    )
    if not chart_col:
        return []

    raw_paths = df[chart_col].dropna().astype(str).tolist()
    seen = set()
    valid_paths = []

    for raw in raw_paths:
        p = raw.strip()
        if not p or p.lower() in ("none", "nan", "null"):
            continue

        candidates = [
            p,
            os.path.join(OUTPUT_DIR, p),
            os.path.join(DATA_DIR, "output", "charts", p),
            os.path.join(DATA_DIR, "output", p),
            os.path.join(DATA_DIR, p),
            os.path.join(BASE_DIR, p),
        ]
        resolved = next((os.path.abspath(c) for c in candidates if os.path.isfile(c)), None)

        if resolved and resolved not in seen:
            seen.add(resolved)
            valid_paths.append(resolved)

    if not valid_paths:
        return []

    if Image is None:
        print("Warning: Pillow (PIL) is not installed; skipping PDF consolidation. Run `pip install pillow`.")
        return []

    chunk_size = charts_per_pdf if (charts_per_pdf and charts_per_pdf > 0) else len(valid_paths)
    chunks = [valid_paths[i : i + chunk_size] for i in range(0, len(valid_paths), chunk_size)]

    base_root, ext = os.path.splitext(out_pdf_path)
    results = []

    for idx, chunk in enumerate(chunks, start=1):
        target_pdf = out_pdf_path if len(chunks) == 1 else f"{base_root}_part{idx}{ext}"
        pages = []
        try:
            for img_path in chunk:
                with Image.open(img_path) as im:
                    if im.mode in ("RGBA", "LA") or (im.mode == "P" and "transparency" in im.info):
                        rgba = im.convert("RGBA")
                        bg = Image.new("RGB", rgba.size, (255, 255, 255))
                        bg.paste(rgba, mask=rgba.split()[3])
                        pages.append(bg)
                    elif im.mode != "RGB":
                        pages.append(im.convert("RGB"))
                    else:
                        pages.append(im.copy())

            if pages:
                pages[0].save(
                    target_pdf,
                    "PDF",
                    resolution=150.0,
                    save_all=True,
                    append_images=pages[1:],
                )
                results.append((target_pdf, len(pages)))
        finally:
            for page in pages:
                page.close()

    return results

# ==============================================================================
# 5. MAIN ENTRYPOINT
# ==============================================================================
def main():
    parser = argparse.ArgumentParser(
        description="Batch runner for symbol analysis & chart programs (chartpat.py, dailypat.py, genchart.py)."
    )
    parser.add_argument("program", type=str, help="Script to run (e.g., chartpat.py, dailypat.py, genchart.py)")
    parser.add_argument("--universe", type=str, default="CUSTOM",
                        help="Universe to scan: CUSTOM (default), FNO, ALL, NIFTY50, NIFTY500, etc.")
    parser.add_argument("--date", type=str, default=None, help="Single as-of date YYYY-MM-DD (optional)")
    parser.add_argument("--from", dest="from_date", type=str, default=None, help="Range start date YYYY-MM-DD")
    parser.add_argument("--to", dest="to_date", type=str, default=None, help="Range end date YYYY-MM-DD")
    parser.add_argument("--period", type=str, default=None, help="Timeframe override for genchart.py: D, W, or M")
    parser.add_argument("--include-partial", action="store_true", help="Include running partial week/month bar")
    parser.add_argument("--only-triggered", action="store_true", help="Filter output CSV/PDF to rows with >= 1 signal")
    parser.add_argument("--no-pdf", action="store_true", help="Skip consolidating generated chart images into a PDF")
    parser.add_argument("--ncpdf", type=int, default=None, help="Max charts per PDF (splits into multiple PDFs if exceeded)")
    args = parser.parse_args()

    module, prog_name = load_program_module(args.program)
    cn_rc = get_rcstock_conn()

    all_records = []
    errors = []
    try:
        symbols = resolve_universe(cn_rc, args.universe)
        range_info = f" | Range: {args.from_date} -> {args.to_date}" if args.from_date else ""
        period_info = f" | Period: {args.period.upper()}" if args.period else ""
        print(f"Running {prog_name}.py across {len(symbols)} symbols (Universe: {args.universe}{period_info}{range_info})...")

        for sym in symbols:
            try:
                rows = invoke_analyzer(module, cn_rc, sym, args)
                all_records.extend(rows)
            except Exception as exc:
                errors.append((sym, str(exc)))
    finally:
        cn_rc.close()

    if not all_records:
        print("No records generated.")
        return

    out_df = pd.DataFrame(all_records)
    if args.only_triggered and "Triggered_Count" in out_df.columns:
        out_df = out_df[out_df["Triggered_Count"] > 0].copy()

    sort_cols = [c for c in ["Triggered_Count", "Trigger_Date", "Symbol", "Timeframe"] if c in out_df.columns]
    if sort_cols:
        ascending = [False if c in ("Triggered_Count", "Trigger_Date") else True for c in sort_cols]
        out_df = out_df.sort_values(by=sort_cols, ascending=ascending)

    os.makedirs(OUTPUT_DIR, exist_ok=True)
    if args.from_date:
        end_lbl = args.to_date if args.to_date else dt.date.today().isoformat()
        stamp = f"{args.from_date}_to_{end_lbl}"
    else:
        stamp = args.date if args.date else dt.date.today().isoformat()

    base_out_name = f"{prog_name}_{args.universe.lower()}_{stamp}"
    out_csv = os.path.join(OUTPUT_DIR, f"{base_out_name}.csv")
    out_df.to_csv(out_csv, index=False)

    pdf_results = []
    if not args.no_pdf:
        out_pdf = os.path.join(OUTPUT_DIR, f"{base_out_name}.pdf")
        pdf_results = consolidate_charts_to_pdf(out_df, out_pdf, charts_per_pdf=args.ncpdf)

    print(f"\nCompleted: {len(all_records)} rows across {len(symbols) - len(errors)} symbols.")
    if errors:
        print(f"Skipped/Warnings ({len(errors)}): {errors[:5]}")

    triggered = out_df[out_df["Triggered_Count"] > 0] if "Triggered_Count" in out_df.columns else out_df
    header_lbl = "GENERATED CHARTS" if prog_name == "genchart" else "ACTIVE SIGNALS"
    print(f"\n=== {header_lbl} ({len(triggered)} hits) ===")
    if not triggered.empty:
        preferred_cols = [
            "Symbol", "Timeframe", "Bar_Date", "Trigger_Date", "Pattern", "Bias",
            "Close", "Neckline_Trigger", "Target", "Stop_Loss", "Vol_Ratio",
            "SMA20", "SMA50", "Chart_File", "Summary"
        ]
        show_cols = [c for c in preferred_cols if c in triggered.columns]
        print(triggered[show_cols].head(40).to_string(index=False))

    print(f"\nConsolidated CSV saved to: {out_csv}")
    for pdf_path, page_count in pdf_results:
        print(f"Consolidated PDF saved to: {pdf_path} ({page_count} charts)")

if __name__ == "__main__":
    main()