# --- bootstrap: Agent root on sys.path, .env loaded, rcstock/libs importable ---
import os as _os, sys as _sys
_sys.path.insert(0, _os.path.abspath(_os.path.join(_os.path.dirname(__file__), "..")))
import agent_env  # noqa: E402
# -------------------------------------------------------------------------------
# agent_bt_sip.py

import argparse
from dataclasses import dataclass
from typing import Tuple

import pandas as pd

import srv_mysql as asql


@dataclass
class SIPResult:
    trades: pd.DataFrame
    summary: pd.DataFrame
    portfolio_value: float
    total_invested: float
    total_shares: float
    cash_balance: float
    last_price: float
    last_date: pd.Timestamp


def get_price_data(sym: str, start_date: str, end_date: str) -> pd.DataFrame:
    """
    Fetch daily stock data from tblyahoo for the given symbol and date range.
    """
    eng = asql.getEngine()

    sql = """
        SELECT
            sym,
            dt,
            opn,
            hgh,
            low,
            cls,
            vol
        FROM tblyahoo
        WHERE sym = %(sym)s
          AND dt BETWEEN %(start_date)s AND %(end_date)s
        ORDER BY dt
    """

    df = pd.read_sql(
        sql,
        eng,
        params={
            "sym": sym,
            "start_date": start_date,
            "end_date": end_date,
        },
    )

    if df.empty:
        raise ValueError(
            f"No data found in tblyahoo for sym={sym}, "
            f"between {start_date} and {end_date}"
        )

    df["dt"] = pd.to_datetime(df["dt"])
    df = df.sort_values("dt").reset_index(drop=True)
    return df


def get_first_trading_day_each_month(df: pd.DataFrame) -> pd.DataFrame:
    """
    From daily data, keep only the first available trading day of each month.
    """
    xdf = df.copy()
    xdf["year_month"] = xdf["dt"].dt.to_period("M")

    monthly_first = (
        xdf.groupby("year_month", as_index=False)
        .agg(first_dt=("dt", "min"))
    )

    out = xdf.merge(
        monthly_first,
        left_on=["year_month", "dt"],
        right_on=["year_month", "first_dt"],
        how="inner",
    ).drop(columns=["first_dt"])

    out = out.sort_values("dt").reset_index(drop=True)
    return out


def run_sip_backtest(
    sym: str,
    start_date: str,
    end_date: str,
    monthly_amount: float = 25000.0,
    price_col: str = "cls",
    allow_fractional: bool = False,
) -> SIPResult:
    """
    Simulate buying `monthly_amount` worth of stock on the first trading day
    of every month.

    If allow_fractional = False:
        - buy only whole shares
        - unused cash from each month is retained in cash balance

    If allow_fractional = True:
        - buy exact fractional quantity
        - no leftover from that month's purchase
    """
    df = get_price_data(sym, start_date, end_date)
    buy_df = get_first_trading_day_each_month(df)

    trades = []
    total_shares = 0.0
    total_invested = 0.0
    cash_balance = 0.0

    for _, row in buy_df.iterrows():
        price = float(row[price_col])
        dt = row["dt"]

        if price <= 0:
            continue

        if allow_fractional:
            qty = monthly_amount / price
            invested = monthly_amount
            leftover = 0.0
        else:
            qty = int(monthly_amount // price)
            invested = qty * price
            leftover = monthly_amount - invested

        total_shares += qty
        total_invested += monthly_amount
        cash_balance += leftover

        trades.append(
            {
                "sym": sym,
                "buy_date": dt.date(),
                "buy_price": round(price, 2),
                "monthly_budget": round(monthly_amount, 2),
                "qty_bought": round(qty, 6) if allow_fractional else int(qty),
                "amount_invested_in_stock": round(invested, 2),
                "cash_left_from_month": round(leftover, 2),
                "cum_shares": round(total_shares, 6) if allow_fractional else round(total_shares, 6),
                "cum_total_budget": round(total_invested, 2),
                "cum_cash_balance": round(cash_balance, 2),
            }
        )

    trades_df = pd.DataFrame(trades)

    last_row = df.iloc[-1]
    last_price = float(last_row[price_col])
    last_date = pd.to_datetime(last_row["dt"])

    stock_value = total_shares * last_price
    portfolio_value = stock_value + cash_balance
    profit_loss = portfolio_value - total_invested
    profit_loss_pct = (profit_loss / total_invested * 100.0) if total_invested else 0.0

    summary_df = pd.DataFrame(
        [
            {
                "sym": sym,
                "start_date": start_date,
                "end_date": end_date,
                "monthly_amount": round(monthly_amount, 2),
                "months_invested": len(trades_df),
                "total_budget_deployed": round(total_invested, 2),
                "total_shares": round(total_shares, 6),
                "cash_balance": round(cash_balance, 2),
                "valuation_date": last_date.date(),
                "last_price": round(last_price, 2),
                "stock_value": round(stock_value, 2),
                "portfolio_value": round(portfolio_value, 2),
                "profit_loss": round(profit_loss, 2),
                "profit_loss_pct": round(profit_loss_pct, 2),
            }
        ]
    )

    return SIPResult(
        trades=trades_df,
        summary=summary_df,
        portfolio_value=portfolio_value,
        total_invested=total_invested,
        total_shares=total_shares,
        cash_balance=cash_balance,
        last_price=last_price,
        last_date=last_date,
    )


def main():
    parser = argparse.ArgumentParser(
        description="SIP backtest: buy fixed rupee amount on first trading day of every month"
    )
    parser.add_argument("--sym", required=True, help="Stock symbol, e.g. HCLTECH")
    parser.add_argument("--start", required=True, help="Start date, e.g. 2018-01-01")
    parser.add_argument("--end", required=True, help="End date, e.g. 2026-04-22")
    parser.add_argument("--amt", type=float, default=25000, help="Monthly SIP amount")
    parser.add_argument(
        "--price-col",
        default="cls",
        choices=["opn", "hgh", "low", "cls"],
        help="Which price column to use for buy and valuation",
    )
    parser.add_argument(
        "--fractional",
        action="store_true",
        help="Allow fractional shares",
    )

    args = parser.parse_args()

    result = run_sip_backtest(
        sym=args.sym,
        start_date=args.start,
        end_date=args.end,
        monthly_amount=args.amt,
        price_col=args.price_col,
        allow_fractional=args.fractional,
    )

    pd.set_option("display.width", 200)
    pd.set_option("display.max_columns", 50)
    pd.set_option("display.float_format", lambda x: f"{x:,.2f}")

    print("\n=== SIP TRADES ===")
    print(result.trades)

    print("\n=== SUMMARY ===")
    print(result.summary)


if __name__ == "__main__":
    main()