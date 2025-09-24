import sqlite3
import agent_config as ac
import pandas as pd

# --- Example usage ---
if __name__ == "__main__":
    # Start tracking
    start_time = ac.start_tracker("Starting ATH Tracker")

    # Load DB
    dhan_db = ac.temp_dir + "dhan.db"
    conn = sqlite3.connect(dhan_db)

    # Load data
    qry = "SELECT sym, cls, dt FROM tbldhan ORDER BY sym, dt"
    df = pd.read_sql_query(qry, conn)

    # Convert 'dt' to datetime
    df['date'] = pd.to_datetime(df['dt'])

    # Load Nifty 500 symbols
    nifty500_df = pd.read_csv("C:\\Users\\rcpro\\OneDrive\\Data\\master\\ind_nifty500list.csv")
    nifty500_syms = nifty500_df['Symbol'].tolist()

    # Filter only Nifty 500 symbols
    df = df[df['sym'].isin(nifty500_syms)].reset_index(drop=True)

    # Process each symbol
    results = []
    for sym, group in df.groupby('sym'):
        group = group.sort_values('date').reset_index(drop=True)
        last_close = group['cls'].iloc[-1]
        max_close = group['cls'].max()

        if last_close == max_close:
            results.append({'sym': sym, 'status': 'All-Time High', 'days_since_higher': 0})
        else:
            # Find the most recent date when close was higher than today
            higher_past = group[group['cls'] > last_close]
            if not higher_past.empty:
                last_higher_date = higher_past['date'].iloc[-1]
                today = group['date'].iloc[-1]
                days_since = (today - last_higher_date).days
                results.append({'sym': sym, 'status': f'{days_since}-Day High', 'days_since_higher': days_since})
            else:
                results.append({'sym': sym, 'status': 'Unexpected', 'days_since_higher': None})

    # Convert to DataFrame for output or further analysis
    results_df = pd.DataFrame(results)

    # End tracking
    end_time = ac.end_tracker(start_time, "Ending ATH Tracker")

    # Save output
    pd.set_option("display.max_rows", None)
    results_df.to_csv(ac.temp_dir + "ath_results.csv", index=False)
    print("✅ ATH results saved to ath_results.csv")
