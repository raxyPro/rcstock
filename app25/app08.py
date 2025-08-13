from flask import Flask, render_template


app = Flask(__name__)

@app.route("/")
def index():
    import importlib
    import srvTrade as srv_trade
    importlib.reload(srv_trade)
    exp_dates = srv_trade.get_exp_date()

    #get Open Position
    import srv_openpos as op
    importlib.reload(op)
    
    clsop = op.clsOpenPos()
    l, df = clsop.getSaveOP2DB()
    print(df)
    return render_template("app08.html", exp_dates=exp_dates, open_positions=df)

if __name__ == "__main__":
    app.run(debug=True)