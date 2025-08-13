from flask import Flask, render_template


app = Flask(__name__)

@app.route("/")
def index():
    import importlib
    import srv_trade as st
    importlib.reload(st)
    exp_dates = st.get_exp_date()

    #get Open Position
    import srv_openpos as op
    importlib.reload(op)    
    clsop = op.clsOpenPos()
    l, df_op = clsop.getSaveOP2DB()
    #print(df)


    df_ord=st.getOrders()
    print(df_ord)
    return render_template("app08.html", exp_dates=exp_dates, open_positions=df_op, orders=df_ord)



if __name__ == "__main__":
    app.run(debug=True)