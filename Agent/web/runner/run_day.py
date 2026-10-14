# --- bootstrap: Agent root on sys.path, .env loaded, rcstock/libs importable ---
import os as _os, sys as _sys
_sys.path.insert(0, _os.path.abspath(_os.path.join(_os.path.dirname(__file__), "..", "..")))
import agent_env  # noqa: E402
# -------------------------------------------------------------------------------
import sys
from flask import request
import os
from markupsafe import Markup
from flask import Flask
import time

app = Flask(__name__)

@app.route('/')
def home():
    return '''
        <html>
        <head>
            <meta name="viewport" content="width=device-width, initial-scale=1">
            <link rel="stylesheet" href="/static/w3.css">
        </head>
        <body class="w3-light-grey">
            <div class="w3-container w3-padding-16 w3-center">
                <div class="w3-card w3-white w3-padding w3-round-large w3-margin-top" style="max-width:400px;display:inline-block;">
                    <h3 class="w3-text-indigo">Agent Day File Viewer</h3>
                    <form action="/list_files" method="post" class="w3-container">
                        <label for="date" class="w3-text-grey">Select Date:</label>
                        <input class="w3-input w3-border w3-round w3-margin-bottom" type="date" id="date" name="date" required>
                        <button class="w3-button w3-indigo w3-round" type="submit">Show Agent</button>
                    </form>
                </div>
            </div>
        </body>
        </html>
    '''

@app.route('/list_files', methods=['POST'])
def list_files():
    date = request.form['date']
    dir_path = os.path.join(str(agent_env.AGENT_DIR), 'temp', date)
    files = []
    if os.path.isdir(dir_path):
        files = os.listdir(dir_path)
        files = sorted(files, key=lambda x: os.path.getmtime(os.path.join(dir_path, x)), reverse=True)
    file_list_html = '<ul class="w3-ul w3-hoverable">'
    for fname in files:
        fpath = os.path.join(dir_path, fname)
        mtime = os.path.getmtime(fpath)
        dt_str = f"{date} {time.strftime('%H:%M:%S', time.localtime(mtime))}"
        file_list_html += f'''
            <li class="w3-bar">
                <span class="w3-bar-item w3-large w3-text-blue" style="cursor:pointer;" onclick="showFile('{fname}')">{fname}</span>
                <span class="w3-bar-item w3-right w3-text-grey w3-small">({dt_str})</span>
            </li>
        '''
    file_list_html += '</ul>'

    html = f"""
    <html>
      <head>
        <meta name="viewport" content="width=device-width, initial-scale=1">
        <link rel="stylesheet" href="/static/w3.css">
      </head>
      <body class="w3-light-grey">
        <div class="w3-row-padding w3-margin-top">
          <div class="w3-third w3-container">
            <div class="w3-card w3-white w3-round-large w3-padding">
              <h4 class="w3-text-indigo">Files in {dir_path}</h4>
              {file_list_html}
            </div>
          </div>
          <div class="w3-twothird w3-container">
            <div class="w3-card w3-white w3-round-large w3-padding">
              <h4 class="w3-text-indigo">File Content</h4>
              <pre id="fileContent" class="w3-code w3-small w3-light-grey" style="min-height:300px;"></pre>
            </div>
          </div>
        </div>
        <script>
          function showFile(fname) {{
            fetch('/show_file?date={date}&file=' + encodeURIComponent(fname))
              .then(resp => resp.text())
              .then(txt => {{
                document.getElementById('fileContent').textContent = txt;
              }});
          }}
        </script>
      </body>
    </html>
    """
    return Markup(html)

@app.route('/show_file')
def show_file():
    date = request.args.get('date')
    fname = request.args.get('file')
    if not date or not fname:
        return "Missing parameters", 400
    dir_path = os.path.join(str(agent_env.AGENT_DIR), 'temp', date)
    file_path = os.path.join(dir_path, fname)
    if not os.path.isfile(file_path):
        return "File not found", 404
    try:
        with open(file_path, 'r', encoding='utf-8') as f:
            content = f.read()
        return content
    except Exception as e:
        return f"Error reading file: {e}", 500

if __name__=="__main__":
   app.run(host='0.0.0.0', port=5000, debug=True)