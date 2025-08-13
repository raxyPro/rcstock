import streamlit as st
import yfinance as yf
import pandas as pd
import numpy as np
import matplotlib.pyplot as plt
import mplfinance as mpf
from io import BytesIO

st.title("Reliance Industries (RELIANCE.NS) Stock Data and RSI")

# Download RELIANCE.NS stock data for the past 3 months with hourly interval
ticker = "RELIANCE.NS"
data = yf.download(ticker, period="3mo", interval="1m")

# Calculate the RSI
def calculate_rsi(data, window=14):
    delta = data['Close'].diff()
    gain = (delta.where(delta > 0, 0)).rolling(window=window).mean()
    loss = (-delta.where(delta < 0, 0)).rolling(window=window).mean()
    rs = gain / loss
    rsi = 100 - (100 / (1 + rs))
    return rsi

data['RSI'] = calculate_rsi(data)

# Create a combined plot with candlestick chart and RSI
fig, (ax1, ax2) = plt.subplots(2, 1, figsize=(12, 10), gridspec_kw={'height_ratios': [3, 1]})

# Plot candlestick chart
mpf.plot(data, type='candle', ax=ax1, volume=False)

# Plot RSI
ax2.plot(data.index, data['RSI'], label='RSI', color='blue')
ax2.axhline(30, linestyle='--', alpha=0.5, color='red')
ax2.axhline(70, linestyle='--', alpha=0.5, color='red')
ax2.set_ylim(0, 100)
ax2.set_yticks([30, 70])
ax2.set_ylabel('RSI')
ax2.legend()

# Set titles
ax1.set_title(f'{ticker} Candlestick Chart')
ax2.set_title(f'{ticker} RSI')

# Save the plot to a buffer
buf = BytesIO()
plt.tight_layout()
plt.savefig(buf, format="png")
buf.seek(0)

# Display the plot in Streamlit
st.image(buf, use_column_width=True)

# Optionally, display the raw data
if st.checkbox("Show raw data"):
    st.write(data)
