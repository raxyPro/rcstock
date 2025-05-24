from flask import Flask, render_template_string, request, send_from_directory
import os
import pandas as pd
from datetime import datetime
import mimetypes

app = Flask(__name__)
DEFAULT_DIRECTORY = r"C:\\Users\\Hp\\Downloads\\"  # Default directory

HTML_TEMPLATE = """
<!DOCTYPE html>
<html>
<head>
    <title>File List</title>
    <style>
        body { display: flex; }
        #file-list { width: 400px; overflow-y: auto; border-right: 1px solid #ccc; padding: 10px; }
        #file-viewer { flex-grow: 1; padding: 10px; }
        table { width: 100%; border-collapse: collapse; }
        th, td { border: 1px solid black; padding: 8px; text-align: left; }
        th { background-color: #f2f2f2; }
        a { text-decoration: none; color: blue; }
    </style>
</head>
<body>
    <div id="file-list">
        <h2>Files in Directory</h2>
        <form method="GET" action="/">
            <label for="directory">Select Directory:</label>
            <input type="text" id="directory" name="directory" value="{{ directory }}" required>
            <button type="submit">Load Files</button>
        </form>
        <ul>
            {% for index, row in files.iterrows() %}
            <li>
                <a href="/view-file?directory={{ directory }}&filename={{ row['File Name'] }}" target="file-frame">{{ row['File Name'] }}</a>
            </li>
            {% endfor %}
        </ul>
    </div>
    <div id="file-viewer">
        <iframe name="file-frame" width="100%" height="600px" frameborder="0"></iframe>
    </div>
</body>
</html>
"""

@app.route('/')
def list_files():
    directory = request.args.get('directory', DEFAULT_DIRECTORY)
    file_data = []
    if not os.path.exists(directory):
        os.makedirs(directory)  # Ensure directory exists

    for file_name in os.listdir(directory):
        file_path = os.path.join(directory, file_name)
        if os.path.isfile(file_path):
            size = os.path.getsize(file_path) / 1024  # Convert bytes to KB
            modified_time = datetime.fromtimestamp(os.path.getmtime(file_path)).strftime('%Y-%m-%d %H:%M:%S')
            file_data.append([file_name, round(size, 2), modified_time])
    
    df = pd.DataFrame(file_data, columns=['File Name', 'Size (KB)', 'Last Modified'])
    return render_template_string(HTML_TEMPLATE, files=df, directory=directory)

@app.route('/view-file')
def view_file():
    directory = request.args.get('directory', DEFAULT_DIRECTORY)
    filename = request.args.get('filename')
    if filename and os.path.exists(os.path.join(directory, filename)):
        mime_type, _ = mimetypes.guess_type(filename)
        if mime_type:
            return send_from_directory(directory, filename)
    return "File not supported for viewing", 404

if __name__ == '__main__':
    app.run(debug=True)
