from flask import Flask, render_template_string, request, jsonify
import os
import subprocess
import sys

app = Flask(__name__)

TEMPLATE = """
<!doctype html>
<title>Python File Runner</title>
<h2>Python Files in Directory</h2>
<ul>
    {% for file in files %}
        <li>
            <a href="#" onclick="runFile('{{ file }}'); return false;">{{ file }}</a>
        </li>
    {% endfor %}
</ul>
<pre id="output" style="white-space: pre-wrap;"></pre>
<script>
function runFile(filename) {
    // Show running caption immediately
    document.getElementById('output').textContent = "⚙️ Application running...";

    fetch('/run', {
        method: 'POST',
        headers: {'Content-Type': 'application/json'},
        body: JSON.stringify({filename: filename})
    })
    .then(response => response.json())
    .then(data => {
        // Replace caption with the final output
        document.getElementById('output').textContent = data.output;
    })
    .catch(err => {
        document.getElementById('output').textContent = "Error: " + err;
    });
}
</script>
"""

@app.route('/')
def index():
    files = [f for f in os.listdir('.') if f.startswith('agent.') and os.path.isfile(f)]
    return render_template_string(TEMPLATE, files=files)

@app.route('/run', methods=['POST'])
def run_file():
    data = request.get_json()
    filename = data.get('filename')
    if not filename or not filename.startswith('agent.') or not os.path.isfile(filename):
        return jsonify({'output': 'Invalid file.'})
    try:
        result = subprocess.run(
            [sys.executable, filename],
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            timeout=10
        )
        output = result.stdout
    except Exception as e:
        output = str(e)
    return jsonify({'output': output})

if __name__ == '__main__':
    app.run(debug=True)
