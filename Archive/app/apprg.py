from os import path 
from flask import Flask, jsonify
from flask import request 
from flask import render_template
from flask import redirect
from flask import url_for

from flask_cors import CORS
import importlib

import json

app = Flask(__name__)
CORS(app)  # This will enable CORS for all routes
#---------#
# IF THE FILE RUN IN NO DEBUG MODE THEN CHANGES WILL NOT RELAODED

#app.config['TEMPLATES_AUTO_RELOAD'] = True
#app.config['SEND_FILE_MAX_AGE_DEFAULT
@app.route('/', methods=['GET','POST'])
def rootService():    
    print("entered rootService")
    return render_template("services.html")


if __name__ == "__main__":
   app.run(debug = False)
   #app.run(host='127.0.0.1', port=801)

