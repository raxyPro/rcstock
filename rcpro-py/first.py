from flask import Flask
app = Flask(__name__)

@app.route('/')
def hello_world():
   return "This is place of something very cool. please wait"

if __name__ == "__main__":
   app.run(debug = True)