from breeze_connect import BreezeConnect
from flask import Flask, render_template
import datetime

app = Flask(__name__)


# Replace with your actual API details
API_KEY = "y6W095C7=29181$pJ480750n6`b1334z"
SECRET_KEY = "820E21)x636e422~9261L30e0~0s1kMB"
SESSION_TOKEN = "52543645"

# Initialize Breeze API connection
breeze = BreezeConnect(api_key=API_KEY)
breeze.generate_session(api_secret=SECRET_KEY, session_token=SESSION_TOKEN)

@app.route('/')
def display_option_chain():
    try:
        # Define the parameters for the option chain request
        stock_code = "NIFTY"
        exchange_code = "NFO"
        product_type = "options"
        expiry_date = "2025-08-14T07:00:00.000Z"  # Example expiry date

        # Get option chain data
        option_chain_data = breeze.get_option_chain_quotes(
            stock_code=stock_code,
            exchange_code=exchange_code,
            product_type=product_type,
            expiry_date=expiry_date
        )

        # Separate call and put options
        call_options = [option for option in option_chain_data['Success'] if option['right'] == 'Call']
        put_options = [option for option in option_chain_data['Success'] if option['right'] == 'Put']

        # Render the template with the data
        return render_template('option_chain.html', calls=call_options, puts=put_options, stock_code=stock_code)
    except Exception as e:
        return f"An error occurred: {e}"

if __name__ == '__main__':
    app.run(debug=True)