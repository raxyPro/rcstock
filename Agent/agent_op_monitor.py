import time
import winsound
from datetime import datetime
import agent_op_rev as oprev


def _is_ok_multiple_10(val, tolerance=100.0):
    if val is None:
        return True
    nearest = round(val / 10.0) * 10.0
    return abs(val - nearest) <= tolerance


def monitor(interval_sec=60, tolerance=100.0):
    while True:
        ts = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        result = oprev.run_review(force_refresh=True, refresh_sec=300)
        total_pl = result.get("total_pl_all", 0.0)

        ok = _is_ok_multiple_10(total_pl, tolerance=tolerance)
        if ok:
            print(f"[{ts}] OK Total P/L: {total_pl:.2f}")
        else:
            print(f"[{ts}] ALERT Total P/L: {total_pl:.2f} (not within +/-{tolerance} of multiple of 10)")
            winsound.Beep(1000, 500)

        time.sleep(interval_sec)


if __name__ == "__main__":
    monitor()
