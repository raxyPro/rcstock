import io
import contextlib
import math
import calendar
from datetime import date

from agent_nifty_bt import NiftyStraddleBacktest


def run_backtest_and_print_pl() -> None:
    start = date(2025, 8, 1)
    today = date.today()
    total_pl_sum = 0

    cur = start
    while cur <= today:
        last_day = calendar.monthrange(cur.year, cur.month)[1]
        month_end = date(cur.year, cur.month, last_day)
        if month_end > today:
            month_end = today

        bt = NiftyStraddleBacktest(
            start_date=cur.strftime("%Y-%m-%d"),
            end_date=month_end.strftime("%Y-%m-%d"),
            lots=10,
            dir="short",
            entry="today open",
            exit="today close",
            exp="w",
            hedge_strike=0,
            trade_strike=4,
            stk_distance=100,
            stock="BANKNIFTY",
        )

        with contextlib.redirect_stdout(io.StringIO()):
            _, total_pl = bt.run()

        if total_pl is None or (isinstance(total_pl, float) and math.isnan(total_pl)):
            total_pl = 0

        total_pl_sum += total_pl
        print(f"{cur.strftime('%Y-%m')}: {total_pl}")

        if cur.month == 12:
            cur = date(cur.year + 1, 1, 1)
        else:
            cur = date(cur.year, cur.month + 1, 1)

    print("FINAL P/L:", total_pl_sum)


if __name__ == "__main__":
    run_backtest_and_print_pl()
