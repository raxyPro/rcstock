#opt=='CE' and (expdt.dt.year == 2025) and (expdt.dt.month == 6) and stk>=25000 and ret>25 and ret< 100 and safe>5 and opn>0

from flask import Flask, request, render_template_string
import pandas as pd
import numpy as np
from datetime import datetime
import srv_nsefo as srvfo
import importlib
import os
from io import StringIO

importlib.reload(srvfo)

app = Flask(__name__)

DEFAULT_QUERY = "opt=='CE' and (expdt.dt.year == 2025) and (expdt.dt.month >= 9) and stk >= 25000 and safe > 10"

@app.route('/', methods=['GET', 'POST'])
def index():
    fl = request.args.get('file', default=r"C:\\Users\\Hp\\OneDrive\\nseZips\\2025\\BhavCopy_NSE_FO_0_0_0_20250526_F_0000.csv")
    query = request.form.get('query', DEFAULT_QUERY)

    if not os.path.exists(fl):
        return f"<h3>File not found: {fl}</h3>"

    df1 = srvfo.getNSEDailyFile(fl)
    df = df1.query("sym=='NIFTY'").copy()

    df['dt'] = pd.to_datetime(df['dt'].astype(str).str.strip(), errors='coerce')
    
    df['expdt'] = pd.to_datetime(df['expdt'].astype(str).str.strip(), errors='coerce')
    td = pd.to_datetime(datetime.today().date())
    df['td'] = td
    df['d_to_e'] = (df['expdt'] - df['td']).dt.days
    df['ppd'] = df['cls'] / df['d_to_e']

    #df['expdt'] = pd.to_datetime(df['expdt']).dt.date
    #df['expdt'] = pd.to_datetime(df['expdt']).dt.strftime('%Y-%m-%d')



    df['safe'] = np.where(
        df['opt'] == 'CE',
        ((df['stk'] - df['cash'] + df['cls']) / df['cash']) * 100,
        np.where(
            df['opt'] == 'PE',
            ((df['cash'] - df['stk'] + df['cls']) / df['cash']) * 100,
            np.nan
        )
    )

    df['prem'] = df['cls'] * 75
    df['margin'] = 150000
    df['ret'] = (df['prem'] / df['margin']) * 100
    df['ret'] = (df['ret'] / df['d_to_e']) * 365

    try:
        df = df.query(query)
        query_error = None
    except Exception as e:
        query_error = str(e)
        df = df.iloc[0:0]  # Empty DataFrame

    df = df.reset_index(drop=True)

    cols = ['sym', 'expdt', 'cash', 'stk', 'opt', 'opn', 'cls']
    cols1 = ['d_to_e', 'ppd', 'safe', 'ret', 'prem', 'margin']

    df[df.select_dtypes(include='number').columns] = df.select_dtypes(include='number').round(2)
    df_view = df[cols + cols1] if not df.empty else pd.DataFrame(columns=cols + cols1)

    # Generate HTML table
    table_headers = ''.join([f"<th>{col}</th>" for col in cols + cols1])
    table_rows = ''.join([
        '<tr>' + ''.join([f'<td>{row[col]}</td>' for col in cols + cols1]) + '</tr>'
        for _, row in df_view.iterrows()
    ])

    html_template = f"""
    <!doctype html>
    <html lang='en'>
    <head>
        <meta charset="utf-8">
        <title>NIFTY Option Screener</title>
        <link rel='stylesheet' href='https://cdn.jsdelivr.net/npm/bootstrap@5.3.0/dist/css/bootstrap.min.css'>
        <link rel="stylesheet" href="https://cdn.datatables.net/1.13.4/css/jquery.dataTables.min.css">
        <script src="https://code.jquery.com/jquery-3.7.1.min.js"></script>
        <script src="https://cdn.datatables.net/1.13.4/js/jquery.dataTables.min.js"></script>
        <script>
            $(document).ready(function () {{
                $('#optionTable').DataTable();
            }});
        </script>
    </head>
    <body class='p-4'>
        <h2>NIFTY Option Screener</h2>
        <p>Showing filtered CE options. You can edit the query below and submit to update results.</p>
        <form method="post" class="mb-3">
            <label for="query" class="form-label"><b>Current Query:</b></label>
            <input type="text" id="query" name="query" class="form-control" value="{query}" style="width:100%">
            <button type="submit" class="btn btn-primary mt-2">Update Query</button>
        </form>
        {"<div class='alert alert-danger'>Query Error: " + query_error + "</div>" if query_error else ""}
        <div class="table-responsive">
            <table id="optionTable" class="table table-striped table-bordered">
                <thead><tr>{table_headers}</tr></thead>
                <tbody>{table_rows}</tbody>
            </table>
        </div>
    </body>
    </html>
    """
    return render_template_string(html_template)

if __name__ == '__main__':
    app.run(debug=True, port=5001)
