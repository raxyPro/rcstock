from flask import Flask, render_template, request
import yfinance as yf
import pandas as pd
import plotly.graph_objects as go

app = Flask(__name__)

def calculate_rsi(data, window=14):
    delta = data['Close'].diff()
    gain = (delta.where(delta > 0, 0)).rolling(window=window).mean()
    loss = (-delta.where(delta < 0, 0)).rolling(window=window).mean()

    rs = gain / loss
    rsi = 100 - (100 / (1 + rs))
    data['RSI'] = rsi
    return data

@app.route('/getChart', methods=['GET'])
def get_chart():
    sym = request.args.get('sym', 'TCS.NS')  # Default symbol ADANIENT if not provided
    #stock = yf.Ticker(sym )  # Append .NS for NSE stocks
    
    # Fetch last 10 years of monthly data
    #data = stock.history(period="10y", interval="1mo")
    sym="TCS.NS"
    data = yf.download(sym, interval="1mo", period="10y")
    print(data)
    
    # Ensure data is available
    if data.empty:
        return f"No data found for symbol: {sym}"
    
    # Calculate RSI
    data = calculate_rsi(data)

    # Create Candlestick chart
    fig = go.Figure()

    fig.add_trace(go.Candlestick(
        x=data.index, 
        open=data['Open'], high=data['High'], low=data['Low'], close=data['Close'],
        name="Candlestick"
    ))

    # Add RSI as a separate subplot
    fig.add_trace(go.Scatter(
        x=data.index, y=data['RSI'], 
        mode='lines', name="RSI", yaxis="y2"
    ))

    # Layout adjustments for dual y-axis
    fig.update_layout(
        title=f'Candlestick Chart with RSI for {sym}',
        xaxis_title="Date",
        yaxis_title="Price",
        yaxis2=dict(title="RSI", overlaying="y", side="right"),
        height=600
    )

    # Convert plot to HTML div
    chart_html = fig.to_html(full_html=False)

    return render_template('chart.html', chart_html=chart_html, symbol=sym)

if __name__ == '__main__':
    app.run(debug=True)