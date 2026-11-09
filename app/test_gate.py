from flask import Flask
from flask_cors import CORS
app = Flask(__name__)
CORS(app)  # This will enable CORS for all routes

@app.route('/testService')
def get_test():
    import testService as tl
    import importlib
    importlib.reload(tl)
    return tl.testService()

if __name__ == '__main__':
    app.run(port=5100, debug=False)