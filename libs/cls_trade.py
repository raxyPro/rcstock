import re
from datetime import datetime
import srv_breeze as sb


#this is class to provide trading methods

def clsTrade():

    def doTrade(trade_str):
        trade_str = trade_str.strip().lower()
        words = trade_str.split()

        # Step 1: Determine action
        action = "buy" if words[0] == "buy" else "sell"

        # Step 2: Stock code
        stock_code = words[1].upper()

        # Defaults
        exchange_code = "NFO"
        product = "futures"
        quantity = 50  # default lot size
        order_type = "market"
        price = "0"
        right = ""
        strike_price = ""
        expiry_date = datetime.today().strftime("%Y-%m-%d")
        validity_date = expiry_date

        # Step 3: Parse futures/options or quantity
        if "fut" in trade_str:
            product = "futures"

        elif "opt" in trade_str:
            product = "options"
            # Extract expiry, strike and right
            m = re.search(r"(\d{4}-\d{2}-\d{2})\s+(\d+)\s+(ce|pe)", trade_str)
            if m:
                expiry_date = m.group(1)
                strike_price = m.group(2)
                right = m.group(3)
            else:
                print("Invalid option format")
                return

        # Step 4: Parse quantity and order type
        m = re.search(r"(\d+)\s*q\s*(l-(\d+)|m)?", trade_str)
        if m:
            quantity = int(m.group(1))
            if m.group(2):
                if m.group(2).startswith("l-"):
                    order_type = "limit"
                    price = m.group(3)
                elif m.group(2) == "m":
                    order_type = "market"
                    price = "0"

        elif "m" in trade_str:
            order_type = "market"
            price = "0"

        elif m := re.search(r"l-(\d+)", trade_str):
            order_type = "limit"
            price = m.group(1)

        # Call the API
        print("Placing order with:")
        print(f"stock_code={stock_code}, exchange_code={exchange_code}, product={product}")
        print(f"action={action}, order_type={order_type}, quantity={quantity}, price={price}")
        print(f"validity_date={validity_date}, expiry_date={expiry_date}, right={right}, strike_price={strike_price}")
        isec=sb.getBreezeKey("icRax")
        d = isec.place_order(
            stock_code=stock_code,
            exchange_code=exchange_code,
            product=product,
            action=action,
            order_type=order_type,
            stoploss="0",
            quantity=quantity,
            price=price,
            validity="day",
            validity_date=f"{validity_date}T06:00:00.000Z",
            disclosed_quantity="0",
            expiry_date=f"{expiry_date}T06:00:00.000Z",
            right=right,
            strike_price=strike_price
        )

        return d
