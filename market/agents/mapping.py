"""Map our securities to the provider's instrument ids (security_map).

EQ stocks: matched on the symbol at their own exchange (NSE, or BSE for BSE-only stocks).
Indices : matched on the `<provider>_symbol` column of universe/indices.csv, else by normalised name.
Unmatched items are reported so you can fix indices.csv / symbols.
"""
import difflib
import logging
import re

import pandas as pd

import settings
from db import conn as db

log = logging.getLogger("mapping")


def _norm(s):
    s = str(s).upper().replace("&", "AND")
    return re.sub(r"[^A-Z0-9]", "", s)


def sync_mapping(provider):
    pid = db.provider_id(provider.code, provider.name, provider.adjusts_corp_actions)
    secs = db.query_df("""SELECT u.security_id, u.symbol, u.sec_type, u.name, s.series, s.exchange
                           FROM v_universe u JOIN security s USING(security_id)""")
    exchanges = ["NSE"] + (["BSE"] if (secs.exchange == "BSE").any() else [])
    inst = provider.list_instruments(exchanges)
    log.info("%s instruments: %d EQ, %d indices", provider.code,
             (inst.sec_type == "EQ").sum(), (inst.sec_type == "INDEX").sum())

    dump = settings.BASE_DIR / "data" / f"instruments_{provider.code}.csv"
    inst.to_csv(dump, index=False)      # for checking names; refreshed on every map
    eq = inst[inst.sec_type == "EQ"]
    eq_by_ex = {ex: g.drop_duplicates("symbol").set_index("symbol", drop=False)
                for ex, g in eq.groupby("provider_exchange")}
    empty = eq.iloc[0:0].set_index("symbol", drop=False)
    ix = inst[inst.sec_type == "INDEX"].copy()
    ix_by_sym = ix[ix.provider_exchange == "NSE"].drop_duplicates("provider_symbol").set_index("provider_symbol", drop=False)
    ix["k1"], ix["k2"] = ix.provider_symbol.map(_norm), ix.name.map(_norm)

    idx_cfg = pd.read_csv(settings.INDICES_FILE, dtype=str).fillna("")
    col = f"{provider.code}_symbol"
    cfg_sym = {str(r["name"]).strip().upper(): (str(r.get(col, "")).strip(), r["name"])
               for r in idx_cfg.to_dict("records")}

    rows, missing, no_price = [], [], []
    for s in secs.itertuples(index=False):
        hit = None
        if s.sec_type == "EQ":
            eq_by_sym = eq_by_ex.get(s.exchange or "NSE", empty)
            if s.symbol in eq_by_sym.index:
                hit = eq_by_sym.loc[s.symbol]
            else:   # non-EQ series are listed as SYMBOL-SERIES (REIT -RR, InvIT -IV, BE ...)
                pref = eq_by_sym[eq_by_sym.provider_symbol.str.startswith(s.symbol + "-")]
                if len(pref):
                    exact = pref[pref.provider_symbol == f"{s.symbol}-{s.series}"]
                    hit = (exact if len(exact) else pref).iloc[0]
        else:
            want, iname = cfg_sym.get(s.symbol, ("", s.name))
            if want == "-":          # marked in indices.csv: no index price at this provider
                no_price.append(s.symbol)
                continue
            ex_ix = ix[ix.provider_exchange == (s.exchange or "NSE")]
            exact = ex_ix[ex_ix.provider_symbol == s.symbol]
            if want and want in ix_by_sym.index:
                hit = ix_by_sym.loc[want]
            elif len(exact):         # price-only indices are stored under their Kite symbol
                hit = exact.iloc[0]
            else:
                for key in {_norm(s.symbol), _norm(iname or ""), _norm("NIFTY " + str(iname or "").replace("Nifty", ""))}:
                    m = ex_ix[(ex_ix.k1 == key) | (ex_ix.k2 == key)]
                    if len(m):
                        hit = m.iloc[0]
                        break
        if hit is None:
            missing.append(f"{s.sec_type}:{s.symbol}" if s.exchange != "BSE" else f"BSE:{s.symbol}")
            continue
        rows.append((int(s.security_id), pid, str(hit.provider_token), str(hit.provider_symbol),
                     str(hit.provider_exchange)))

    seen, uniq = set(), []
    for r in rows:                       # one provider token -> one security
        if r[2] in seen:
            missing.append(f"DUPLICATE-TOKEN:{r[3]}")
            continue
        seen.add(r[2])
        uniq.append(r)
    rows = uniq
    with db.cursor() as cur:
        db.upsert(cur, "security_map",
                  ["security_id", "provider_id", "provider_token", "provider_symbol", "provider_exchange"],
                  rows, update_cols=["provider_token", "provider_symbol", "provider_exchange"])
    log.info("mapped %d securities to %s; %d not found; %d indices have no price at %s (marked -)",
             len(rows), provider.code, len(missing), len(no_price), provider.code)
    names = ix.provider_symbol.tolist()
    for m in [x for x in missing if x.startswith("INDEX:")]:
        sug = difflib.get_close_matches(m[6:], names, n=3, cutoff=0.5)
        log.info("  %-45s Kite candidates: %s", m[6:], ", ".join(sug) or "none - probably not on Kite")
    if missing:
        log.warning("not found at %s (fix symbol / %s in indices.csv): %s", provider.code, col,
                    ", ".join(missing[:40]) + (" ..." if len(missing) > 40 else ""))
    return len(rows), missing
