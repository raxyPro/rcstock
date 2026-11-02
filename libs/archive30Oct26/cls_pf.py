import re
from datetime import datetime
import json
import srv_breeze as sb  # Assuming this contains execute_query

class clsPortfolio:
    def __init__(self):
        pass
    def htService(self, args, frm):
        """
        Handles HTTP requests for portfolio management.
        """
        action = args.get('action', '')
        if action=='lcmd':
            return self.cmdList()
        elif action == 'test':
            return self.test()
        elif action == 'pflist':
            return self.listPortfolio()
        elif action == 'cmd':
            #trade_str = args.get('trade_str', '')
            return self.tradeAction()
        else:
            return {"status": "error", "message": "Invalid action"}
        
    def test(self):
        html = """
        <div style="border: 1px solid black; padding: 10px; width: fit-content;">
            <p>This is a test return from cls_pf</p>
        </div>
        """
        response = {
            "status": "OK",
            "line": "Server is up and running",
            "data": html
        }
        return response
    
    def execute_cmd(self, frms):
        """
        Executes a command based on the provided parameters.
        """
        action = frms.get('action', '')
        # Append the action to a text file
        file_name = "pf_cmd_list.txt"
        try:
            with open(file_name, "a") as file:
                file.write(action + "\n")
            return {"status": "success", "message": f"Action '{action}' appended to {file_name}"}
        except Exception as e:
            return {"status": "error", "message": str(e)}
    
    def cmdList(self):
        """
        Reads the pf_cmd_list.txt file and returns its contents as a JSON list.
        """

        file_name = "pf_cmd_list.txt"
        try:
            with open(file_name, "r") as file:
                lines = file.readlines()
            # Strip newline characters and create a list
            commands = [line.strip() for line in lines if line.strip()]
            return {"status": "success","message":"Command List Returned", "commands": commands}
        except FileNotFoundError:
            return {"status": "success", "message":"Empty Command List Returned","commands": []}  # Return an empty list if file not found
        except Exception as e:
            return {"status": "error", "message": str(e)}
        
    def listPortfolio(self):
        # Placeholder for listing portfolio logic
        pass

    def tradeAction(self, trade_str):
        """
        trade_str format:
        BUY 1000 NSECODE 100.00 on 2023-10-01 reason 'Market Buy'
        """
        pattern = r"(BUY|SELL) (\d+) (\w+) (\d+\.\d{2}) on (\d{4}-\d{2}-\d{2}) reason '([^']*)'"
        match = re.match(pattern, trade_str.strip())
        if not match:
            raise ValueError("Invalid trade string format")

        action, qty, nsecode, price, trddate, reason = match.groups()

        # Convert data types
        qty = int(qty)
        price = float(price)
        trddate = datetime.strptime(trddate, "%Y-%m-%d").date()

        query = """
        INSERT INTO tbleqtrades (nsecode, trddate, act, qty, prc, ac, reason)
        VALUES (%s, %s, %s, %s, %s, %s, %s)
        """
        values = (nsecode, trddate, action, qty, price, "AC", reason)

        try:
            sb.execute_query(query, values)
            return {"status": "success", "message": "Trade recorded."}
        except Exception as e:
            return {"status": "error", "message": str(e)}

if __name__ == "__main__":
    o = clsPortfolio()
    print(o.test())

    # Example test of tradeAction
    # print(o.tradeAction("BUY 1000 RELIANCE 2650.50 on 2024-10-01 reason 'Positional buy'"))
