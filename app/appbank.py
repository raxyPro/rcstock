from flask import Flask, render_template, request
import mysql.connector
import calendar

app = Flask(__name__)

def get_connection():
    return mysql.connector.connect(
        host="localhost",
        user="rax",
        password="512",
        database="rcmain",
        port=3306
    )

@app.route("/", methods=["GET", "POST"])
def index():
    accounts = get_accounts()
    year_months = []
    data = []
    selected_ac = ""
    selected_ym = ""

    if request.method == "POST":
        selected_ac = request.form.get("account")
        selected_ym = request.form.get("year_month")

        # If only account is selected, populate year_months
        if selected_ac and not selected_ym:
            year_months = get_year_months(selected_ac)
        # If both account and year_month are selected, show data
        elif selected_ac and selected_ym:
            year, month = selected_ym.split('-')
            data = get_data(selected_ac, month, year)
            year_months = get_year_months(selected_ac)
    return render_template(
        "bank.html",
        accounts=accounts,
        year_months=year_months,
        data=data,
        selected_ac=selected_ac,
        selected_ym=selected_ym
    )

def get_accounts():
    con = get_connection()
    cursor = con.cursor()
    cursor.execute("SELECT DISTINCT ac FROM tblbank ORDER BY ac")
    accounts = [row[0] for row in cursor.fetchall()]
    cursor.close()
    con.close()
    return accounts

def get_year_months(ac):
    con = get_connection()
    cursor = con.cursor()
    cursor.execute("""
        SELECT DISTINCT YEAR(vdate), MONTH(vdate)
        FROM tblbank
        WHERE ac=%s
        ORDER BY YEAR(vdate) DESC, MONTH(vdate) DESC
    """, (ac,))
    results = cursor.fetchall()
    year_months = []
    for y, m in results:
        label = f"{y}-{calendar.month_abbr[m]}"
        value = f"{y}-{m:02d}"
        year_months.append((value, label))
    cursor.close()
    con.close()
    # Sort by value descending (latest first)
    year_months.sort(reverse=True)
    return year_months

def get_data(ac, month, year):
    con = get_connection()
    cursor = con.cursor(dictionary=True)
    query = """
        SELECT vdate, tdate, tdesc, dc, amt, remark
        FROM tblbank
        WHERE ac=%s AND MONTH(vdate)=%s AND YEAR(vdate)=%s
        ORDER BY vdate
    """
    cursor.execute(query, (ac, month, year))
    rows = cursor.fetchall()
    cursor.close()
    con.close()
    return rows

if __name__ == "__main__":
    app.run(debug=True)