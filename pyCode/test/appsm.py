from flask import Flask, render_template_string, jsonify
import psutil
import datetime
import os
import time # Keep time for psutil.cpu_percent interval

app = Flask(__name__)

# --- Configuration (from original script) ---
LOG_FILE = "system_performance.log"
CSV_HEADER = "Timestamp,CPU Usage (%),Memory Usage (%)\n"

# --- Helper Functions (adapted from original script) ---
def get_system_stats():
    """
    Retrieves current CPU and memory usage.
    Returns:
        tuple: A tuple containing CPU usage percentage and memory usage percentage.
               Returns (None, None) if an error occurs.
    """
    try:
        # Get CPU usage. interval=0.1 for a quick non-blocking check suitable for web requests.
        # Using a small interval to avoid blocking the web request for too long.
        cpu_usage = psutil.cpu_percent(interval=0.1)
        memory_info = psutil.virtual_memory()
        memory_usage = memory_info.percent
        return cpu_usage, memory_usage
    except Exception as e:
        print(f"Error getting system stats: {e}")
        return None, None

def log_stats(cpu_usage, memory_usage):
    """
    Logs the provided CPU and memory usage to the configured log file.
    Args:
        cpu_usage (float): CPU usage percentage.
        memory_usage (float): Memory usage percentage.
    """
    timestamp = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    log_entry = f"{timestamp},{cpu_usage:.2f},{memory_usage:.2f}\n"

    try:
        file_exists = os.path.exists(LOG_FILE)
        needs_header = not file_exists or os.path.getsize(LOG_FILE) == 0

        with open(LOG_FILE, "a") as f:
            if needs_header:
                f.write(CSV_HEADER)
            f.write(log_entry)
        print(f"Logged to file: {timestamp} - CPU: {cpu_usage:.2f}%, Memory: {memory_usage:.2f}%")
    except IOError as e:
        print(f"Error writing to log file {LOG_FILE}: {e}")
    except Exception as e:
        print(f"An unexpected error occurred during logging: {e}")

# --- HTML Template ---
HTML_TEMPLATE = """
<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>System Performance Monitor</title>
    <script src="https://cdn.tailwindcss.com"></script>
    <style>
        body { font-family: 'Inter', sans-serif; }
        .stat-card {
            @apply bg-white shadow-lg rounded-lg p-6 transition-all duration-300 ease-in-out;
        }
        .stat-label {
            @apply text-sm font-medium text-gray-500;
        }
        .stat-value {
            @apply text-3xl font-bold text-indigo-600;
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
    </style>
</head>
<body class="bg-gray-100 min-h-screen flex flex-col items-center justify-center p-4">
    <div class="w-full max-w-2xl text-center">
        <header class="mb-10">
            <h1 class="text-4xl font-bold text-gray-800">System Performance Monitor</h1>
        </header>

        <main class="grid grid-cols-1 md:grid-cols-2 gap-6 mb-10">
            <div class="stat-card">
                <p class="stat-label">CPU Usage</p>
                <p id="cpuUsage" class="stat-value">{{ cpu_usage }}%</p>
            </div>
            <div class="stat-card">
                <p class="stat-label">Memory Usage</p>
                <p id="memoryUsage" class="stat-value">{{ memory_usage }}%</p>
            </div>
        </main>

        <footer class="flex flex-col items-center">
            <button id="refreshButton" class="btn-refresh flex items-center justify-center">
                Refresh Stats
                <div id="loadingSpinner" class="loading-spinner"></div>
            </button>
            <p id="lastUpdated" class="text-sm text-gray-500 mt-4">
                Last updated: {{ timestamp }}
            </p>
            <p class="text-xs text-gray-400 mt-2">
                Data is also logged to {{ log_file }}
            </p>
        </footer>
    </div>

    <script>
        async function refreshStats() {
            const refreshButton = document.getElementById('refreshButton');
            const loadingSpinner = document.getElementById('loadingSpinner');
            const originalButtonText = refreshButton.childNodes[0].nodeValue; // Store only text part

            refreshButton.disabled = true;
            refreshButton.childNodes[0].nodeValue = 'Refreshing... '; // Change text
            loadingSpinner.style.display = 'inline-block';


            try {
                const response = await fetch('/data');
                if (!response.ok) {
                    throw new Error(`HTTP error! status: ${response.status}`);
                }
                const data = await response.json();

                document.getElementById('cpuUsage').textContent = data.cpu_usage + '%';
                document.getElementById('memoryUsage').textContent = data.memory_usage + '%';
                document.getElementById('lastUpdated').textContent = 'Last updated: ' + data.timestamp;
            } catch (error) {
                console.error('Error fetching new stats:', error);
                document.getElementById('lastUpdated').textContent = 'Error updating stats. Check console.';
            } finally {
                refreshButton.disabled = false;
                refreshButton.childNodes[0].nodeValue = originalButtonText; // Restore original text
                loadingSpinner.style.display = 'none';
            }
        }

        document.getElementById('refreshButton').addEventListener('click', refreshStats);
    </script>
</body>
</html>
"""

# --- Flask Routes ---
@app.route('/')
def index():
    """
    Renders the main page with initial system stats.
    Logs the fetched stats.
    """
    cpu, mem = get_system_stats()
    current_time = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    if cpu is not None and mem is not None:
        log_stats(cpu, mem) # Log stats on initial page load
        return render_template_string(
            HTML_TEMPLATE,
            cpu_usage=f"{cpu:.2f}",
            memory_usage=f"{mem:.2f}",
            timestamp=current_time,
            log_file=LOG_FILE
        )
    else:
        return render_template_string(
            HTML_TEMPLATE,
            cpu_usage="Error",
            memory_usage="Error",
            timestamp=current_time,
            log_file=LOG_FILE
        )

@app.route('/data')
def data():
    """
    API endpoint to get current system stats in JSON format.
    Logs the fetched stats.
    """
    cpu, mem = get_system_stats()
    current_time = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    if cpu is not None and mem is not None:
        log_stats(cpu, mem) # Log stats when data is requested
        return jsonify({
            'cpu_usage': f"{cpu:.2f}",
            'memory_usage': f"{mem:.2f}",
            'timestamp': current_time
        })
    else:
        return jsonify({
            'cpu_usage': "Error",
            'memory_usage': "Error",
            'timestamp': current_time
        }), 500 # Internal Server Error

if __name__ == '__main__':
    # Ensure the log file header is written if the file is new/empty at the start
    # This is good practice, though log_stats also handles it.
    if not os.path.exists(LOG_FILE) or os.path.getsize(LOG_FILE) == 0:
        try:
            with open(LOG_FILE, "w") as f:
                f.write(CSV_HEADER)
            print(f"Initialized log file: {LOG_FILE}")
        except IOError as e:
            print(f"Error initializing log file {LOG_FILE}: {e}")

    # Before running, ensure Flask and psutil are installed:
    # pip install Flask psutil
    app.run(debug=True, host='0.0.0.0') # Runs on http://127.0.0.1:5000/ by default
