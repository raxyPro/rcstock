from flask import Flask, render_template, jsonify
import ssConn
import importlib
import logging
import pandas as pd
import os
import yfinance as yf
from datetime import datetime, date
import time
import threading

app = Flask(__name__)

# --- Configuration ---
importlib.reload(ssConn)
sqlc = ssConn.SQLConnectionManager()
eng = sqlc.get_sqlalchemy_engine()
nse_sym_path = "C:\\raxData\\nse_500.csv"
data_dir_path = "C:\\raxData\\yahoo\\nse500\\"
log_directory = "logs"
log_file_name = "download_log.txt"
log_file_path = os.path.join(log_directory, log_file_name)

# Ensure log directory exists
os.makedirs(log_directory, exist_ok=True)

# --- Logging Setup ---
logger = logging.getLogger(__name__)
logger.setLevel(logging.INFO)
file_handler = logging.FileHandler(log_file_path, mode='a')
formatter = logging.Formatter('%(asctime)s - %(name)s - %(levelname)s - %(message)s')
file_handler.setFormatter(formatter)
if not logger.handlers:
    logger.addHandler(file_handler)

print("Basic libraries loaded and parameters set")
logger.info("Basic libraries loaded and parameters set")

# --- Global Variables ---
download_thread = None
download_progress = {}
stop_download = False

# --- Helper Functions ---
def proc_indicators(df):
    df = df.copy()
    df.loc[:, 'sma20'] = df['Close'].rolling(window=20).mean()
    df.loc[:, 'sma50'] = df['Close'].rolling(window=50).mean()
    df.loc[:, 'sma100'] = df['Close'].rolling(window=100).mean()
    df.loc[:, 'sma200'] = df['Close'].rolling(window=200).mean()

    delta = df['Close'].diff()
    gain = delta.where(delta > 0, 0).rolling(window=14).mean()
    loss = -delta.where(delta < 0, 0).rolling(window=14).mean()
    rs = gain / (loss + 1e-10)
    df.loc[:, 'rsi14'] = 100 - (100 / (1 + rs))

    sma20 = df['Close'].rolling(window=20).mean()
    stddev = df['Close'].rolling(window=20).std()
    df.loc[:, 'bb_m'] = sma20
    df.loc[:, 'bb_u'] = sma20 + 2 * stddev
    df.loc[:, 'bb_l'] = sma20 - 2 * stddev
    return df

def download_and_save_sma_data(symbol, dir_path=data_dir_path, status=None):
    file_name = symbol.split(".")[0]
    ticker = yf.Ticker(symbol)
    save_path = os.path.join(dir_path, f"{file_name}_dwm.csv")

    if os.path.exists(save_path):
        timestamp = os.path.getmtime(save_path)
        last_modified_date = date.fromtimestamp(timestamp)
        if last_modified_date == date.today():
            log_message = f"File '{save_path}' already exists for today. Skipping."
            logger.info(log_message)
            print(log_message)
            if status:
                status[symbol] = "Already Exists"
            return

    try:
        df_d_ohlcv = ticker.history(period="max", auto_adjust=False).tz_localize(None)
        df_d_ohlcv.drop(columns=['Dividends', 'Stock Splits', 'Adj Close'], inplace=True, errors='ignore')
        for col in ['Open', 'High', 'Low', 'Close']:
            if col in df_d_ohlcv.columns:
                df_d_ohlcv[col] = df_d_ohlcv[col].round(2)

        df_d = proc_indicators(df_d_ohlcv.copy())
        df_d.index.name = 'Date'
        df_d_reset = df_d.reset_index()
        df_d_reset.insert(0, 'Frequency', 'd')

        agg_rules = {'Open': 'first', 'High': 'max', 'Low': 'min', 'Close': 'last', 'Volume': 'sum'}

        df_w = df_d_ohlcv.resample('W').agg(agg_rules)
        df_w.index = df_w.index.to_period('W').start_time
        df_w.index.name = 'Date'
        for col in ['Open', 'High', 'Low', 'Close']:
            if col in df_w.columns:
                df_w[col] = df_w[col].round(2)
        df_w = proc_indicators(df_w)
        df_w_reset = df_w.reset_index()
        df_w_reset.insert(0, 'Frequency', 'w')

        df_m = df_d_ohlcv.resample('M').agg(agg_rules)
        df_m.index = df_m.index.to_period('M').start_time
        df_m.index.name = 'Date'
        for col in ['Open', 'High', 'Low', 'Close']:
            if col in df_m.columns:
                df_m[col] = df_m[col].round(2)
        df_m = proc_indicators(df_m)
        df_m_reset = df_m.reset_index()
        df_m_reset.insert(0, 'Frequency', 'm')

        combined_df = pd.concat([df_d_reset, df_w_reset, df_m_reset], ignore_index=True)
        combined_df = combined_df.set_index('Date').sort_index()
        for col in ['sma20', 'sma50', 'sma100', 'sma200', 'rsi14', 'bb_m', 'bb_u', 'bb_l']:
            if col in combined_df.columns:
                combined_df[col] = combined_df[col].round(2)

        os.makedirs(dir_path, exist_ok=True)
        combined_df.to_csv(save_path)
        log_message = f"Saved: {save_path}"
        print(log_message)
        logger.info(log_message)
        if status:
            status[symbol] = "Downloaded"

    except Exception as e:
        error_message = f"Error downloading data for {symbol}: {e}"
        print(error_message)
        logger.error(error_message, exc_info=True)
        if status:
            status[symbol] = f"Error: {str(e)}"

def getTodayFiles():
    today = date.today()
    today_files = []
    for filename in os.listdir(data_dir_path):
        if filename.endswith("_dwm.csv"):
            file_path = os.path.join(data_dir_path, filename)
            try:
                created_time = os.path.getctime(file_path)
                created_date = date.fromtimestamp(created_time)
                if created_date == today:
                    today_files.append(filename.replace('_dwm.csv', '').lower() + ".ns")
            except OSError as e:
                print(f"Error accessing file {filename}: {e}")
                logger.error(f"Error accessing file {filename}: {e}")
    print(f"Files created today ending with '_dwm.csv': {len(today_files)}")
    return today_files

def download_all_data():
    global stop_download
    symbols_df = pd.read_csv(nse_sym_path)
    symbols = symbols_df['Symbol'].apply(lambda x: x.lower() + ".ns").tolist()
    today_files = getTodayFiles()
    num_symbols = len(symbols)
    download_status = {}
    print(f"Total number of symbols to process: {num_symbols}")
    logger.info(f"Total number of symbols to process: {num_symbols}")

    for i, sym in enumerate(symbols):
        if stop_download:
            print("Download stopped by user.")
            logger.info("Download stopped by user.")
            break
        try:
            if sym not in today_files:
                print(f"Downloading data for {sym} ({i+1}/{num_symbols})...")
                logger.info(f"Downloading data for {sym} ({i+1}/{num_symbols})...")
                download_status[sym] = "Downloading..."
                download_progress.update(download_status)
                download_and_save_sma_data(sym, status=download_status)
                download_progress.update(download_status)
                time.sleep(3)
            else:
                download_status[sym] = "Already Exists"
                download_progress.update(download_status)
        except Exception as e:
            error_message = f"Error processing {sym}: {e}"
            print(error_message)
            logger.error(error_message, exc_info=True)
            download_status[sym] = f"Error: {str(e)}"
            download_progress.update(download_status)

    print("File download process completed or stopped.")
    logger.info("File download process completed or stopped.")
    return download_status

# --- Flask Routes ---
@app.route('/')
def index():
    return render_template('index.html')

@app.route('/download', methods=['POST'])
def download_data_route():
    global download_thread, download_progress, stop_download
    download_progress = {}
    stop_download = False
    download_thread = threading.Thread(target=download_all_data)
    download_thread.start()
    return jsonify({'status': 'Downloading started'})

@app.route('/stop', methods=['POST'])
def stop_download_route():
    global stop_download
    stop_download = True
    return jsonify({'status': 'Download stopping...'})

@app.route('/status')
def get_status():
    global download_progress
    if download_thread and download_thread.is_alive():
        return jsonify({'status': 'Downloading in progress', 'progress': download_progress})
    elif download_progress:
        return jsonify({'status': 'Download completed or stopped', 'progress': download_progress})
    else:
        return jsonify({'status': 'Not started'})

if __name__ == '__main__':
    app.run(debug=True)
