def importpf():
    import pandas as pd, srv_db as sdb
    ff=".\\temp\\pf.xlsx"
    df=pd.read_excel(ff)
    print(df.head(1))
    conn=sdb.getMSCon()
    df['avg']=pd.to_numeric(df['avg'], errors='coerce').fillna(0.0)
    for i,r in df.iterrows():
        #print(r['nsecode'], r['qty'])
        # Check if record exists
        
        sql="SELECT 1 FROM tblpf WHERE clnt=%s AND ac=%s AND nsecode=%s"
        params=(r['clnt'], r['ac'], r['nsecode'])
        exists = sdb.fetchone(conn,sql, params)
        if not exists:
            sql="INSERT INTO tblpf (nsecode, qty, avg, ac, clnt) VALUES (%s, %s, %s, %s, %s)"
            params=(r['nsecode'], r['qty'], r['avg'], r['ac'], r['clnt'])
            sdb.execute(conn,sql, params)
            print("Inserted:", r['nsecode'])
        else:
            #print("Already exists:", r['nsecode'])
            pass

    #Closing Connection
    conn.close()

def analyzpf():
    import pandas as pd, srv_db as sdb
    sql="SELECT * FROM tblpf"
    newdf=pd.DataFrame()
    newlist=[]
    newdict={}
    con=sdb.getMSCon()
    res, df=sdb.getDFNew(con, sql)
    if res:
        print(df.head(2))

        for index, row in df.iterrows():
            nsecode=row['nsecode']
            qty=row['qty']
            avg=row['avg']

            sql="select lst,dt from tblcm where sym=%s order by dt desc limit 1"
            lst = sdb.fetchone(con,sql, (nsecode,))
            print(lst)
            if lst:
                lst, dt = lst  # Unpack tuple: lst is price, dt is date
                pl=(lst-avg)*qty
                plper=((lst-avg)/avg)*100 if avg!=0 else 0
                plper=round(plper,2)
                newdict={
                    'nsecode': nsecode,
                    'qty': qty,
                    'avg': avg,
                    'lst': lst,
                    'dt': dt,
                    'pl': pl,
                    'plper': plper
                }
                newlist.append(newdict)
        newdf=pd.DataFrame(newlist)
        #print(newdf)
        dt=pd.Timestamp.now().strftime("%Y%m%d")
        fl=f"temp/pf_analysis{dt}.csv"
        print("Saving to:", fl)
        newdf.to_csv(fl, index=False)
    con.close()
    return newdf

def getw3html(df):
    import pandas as pd

    # Basic validation
    required = {"pl", "plper"}
    missing = required - set(df.columns)
    if missing:
        raise ValueError(f"Missing required columns: {', '.join(sorted(missing))}")

    # Totals / summaries
    totalpl = df["pl"].sum()
    totalplper = df["plper"].mean()

    totalpl_str = f"{totalpl:,.2f}"
    totalplper_str = f"{totalplper:,.2f}"

    # Build styled HTML table
    # - Use .hide(axis="index") (newer pandas) instead of hide_index()
    # - Format numbers
    # - Right-align only the numeric columns (no global left-align that overrides this)
    styled = (
        df.style
          .format({"pl": "{:,.2f}", "plper": "{:,.2f}%"})
          .hide(axis="index")
          .set_table_attributes('class="w3-table-all w3-hoverable" id="portfolio-table"')
          .set_properties(subset=["pl", "plper"], **{"text-align": "right"})
    )
    html_table = styled.to_html()

    html = f"""
    <html>
    <head>
        <meta charset="utf-8">
        <title>Portfolio Analysis</title>
        <link rel="stylesheet" href="https://www.w3schools.com/w3css/4/w3.css">
        <style>
            /* Keep layout responsive without fighting Styler's per-column CSS */
            .container {{
                max-width: 1000px;
                margin: 30px auto;
            }}
            .summary p {{
                margin: 0.25rem 0;
            }}
            /* Optional: tighter cell padding for readability */
            #portfolio-table td, #portfolio-table th {{
                padding: 8px 10px;
                vertical-align: middle;
            }}
        </style>
    </head>
    <body>
        <div class="w3-container w3-card-4 w3-light-grey container">
            <h2 class="w3-center">Portfolio Analysis</h2>
            <div class="summary w3-padding">
                <p><b>Total P/L:</b> {totalpl_str}</p>
                <p><b>Average P/L %:</b> {totalplper_str}%</p>
            </div>
            {html_table}
        </div>
    </body>
    </html>
    """
    return html

if __name__ == "__main__":
    import sys
    argv=sys.argv
    print(argv)
    if len(argv) == 1:
        #importpf()
        analyzpf()

    if len(argv) > 1:
        if argv[1]=="web":
            from flask import Flask, request, jsonify,make_response
            from flask_cors import CORS
            import srv_db as sdb, pandas as pd
            app = Flask(__name__)
            CORS(app)

            @app.route('/', methods=['GET'])
            def get_data():
                # Your logic to retrieve data
                analyzpf()
                from datetime import datetime
                dt = datetime.now().strftime("%Y%m%d")
                fl = f"temp/pf_analysis{dt}.csv"
                df = pd.read_csv(fl)
                html = getw3html(df)
                return html
            @app.route('/pf1', methods=['GET'])
            def get_portfolio():
                df = analyzpf()
                resp = make_response(jsonify(df), 200)
                resp.headers["Content-Type"] = "application/json"
                return resp



            app.run(host='0.0.0.0', port=5000,debug=True)