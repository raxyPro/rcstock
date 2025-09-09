from flask import Flask, render_template_string, request, jsonify
import os
import subprocess
import sys
import time
from datetime import datetime

app = Flask(__name__)

TEMPLATE = """

<html>
<head>
    <title>Agents  2.4</title>
    <style>
        body { font-family: Arial, sans-serif; background: #f7f7f7; margin: 0; }
        .header { background: #2d3748; color: #fff; padding: 18px 0 8px 0; text-align: center; }
        .subtitle { color: #cbd5e1; font-size: 1.1em; margin-bottom: 8px; }
        #datetime { font-size: 1em; color: #ffd700; margin-bottom: 8px; }
        .tiles {
            display: grid;
            grid-template-columns: repeat(3, 1fr);
            gap: 18px;
            justify-content: center;
            margin: 30px auto 0 auto;
            max-width: 1100px;
        }
        .tile {
            background: #fff;
            border-radius: 10px;
            box-shadow: 0 2px 8px #0001;
            padding: 18px 14px 14px 14px;
            min-width: 0;
            display: flex;
            flex-direction: column;
            align-items: stretch;
        }
        .tile h3 { margin: 0 0 8px 0; font-size: 1em; color: #2d3748; font-weight: normal; }
        .tile input[type="text"] { width: 100%; margin-bottom: 8px; padding: 5px; border-radius: 4px; border: 1px solid #ccc; }
        .tile button { background: #2563eb; color: #fff; border: none; border-radius: 4px; padding: 7px 0; cursor: pointer; font-size: 1em; }
        .tile button:hover { background: #1e40af; }
        #output-section { margin: 32px auto 0 auto; max-width: 900px; }
        #output-header { display: flex; align-items: center; gap: 10px; }
        #output-label { font-weight: bold; font-size: 1.05em; }
        #copy-btn { background: #38bdf8; color: #222; border: none; border-radius: 4px; padding: 4px 10px; cursor: pointer; }
        #copy-btn:hover { background: #0ea5e9; color: #fff; }
        #output-meta { color: #555; font-size: 0.97em; margin: 8px 0 8px 0; }
        #output { background: #222; color: #e0e0e0; border-radius: 8px; padding: 16px; min-height: 70px; font-family: 'Fira Mono', 'Consolas', monospace; font-size: 1em; white-space: pre-wrap; word-break: break-word; }
        @media (max-width: 900px) {
            .tiles { grid-template-columns: repeat(2, 1fr); }
        }
        @media (max-width: 600px) {
            .tiles { grid-template-columns: 1fr; }
            #output-section { max-width: 98vw; }
        }
    </style>
</head>
<body>
    <div class="header">
        <h2 style="margin-bottom: 4px;">Agents to Make Life Better</h2>
        <div class="subtitle">Run your agent scripts with ease</div>
        <div id="datetime"></div>
    </div>
    <div class="tiles">
        {% for file in files %}
        <div class="tile">
            <h3>{{ file }}</h3>
            <input type="text" id="args_{{ loop.index0 }}" placeholder="Arguments (optional)">
            <button onclick="runFile('{{ file }}', 'args_{{ loop.index0 }}')">Run</button>
        </div>
        {% endfor %}
    </div>
    <div id="output-section" style="display:none;">
        <div id="output-header">
            <span id="output-label">Output</span>
            <button id="copy-btn" onclick="copyOutput()">Copy</button>
        </div>
        <div id="output-meta"></div>
        <div id="output"></div>
    </div>
<script>
function updateDateTime() {
    var now = new Date();
    var s = now.toLocaleString();
    document.getElementById('datetime').textContent = s;
}
setInterval(updateDateTime, 1000);
updateDateTime();

function runFile(filename, argInputId) {
    var args = document.getElementById(argInputId).value;
    document.getElementById('output-section').style.display = 'block';
    document.getElementById('output').textContent = "⚙️ Application running...";
    document.getElementById('output-meta').textContent = '';
    let startTime = new Date();
    fetch('/run', {
        method: 'POST',
        headers: {'Content-Type': 'application/json'},
        body: JSON.stringify({filename: filename, args: args})
    })
    .then(response => response.json())
    .then(data => {
        let endTime = new Date();
        let duration = ((endTime - startTime) / 1000).toFixed(2);
        document.getElementById('output').textContent = data.output;
        document.getElementById('output-meta').textContent =
            "Started: " + startTime.toLocaleString() +
            " | Ended: " + endTime.toLocaleString() +
            " | Time taken: " + duration + " sec";
    })
    .catch(err => {
        document.getElementById('output').textContent = "Error: " + err;
        document.getElementById('output-meta').textContent = '';
    });
}
function copyOutput() {
    var text = document.getElementById('output').textContent;
    navigator.clipboard.writeText(text);
}
</script>
</body>
</html>
"""

@app.route('/')
def index():
    files = [f for f in os.listdir('.') if f.startswith('agent.') and os.path.isfile(f)]
    return render_template_string(TEMPLATE, files=files)

@app.route('/run', methods=['POST'])
def run_file():
    addlog("enter run file")

    data = request.get_json()
    filename = data.get('filename')
    args = data.get('args', '')
    if not filename or not filename.startswith('agent.') or not os.path.isfile(filename):
        return jsonify({'output': 'Invalid file.'})
    args_list = args.strip().split() if args.strip() else []
    try:
        start = time.time()
        result = subprocess.run(
            [sys.executable, filename] + args_list,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            timeout=60
        )
        end = time.time()
        output = result.stdout
    except Exception as e:
        output = str(e)
        end = time.time()
    # Escape HTML special characters to prevent JSON/HTML issues
    
    #safe_output = output.replace('&', '&amp;').replace('<', '&lt;').replace('>', '&gt;')

    # --- Logging mechanism ---

    log_entry = (
        f"\n---\n"
        f"Agent: {filename}\n"
        f"Args: {args}\n"
        f"Start: {datetime.fromtimestamp(start).isoformat()}\n"
        f"End: {datetime.fromtimestamp(end).isoformat()}\n"
        f"Duration: {end - start:.2f} sec\n"
        f"Output:\n{output}\n"
    )
    addlog(log_entry)

    # --- End logging ---

    return jsonify({'output': output})

def addlog(entry):
    entry = f"[{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}] {entry}"
    with open("agent.log", "a", encoding="utf-8") as logf:
        logf.write(entry)

if __name__ == '__main__':
    app.run(debug=True)
