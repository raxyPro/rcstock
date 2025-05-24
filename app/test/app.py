from flask import Flask, jsonify, request, render_template
import time

app = Flask(__name__)

@app.route('/')
def index():
    return render_template('index.html')

@app.route('/run_task', methods=['POST'])
def run_task():
    data = request.json
    task_type = data.get('task')
    
    duration = {
        'task1': 1,
        'task2': 5,
        'task3': 15,
        'task4': 3
    }.get(task_type, 1)

    print(f"Running task: {task_type} (Duration: {duration}s)")
    time.sleep(duration)

    return jsonify({
        'status': 'OK',
        'message': f'{task_type} completed in {duration} second(s)'
    })

if __name__ == '__main__':
    app.run(debug=True)