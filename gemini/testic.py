import os
import sys
from datetime import datetime
from pathlib import Path

# 1. Load .env and add BASE_DIR/libs to sys.path
def load_libs_path():
    for parent in [Path.cwd(), *Path.cwd().parents]:
        env_file = parent / ".env"
        if env_file.exists():
            for line in env_file.read_text(encoding="utf-8").splitlines():
                line = line.strip()
                if line and not line.startswith("#") and "=" in line:
                    k, v = line.split("=", 1)
                    os.environ.setdefault(k.strip(), v.strip().strip('"').strip("'"))
            break

    base_dir = os.environ.get("BASE_DIR", r"C:\Users\Hp\Dropbox\AppDev\rcstock")
    libs_path = str(Path(base_dir) / "libs")
    if libs_path not in sys.path:
        sys.path.insert(0, libs_path)

load_libs_path()

from srvBreeze import SrvBreeze, BreezeError

def main():
    b = SrvBreeze("ic-rax")

    # 2. Fetch ICICI stock_code using raw=True (get_names does not wrap output in 'Success')
    name_info = b.names(exchange_code="NSE", stock_code="TCS", raw=True)
    print("Symbol lookup response:", name_info)

    if isinstance(name_info, dict) and name_info.get("isec_stock_code"):
        icici_sym = name_info["isec_stock_code"]
    else:
        icici_sym = "TCS"

    print(f"Resolved ICICI stock_code: {icici_sym}")

    # 3. Place MTF Buy Order: 100 qty @ 2500
    today = datetime.now().strftime("%Y-%m-%d")

    try:
        order_resp = b.place_order(
            stock_code=icici_sym,
            exchange_code="NSE",
            product="mtf",              # Margin Trading Facility
            action="buy",
            order_type="limit",
            stoploss="0",
            quantity="100",
            price="2500",
            validity="day",
            validity_date=today,
            disclosed_quantity="0",
            expiry_date="",
            right="",
            strike_price="",
            user_remark="tcsmtfbuy"
        )
        print("Order placed successfully:", order_resp)

    except BreezeError as e:
        print("Order failed:", e)

if __name__ == "__main__":
    main()