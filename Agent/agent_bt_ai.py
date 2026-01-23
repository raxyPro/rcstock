import time
import math
import os
import pandas as pd
import mysql.connector

import agent_config as ac

temp_dir = ac.temp_dir

pd.set_option("display.max_rows", None)
pd.set_option("display.max_columns", None)
pd.set_option("display.width", None)
pd.set_option("display.max_colwidth", None)


# -----------------------------
# MySQL connection from agent_config
# -----------------------------
def get_mysql_conn():
    MYSQL_CONFIG = {
        "host": "localhost",
        "user": "rax",
        "password": "512",
        "database": "stockdata",
        "port": 3306,
    }    
    cfg = MYSQL_CONFIG

    # Support both "clean" and your older "weird key" config style
    host = cfg.get("host") or cfg.get("localhost") or "localhost"
    user = cfg.get("user") or cfg.get("rax") or "rax"
    password = cfg.get("password") or cfg.get("512") or "512"
    database = cfg.get("database") or cfg.get("stockdata") or "stockdata"
    port = int(cfg.get("port") or cfg.get("3306") or 3306)

    return mysql.connector.connect(
        host=host,
        user=user,
        password=password,
        database=database,
        port=port,
        autocommit=False,
    )


class NiftyStraddleBacktest:
    """
    Backtest on MySQL tblfo table (your structure).

    We map MySQL tblfo -> expected columns:
      dt      -> dt
      expdt   -> expdt
      sym     -> sym
      opt     -> typ   (CE/PE)
      stk     -> stk
      opn     -> opn
      cls     -> cls
      cash    -> spot  (default spot_col = "cash")
      lot     -> lot
      notrn   -> trd   (used for ordering; replace if you prefer another)

    IMPORTANT FIX (expiry-day stop):
      We fetch expiries from expdt and DO NOT restrict to dt<=end_date only;
      we fetch expiries where expdt >= start_date so next expiry exists.
    """

    def __init__(
        self,
        start_date: str,
        end_date: str,
        lots: int = 10,
        strike_step: int = 50,
        spot_col: str = "cash",
        entry: str = "buy yesterday open",
        exit: str = "sell today open",
        dir: str = "long",
        exp: str = "w1",
        hedge_strike: int = 0,
        trade_strike: int = 0,
        stk_distance: int = 50,
        stock: str = "NIFTY",
        out_csv: str = "",
        table: str = "tblfo",   # <-- MySQL table
        lookahead_days: int = 45,  # <-- IMPORTANT: prevents expiry-day truncation
    ):
        self.start_date = start_date
        self.end_date = end_date
        self.lots = int(lots)
        self.strike_step = int(strike_step)
        self.spot_col = spot_col
        self.entry = entry
        self.exit = exit
        self.dir = (dir or "long").strip().lower()
        self.exp = (exp or "w1").strip().lower()
        self.hedge_strike = int(hedge_strike or 0)
        self.trade_strike = int(trade_strike or 0)
        self.stk_distance = int(stk_distance or 0)
        self.stock = (stock or "NIFTY").strip().upper()
        self.table = table
        self.out_csv = out_csv
        self.lookahead_days = int(lookahead_days)

        if self.dir not in ("long", "short"):
            raise ValueError("dir must be 'long' or 'short'")
        if self.exp in ("w", "m"):
            self.exp = f"{self.exp}1"
        if len(self.exp) != 2 or self.exp[0] not in ("w", "m") or self.exp[1] not in ("1", "2", "3"):
            raise ValueError("exp must be w1/w2/w3 or m1/m2/m3")
        self.exp_kind = self.exp[0]
        self.exp_n = int(self.exp[1])

        if self.hedge_strike < 0:
            raise ValueError("hedge_strike must be >= 0")
        if self.trade_strike < 0:
            raise ValueError("trade_strike must be >= 0")
        if self.stk_distance <= 0:
            raise ValueError("stk_distance must be > 0")

        self.trade_offset = self.trade_strike * self.stk_distance
        self.hedge_offset = self.hedge_strike * self.stk_distance

        if not self.out_csv:
            def _tok(s: str) -> str:
                return (s or "").strip().lower().replace(" ", "_")
            self.out_csv = (
                f"{self.table}_straddle_{self.start_date}_{self.end_date}"
                f"_{_tok(self.entry)}_{_tok(self.exit)}_{self.dir}_{self.exp}"
                f"_lot{self.lots}_step{self.strike_step}.csv"
            )
        if temp_dir and not os.path.isabs(self.out_csv) and not os.path.dirname(self.out_csv):
            self.out_csv = os.path.join(temp_dir, self.out_csv)

        self.buywhen = self._parse_timing(entry, side="buy")
        self.sellwhen = self._parse_timing(exit, side="sell")

    @staticmethod
    def _parse_timing(text: str, side: str) -> str:
        s = (text or "").strip().lower()
        if s in ("yo", "yc", "to", "tc"):
            return s.upper()
        s = " ".join(s.split())
        if "yesterday" in s and "open" in s:
            return "YO"
        if "yesterday" in s and ("close" in s or "cl" in s):
            return "YC"
        if "today" in s and "open" in s:
            return "TO"
        if "today" in s and ("close" in s or "cl" in s):
            return "TC"
        raise ValueError(
            f"Invalid {side} timing '{text}'. Use: yesterday open/close, today open/close or YO/YC/TO/TC"
        )

    @staticmethod
    def _resolve_when(code: str, side: str):
        c = (code or "").upper().strip()
        if c == "YO":
            return "buy_dt", "opn"
        if c == "YC":
            return "buy_dt", "cls"
        if c == "TO":
            return "sell_dt", "opn"
        if c == "TC":
            return "sell_dt", "cls"
        raise ValueError(f"Invalid {side} timing code '{code}'. Use YO/YC/TO/TC.")

    def _sell_day_mode(self) -> str:
        return "SAME_DAY"

    def run(self):
        t0 = time.time()
        print("Start time:", time.strftime("%Y-%m-%d %H:%M:%S"))

        cnx = None
        try:
            cnx = get_mysql_conn()

            # --- MAIN DATA (dt window, plus lookahead for expiry availability) ---
            qry = f"""
                SELECT
                    dt AS dt,
                    expdt AS expdt,
                    sym AS sym,
                    opt AS typ,
                    stk AS stk,
                    opn AS opn,
                    cls AS cls,
                    {self.spot_col} AS spot,
                    lot AS lot,
                    notrn AS trd
                FROM {self.table}
                WHERE sym = %s
                  AND dt BETWEEN %s AND DATE_ADD(%s, INTERVAL {self.lookahead_days} DAY)
            """
            df = pd.read_sql(qry, cnx, params=(self.stock, self.start_date, self.end_date))

            if df.empty:
                print("No data for given range.")
                return pd.DataFrame(), 0.0

            df["dt"] = pd.to_datetime(df["dt"])
            df["expdt"] = pd.to_datetime(df["expdt"])

            # Trading days ONLY in requested range
            dts = sorted(
                df[(df["dt"] >= pd.to_datetime(self.start_date)) &
                   (df["dt"] <= pd.to_datetime(self.end_date))]["dt"]
                .drop_duplicates()
                .tolist()
            )
            if not dts:
                print("No trading days in range.")
                return pd.DataFrame(), 0.0

            next_day = {dts[i]: dts[i + 1] for i in range(len(dts) - 1)}

            # --- EXPIRY LIST (from expdt, not dt) ---
            # IMPORTANT: We do NOT limit this by dt, only expdt >= start_date, so next expiries exist.
            exp_qry = f"""
                SELECT DISTINCT expdt
                FROM {self.table}
                WHERE sym = %s
                  AND expdt >= %s
                ORDER BY expdt
            """
            exp_df = pd.read_sql(exp_qry, cnx, params=(self.stock, self.start_date))
            exp_df["expdt"] = pd.to_datetime(exp_df["expdt"])
            weekly_exp = sorted(exp_df["expdt"].dropna().drop_duplicates().tolist())

            monthly_exp = (
                exp_df.drop_duplicates("expdt")
                .groupby(exp_df["expdt"].dt.to_period("M"))["expdt"]
                .max()
                .sort_values()
                .tolist()
            )

            # expiry selection (w1/w2/w3 or m1/m2/m3, always "ahead": expdt > dt)
            def _pick_nth_exp(dt, exp_list, n):
                cand = [e for e in exp_list if e > dt]
                return cand[n - 1] if len(cand) >= n else pd.NaT

            exp_list = weekly_exp if self.exp_kind == "w" else monthly_exp
            exp_map = pd.DataFrame({"dt": dts})
            exp_map["expdt"] = exp_map["dt"].apply(lambda d: _pick_nth_exp(d, exp_list, self.exp_n))
            # DO NOT drop rows; keep them and mark note="no_expiry"
            # exp_map = exp_map.dropna()

            # spot per dt: indices from tblyahoo (opn), others from tblcm (opn)
            if self.stock in ("NIFTY", "BANKNIFTY"):
                spot_q = """
                    SELECT dt, opn AS spot
                    FROM tblyahoo
                    WHERE sym = %s
                      AND dt BETWEEN %s AND %s
                """
                spot_df = pd.read_sql(spot_q, cnx, params=(self.stock, self.start_date, self.end_date))
            else:
                spot_q = """
                    SELECT dt, opn AS spot
                    FROM tblcm
                    WHERE sym = %s
                      AND dt BETWEEN %s AND %s
                """
                spot_df = pd.read_sql(spot_q, cnx, params=(self.stock, self.start_date, self.end_date))

            spot_df["dt"] = pd.to_datetime(spot_df["dt"])
            spot_df = (
                spot_df[spot_df["spot"].notna()]
                .sort_values(["dt"], ascending=[True])
                .drop_duplicates(["dt"])[["dt", "spot"]]
            )
            lot_df = (
                df[df["lot"].notna()]
                .sort_values(["dt", "trd"], ascending=[True, False])
                .drop_duplicates(["dt"])[["dt", "lot"]]
            )

            # option snapshot rows
            opt = df[df["typ"].isin(["CE", "PE"])].copy()
            opt = opt.sort_values(["dt", "expdt", "typ", "stk", "trd"],
                                  ascending=[True, True, True, True, False])
            opt = opt.drop_duplicates(["dt", "expdt", "typ", "stk"])

            buy_date_col, buy_price_col = self._resolve_when(self.buywhen, "buy")
            sell_date_col, sell_price_col = self._resolve_when(self.sellwhen, "sell")

            buy_px = opt[["dt", "expdt", "typ", "stk", buy_price_col]].rename(
                columns={"dt": buy_date_col, buy_price_col: "buy_px"}
            )
            sell_px = opt[["dt", "expdt", "typ", "stk", sell_price_col]].rename(
                columns={"dt": sell_date_col, sell_price_col: "sell_px"}
            )

            sell_mode = self._sell_day_mode()

            trades = pd.DataFrame({"buy_dt": dts})
            if sell_mode == "SAME_DAY":
                trades["sell_dt"] = trades["buy_dt"]
            else:
                trades = trades.iloc[:-1].copy()
                trades["sell_dt"] = trades["buy_dt"].map(next_day)

            trades = trades.merge(exp_map.rename(columns={"dt": "buy_dt"}), on="buy_dt", how="left")
            trades = trades.merge(spot_df.rename(columns={"dt": "buy_dt"}), on="buy_dt", how="left")
            trades = trades.merge(lot_df.rename(columns={"dt": "buy_dt"}), on="buy_dt", how="left")

            trades["lot"] = trades["lot"].fillna(75).astype(int)
            trades["qty"] = trades["lot"] * self.lots
            trades["sym"] = self.stock
            trades["atm"] = (trades["spot"] / self.stk_distance).round() * self.stk_distance
            trades["trade_ce_strike"] = trades["atm"] + self.trade_offset
            trades["trade_pe_strike"] = trades["atm"] - self.trade_offset

            if self.hedge_strike > 0:
                trades["hedge_ce_strike"] = trades["trade_ce_strike"] + self.hedge_offset
                trades["hedge_pe_strike"] = trades["trade_pe_strike"] - self.hedge_offset

            def add_leg(tr, typ, strike_col):
                b = buy_px[buy_px["typ"] == typ].copy().rename(columns={"stk": strike_col})
                b = b[[buy_date_col, "expdt", strike_col, "buy_px"]]
                tr = tr.merge(b, on=[buy_date_col, "expdt", strike_col], how="left").rename(
                    columns={"buy_px": f"{typ.lower()}_buy"}
                )

                s = sell_px[sell_px["typ"] == typ].copy().rename(columns={"stk": strike_col})
                s = s[[sell_date_col, "expdt", strike_col, "sell_px"]]
                tr = tr.merge(s, on=[sell_date_col, "expdt", strike_col], how="left").rename(
                    columns={"sell_px": f"{typ.lower()}_sell"}
                )
                return tr

            trades = add_leg(trades, "CE", "trade_ce_strike")
            trades = add_leg(trades, "PE", "trade_pe_strike")

            if self.hedge_strike > 0:
                def add_hedge_leg(tr, typ, strike_col):
                    b = buy_px[buy_px["typ"] == typ].copy()
                    b["strike_key"] = b["stk"]
                    b = b[[buy_date_col, "expdt", "strike_key", "buy_px"]]

                    tr["strike_key"] = tr[strike_col]
                    tr = tr.merge(b, on=[buy_date_col, "expdt", "strike_key"], how="left").rename(
                        columns={"buy_px": f"h_{typ.lower()}_buy"}
                    )

                    s = sell_px[sell_px["typ"] == typ].copy()
                    s["strike_key"] = s["stk"]
                    s = s[[sell_date_col, "expdt", "strike_key", "sell_px"]]

                    tr = tr.merge(s, on=[sell_date_col, "expdt", "strike_key"], how="left").rename(
                        columns={"sell_px": f"h_{typ.lower()}_sell"}
                    )

                    tr = tr.drop(columns=["strike_key"], errors="ignore")
                    return tr

                trades = add_hedge_leg(trades, "CE", "hedge_ce_strike")
                trades = add_hedge_leg(trades, "PE", "hedge_pe_strike")

            if self.dir == "long":
                trades["ce_pl"] = (trades["ce_sell"] - trades["ce_buy"]) * trades["qty"]
                trades["pe_pl"] = (trades["pe_sell"] - trades["pe_buy"]) * trades["qty"]
            else:
                trades["ce_pl"] = (trades["ce_buy"] - trades["ce_sell"]) * trades["qty"]
                trades["pe_pl"] = (trades["pe_buy"] - trades["pe_sell"]) * trades["qty"]

            trades["total_pl"] = trades[["ce_pl", "pe_pl"]].sum(axis=1, skipna=True)

            if self.hedge_strike > 0:
                if self.dir == "long":
                    trades["h_ce_pl"] = (trades["h_ce_buy"] - trades["h_ce_sell"]) * trades["qty"]
                    trades["h_pe_pl"] = (trades["h_pe_buy"] - trades["h_pe_sell"]) * trades["qty"]
                else:
                    trades["h_ce_pl"] = (trades["h_ce_sell"] - trades["h_ce_buy"]) * trades["qty"]
                    trades["h_pe_pl"] = (trades["h_pe_sell"] - trades["h_pe_buy"]) * trades["qty"]
                trades["total_pl"] = trades[["total_pl", "h_ce_pl", "h_pe_pl"]].sum(axis=1, skipna=True)

            trades["cum_pl"] = trades["total_pl"].fillna(0).cumsum()

            # brokerage: INR 10 per lot per side (buy/sell) per leg
            leg_count = 2 + (2 if self.hedge_strike > 0 else 0)
            trades["brokerate"] = 10 * 2 * leg_count * self.lots
            trades["total_pl"] = trades["total_pl"] - trades["brokerate"]
            trades["cum_pl"] = trades["total_pl"].fillna(0).cumsum()

            # max risk per leg
            if self.dir == "long":
                trades["max_ce_risk"] = trades["ce_buy"] * trades["qty"]
                trades["max_pe_risk"] = trades["pe_buy"] * trades["qty"]
            else:
                if self.hedge_strike > 0:
                    trades["max_ce_risk"] = (
                        (trades["hedge_ce_strike"] - trades["trade_ce_strike"])
                        - (trades["ce_sell"] - trades["h_ce_buy"])
                    ) * trades["qty"]
                    trades["max_pe_risk"] = (
                        (trades["trade_pe_strike"] - trades["hedge_pe_strike"])
                        - (trades["pe_sell"] - trades["h_pe_buy"])
                    ) * trades["qty"]
                else:
                    trades["max_ce_risk"] = math.inf
                    trades["max_pe_risk"] = math.inf

            def mk_note(r):
                notes = []
                if pd.isna(r["expdt"]): notes.append("no_expiry")
                if pd.isna(r["spot"]): notes.append("no_spot")
                if pd.isna(r.get("ce_buy")) or pd.isna(r.get("ce_sell")): notes.append("ce_missing")
                if pd.isna(r.get("pe_buy")) or pd.isna(r.get("pe_sell")): notes.append("pe_missing")
                if self.hedge_strike > 0:
                    if pd.isna(r.get("h_ce_buy")) or pd.isna(r.get("h_ce_sell")): notes.append("h_ce_missing")
                    if pd.isna(r.get("h_pe_buy")) or pd.isna(r.get("h_pe_sell")): notes.append("h_pe_missing")
                return ";".join(notes)

            trades["note"] = trades.apply(mk_note, axis=1)

            out = trades.copy()
            out["buy_dt"] = out["buy_dt"].dt.strftime("%Y-%m-%d")
            out["sell_dt"] = out["sell_dt"].dt.strftime("%Y-%m-%d")
            out["expdt"] = out["expdt"].dt.strftime("%Y-%m-%d")

            base_cols = [
                "sym", "buy_dt", "sell_dt", "expdt", "spot", "atm",
                "trade_ce_strike", "trade_pe_strike", "lot", "qty",
                "ce_buy", "ce_sell", "ce_pl",
                "pe_buy", "pe_sell", "pe_pl",
            ]
            hedge_cols = [
                "hedge_ce_strike", "h_ce_buy", "h_ce_sell", "h_ce_pl",
                "hedge_pe_strike", "h_pe_buy", "h_pe_sell", "h_pe_pl",
            ]
            wanted = base_cols + (hedge_cols if self.hedge_strike > 0 else []) + [
                "brokerate", "total_pl", "cum_pl", "note", "max_ce_risk", "max_pe_risk"
            ]
            wanted = [c for c in wanted if c in out.columns]
            out = out[wanted]

            out = out.rename(columns={
                "buy_dt": "bd",
                "sell_dt": "sd",
                "expdt": "ex",
                "spot": "sp",
                "trade_ce_strike": "tce",
                "trade_pe_strike": "tpe",
                "ce_buy": "ce_b",
                "ce_sell": "ce_s",
                "ce_pl": "ce_p",
                "pe_buy": "pe_b",
                "pe_sell": "pe_s",
                "pe_pl": "pe_p",
                "hedge_ce_strike": "hce",
                "hedge_pe_strike": "hpe",
                "h_ce_buy": "hce_b",
                "h_ce_sell": "hce_s",
                "h_ce_pl": "hce_p",
                "h_pe_buy": "hpe_b",
                "h_pe_sell": "hpe_s",
                "h_pe_pl": "hpe_p",
                "brokerate": "br",
                "total_pl": "pl",
                "cum_pl": "cpl",
                "note": "nt",
                "max_ce_risk": "mcr",
                "max_pe_risk": "mpr",
            })

            try:
                out.to_csv(self.out_csv, index=False)
            except Exception:
                pass

            total_pl = out["pl"].sum(skipna=True)
            return out, float(total_pl)

        finally:
            if cnx is not None:
                try:
                    cnx.close()
                except Exception:
                    pass
            t1 = time.time()
            print("End time  :", time.strftime("%Y-%m-%d %H:%M:%S"))
            print("Elapsed(s):", round(t1 - t0, 3))


if __name__ == "__main__":
    bt = NiftyStraddleBacktest(
        start_date="2026-01-01",
        end_date="2026-01-20",
        lots=10,
        dir="short",
        entry="today open",
        exit="today close",
        exp="w",
        hedge_strike=0,
        trade_strike=4,
        stk_distance=50,
        stock="NIFTY",
        table="tblfo",          # <-- MySQL table
        spot_col="cash",        # <-- underlying in tblfo
        lookahead_days=45,      # <-- prevents expiry-day truncation
    )
    full_df, total_pl = bt.run()
    print(full_df)
    print(total_pl)
