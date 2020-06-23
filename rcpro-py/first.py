from flask import Flask, escape, request

app = Flask(__name__)

@app.route('/test')
def hello():
    name = request.args.get("name", "World this is a indication that flask is working")
    return f'Hello, {escape(name)}!'
    
@app.route('/')
def index():
    user = {'username': 'Miguel'}
    return render_template('pmp.html', title='Home', user=user)