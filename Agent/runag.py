from flask import Flask, render_template, request, jsonify
import os
import subprocess
import sys
import time
from datetime import datetime

app = Flask(__name__)




@app.route('/')
def index():
    addlog(f"Python executable: {sys.executable}")
    files = [f for f in os.listdir('.') if f.startswith('agent.') and f.endswith('.py') and os.path.isfile(f)]
    return render_template('runag.html', files=files, sys_executable=sys.executable)

@app.route('/run', methods=['POST'])
def run_file():
    addlog("enter run file")

    data = request.form
    
    filename = data.get('filename')
    args = data.get('args', '')
    if not filename or not filename.startswith('agent.') or not os.path.isfile(filename):
        return jsonify({'output': 'Invalid file.'})
    args_list = args.strip().split() if args.strip() else []
    addlog("form data: " + str(filename) + " " + str(args_list))
    try:
        start = time.time()


        result = subprocess.run(
            [sys.executable, filename] + args_list,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            universal_newlines=True,   # <- instead of text=True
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
        logf.writelines([entry] if entry.endswith('\n') else [entry + '\n'])

if __name__ == '__main__':
    addlog("Starting Agent Runner")
    app.run(debug=True)
