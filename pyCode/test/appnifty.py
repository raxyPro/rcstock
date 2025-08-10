from flask import Flask, render_template_string, jsonify
import yfinance as yf
import pandas as pd
import datetime
import threading
from apscheduler.schedulers.background import BackgroundScheduler
import atexit
import logging

# --- Basic Logging Setup ---
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

app = Flask(__name__)

# --- Global Data Store & Lock ---
# This will store the OHLC data and the last update timestamp.
# Structure: {'data': [{'x': ts, 'open': o, 'high': h, 'low': l, 'close': c}, ...], 'last_updated': str_timestamp}
chart_data_cache = {
    "data": [],
    "last_updated": "Never"
}
data_lock = threading.Lock() # To ensure thread-safe updates to the cache

# --- Stock Data Fetching Configuration ---
STOCK_SYMBOL = "^NSEI" # NIFTY 50
DATA_PERIOD = "5d"    # Fetch data for the last 5 days
DATA_INTERVAL = "15m" # 15-minute intervals

# --- Helper Function to Fetch and Process Stock Data ---
def fetch_and_prepare_stock_data():
    """
    Fetches stock data using yfinance and prepares it for Plotly.
    Updates the global chart_data_cache.
    """
    global chart_data_cache
    logger.info(f"Attempting to fetch stock data for {STOCK_SYMBOL}...")
    try:
        # Download stock data
        stock_df = yf.download(tickers=STOCK_SYMBOL, period=DATA_PERIOD, interval=DATA_INTERVAL, progress=False)

        if stock_df.empty:
            logger.warning(f"No data returned for {STOCK_SYMBOL}. Market might be closed or symbol is incorrect.")
            # Keep existing data if fetch fails, or clear it based on preference
            # For now, we'll update the timestamp to show an attempt was made
            with data_lock:
                chart_data_cache["last_updated"] = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S IST")
            return

        # Ensure required columns are present
        required_cols = ['Open', 'High', 'Low', 'Close']
        if not all(col in stock_df.columns for col in required_cols):
            logger.error(f"Downloaded data for {STOCK_SYMBOL} is missing one of OHLC columns.")
            return

        # Reset index to make 'Datetime' a column if it's the index
        if isinstance(stock_df.index, pd.DatetimeIndex):
            stock_df = stock_df.reset_index()
            # yfinance might name the index 'Datetime' or 'Date'
            timestamp_col = stock_df.columns[0] # Assume the first column is the timestamp
        else:
            logger.error("Timestamp information not found in expected format.")
            return


        # Prepare data for Plotly candlestick chart
        plotly_data = []
        for i, row in stock_df.iterrows():
            plotly_data.append({
                "x": row[timestamp_col].strftime("%Y-%m-%d %H:%M:%S"), # Ensure x is string timestamp
                "open": row["Open"],
                "high": row["High"],
                "low": row["Low"],
                "close": row["Close"]
            })
        
        current_time_str = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S IST")

        with data_lock:
            chart_data_cache["data"] = plotly_data
            chart_data_cache["last_updated"] = current_time_str
        
        logger.info(f"Successfully fetched and processed data for {STOCK_SYMBOL} at {current_time_str}. Points: {len(plotly_data)}")

    except Exception as e:
        logger.error(f"Error fetching or processing stock data for {STOCK_SYMBOL}: {e}")
        # Optionally, update last_updated to indicate an error occurred during fetch attempt
        with data_lock:
            chart_data_cache["last_updated"] = f"Error fetching: {datetime.datetime.now().strftime('%Y-%m-%d %H:%M:%S IST')}"


# --- HTML Template ---
HTML_TEMPLATE = """
<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>NSEI (^NIFTY 50) Stock Chart</title>
    <script src="https://cdn.plot.ly/plotly-latest.min.js"></script>
    <script src="https://cdn.tailwindcss.com"></script>
    <style>
        body { font-family: 'Inter', sans-serif; }
        .chart-container {
            @apply bg-white shadow-xl rounded-lg p-4 md:p-6;
            width: 100%;
            height: 500px; /* Adjust as needed */
        }
        .btn-refresh {
            @apply bg-indigo-600 hover:bg-indigo-700 text-white font-semibold py-3 px-6 rounded-lg shadow-md hover:shadow-lg transition-all duration-300 ease-in-out focus:outline-none focus:ring-2 focus:ring-indigo-500 focus:ring-opacity-50 text-lg;
        }
        .loading-spinner {
            border: 4px solid #f3f3f3; /* Light grey */
            border-top: 4px solid #6366F1; /* Indigo */
            border-radius: 50%;
            width: 24px;
            height: 24px;
            animation: spin 1s linear infinite;
            display: none; /* Hidden by default */
            margin-left: 10px;
        }
        @keyframes spin {
            0% { transform: rotate(0deg); }
            100% { transform: rotate(360deg); }
        }
        .status-bar {
            @apply text-sm text-gray-600 mt-4;
        }
        .error-message {
            @apply text-red-500 font-semibold;
        }
    </style>
</head>
<body class="bg-gray-100 min-h-screen flex flex-col items-center justify-center p-4">
    <div class="w-full max-w-5xl text-center">
        <header class="mb-8">
            <h1 class="text-4xl font-bold text-gray-800">NSEI (^NIFTY 50) Candlestick Chart</h1>
            <p class="text-gray-600">Data from Yahoo Finance (Interval: {{ data_interval }}, Period: {{ data_period }})</p>
        </header>

        <main class="mb-8">
            <div id="stockChart" class="chart-container">
                </div>
        </main>

        <footer class="flex flex-col items-center">
            <button id="refreshButton" class="btn-refresh flex items-center justify-center">
                Refresh Chart
                <div id="loadingSpinner" class="loading-spinner"></div>
            </button>
            <p id="lastUpdated" class="status-bar">
                Last updated: <span id="lastUpdatedTimestamp">Initializing...</span>
            </p>
             <p id="dataPoints" class="status-bar">
                Data points: <span id="numDataPoints">0</span>
            </p>
        </footer>
    </div>

    <script>
        const chartDiv = document.getElementById('stockChart');
        const refreshButton = document.getElementById('refreshButton');
        const loadingSpinner = document.getElementById('loadingSpinner');
        const lastUpdatedTimestampEl = document.getElementById('lastUpdatedTimestamp');
        const numDataPointsEl = document.getElementById('numDataPoints');

        function plotChart(ohlcData) {
            if (!ohlcData || ohlcData.length === 0) {
                Plotly.purge(chartDiv); // Clear previous chart
                chartDiv.innerHTML = '<p class="text-gray-500 text-xl flex items-center justify-center h-full">No data available to display chart.</p>';
                console.warn("No data to plot.");
                return;
            }

            const trace = {
                x: ohlcData.map(d => d.x),
                open: ohlcData.map(d => d.open),
                high: ohlcData.map(d => d.high),
                low: ohlcData.map(d => d.low),
                close: ohlcData.map(d => d.close),
                type: 'candlestick',
                xaxis: 'x',
                yaxis: 'y',
                increasing: {line: {color: '#10B981'}}, // Green for increasing
                decreasing: {line: {color: '#EF4444'}}  // Red for decreasing
            };

            const layout = {
                dragmode: 'zoom',
                margin: { r: 10, t: 25, b: 40, l: 60 },
                showlegend: false,
                xaxis: {
                    autorange: true,
                    type: 'date',
                    title: 'Date',
                    rangeslider: { visible: false } // Hide range slider for a cleaner look, can be enabled
                },
                yaxis: {
                    autorange: true,
                    type: 'linear',
                    title: 'Price (INR)'
                },
                annotations: [{
                    x: 0.5, 
                    y: 1.15, 
                    xref: 'paper', 
                    yref: 'paper', 
                    text: '<b>^NSEI</b> Candlestick', 
                    showarrow: false,
                    font: {size: 16}
                }]
            };
            Plotly.react(chartDiv, [trace], layout, {responsive: true});
        }

        async function updateChartData() {
            refreshButton.disabled = true;
            const originalButtonText = refreshButton.childNodes[0].nodeValue;
            refreshButton.childNodes[0].nodeValue = 'Refreshing... ';
            loadingSpinner.style.display = 'inline-block';
            lastUpdatedTimestampEl.classList.remove('error-message');

            try {
                const response = await fetch('/get_chart_data');
                if (!response.ok) {
                    throw new Error(`HTTP error! status: ${response.status}`);
                }
                const apiResponse = await response.json();
                
                if (apiResponse.error) {
                    console.error("Error from server:", apiResponse.error);
                    lastUpdatedTimestampEl.textContent = apiResponse.last_updated + " (Error from server)";
                    lastUpdatedTimestampEl.classList.add('error-message');
                    plotChart([]); // Clear chart or show error message
                } else {
                    plotChart(apiResponse.data);
                    lastUpdatedTimestampEl.textContent = apiResponse.last_updated;
                    numDataPointsEl.textContent = apiResponse.data ? apiResponse.data.length : 0;
                }

            } catch (error) {
                console.error('Error fetching new chart data:', error);
                lastUpdatedTimestampEl.textContent = 'Failed to fetch data. Check console.';
                lastUpdatedTimestampEl.classList.add('error-message');
                plotChart([]); // Clear chart
            } finally {
                refreshButton.disabled = false;
                refreshButton.childNodes[0].nodeValue = originalButtonText;
                loadingSpinner.style.display = 'none';
            }
        }

        refreshButton.addEventListener('click', updateChartData);

        // Initial chart load
        document.addEventListener('DOMContentLoaded', () => {
            updateChartData();
        });
    </script>
</body>
</html>
"""

# --- Flask Routes ---
@app.route('/')
def index():
    """ Renders the main page with the chart. """
    # Data is fetched by JS, but we pass some static info
    return render_template_string(HTML_TEMPLATE, data_interval=DATA_INTERVAL, data_period=DATA_PERIOD)

@app.route('/get_chart_data')
def get_chart_data_json():
    """ API endpoint to get current chart data. """
    with data_lock:
        # Make a copy to avoid issues if cache is updated while serializing
        response_data = {
            "data": list(chart_data_cache["data"]), # Ensure it's a copy
            "last_updated": chart_data_cache["last_updated"]
        }
    if "Error fetching" in response_data["last_updated"] or not response_data["data"]:
         # You could add an error field to make it explicit for JS
        return jsonify(response_data), 500 if "Error fetching" in response_data["last_updated"] else 200
    return jsonify(response_data)

# --- Scheduler Setup ---
scheduler = BackgroundScheduler(daemon=True)
# Schedule job to run at 00, 15, 30, 45 minutes past the hour
scheduler.add_job(fetch_and_prepare_stock_data, 'cron', minute='0,15,30,45', hour='*')

# --- Main Application Execution ---
if __name__ == '__main__':
    logger.info("Application starting...")
    
    # Perform an initial data fetch when the application starts
    logger.info("Performing initial data fetch...")
    fetch_and_prepare_stock_data()
    
    # Start the scheduler
    try:
        scheduler.start()
        logger.info("Scheduler started. Data will be fetched at 0, 15, 30, 45 minutes past the hour.")
    except Exception as e:
        logger.error(f"Error starting scheduler: {e}")

    # Shut down the scheduler when exiting the app
    atexit.register(lambda: scheduler.shutdown())
    
    # Before running, ensure dependencies are installed:
    # pip install Flask yfinance APScheduler pandas plotly
    # Note: Plotly is used by yfinance for some optional features, but here we use Plotly.js on client-side
    app.run(debug=True, host='0.0.0.0', use_reloader=False) # use_reloader=False is important for APScheduler
