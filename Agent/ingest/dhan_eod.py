# --- bootstrap: Agent root on sys.path, .env loaded, rcstock/libs importable ---
import os as _os, sys as _sys
_sys.path.insert(0, _os.path.abspath(_os.path.join(_os.path.dirname(__file__), "..")))
import agent_env  # noqa: E402
# -------------------------------------------------------------------------------
#begin load configurations
import os,time

import srv_config as ac
from datetime import date

cfg = ac.get_config()
master_data = cfg['datafiles'] + "\\master\\"
dhan_data = cfg['datafiles'] + "\\dhan\\"

tdt_raw, pdt_raw = ac.getTradeDates()

# Normalize to date objects
tdt = tdt_raw.date() if hasattr(tdt_raw, "date") else tdt_raw
pdt = pdt_raw.date() if hasattr(pdt_raw, "date") else pdt_raw
today = date.today()

if tdt > today:
    trade_date = pdt
    var = "Provided trade date {} is in the future vs today {} so using previous trade date {}".format(
        tdt.strftime('%Y-%m-%d'),
        today.strftime('%Y-%m-%d'),
        trade_date.strftime('%Y-%m-%d')
    )
elif tdt == today:
    trade_date = tdt
    var = "Latest Trade Date is {}".format(trade_date.strftime('%Y-%m-%d'))
    if time.localtime().tm_hour < 18:
        trade_date = pdt
        var += " and time is before 6PM so eod is pdt {}".format(trade_date.strftime('%Y-%m-%d'))
else:  # tdt < today
    trade_date = tdt
    var = "Provided trade date {} is before today {} so using provided trade date {}".format(
        tdt.strftime('%Y-%m-%d'),
        today.strftime('%Y-%m-%d'),
        trade_date.strftime('%Y-%m-%d')
    )

print(var)
#exit(1)
#end load configuration

import pandas as pd
from datetime import datetime, timedelta
from dhanhq import dhanhq
import re
import pymysql

access_token = os.getenv("DHAN_ACCESS_TOKEN")
client_id = os.getenv("DHAN_CLIENT_ID")
dhan = dhanhq(client_id,access_token)

#setting up procedurs
def getDailyData(sym,sec_id,from_date,to_date):
    to_date=to_date + timedelta(days=1) #dhan api quirk it does not include the to_date so adding one day
    if 'NIFTY' in   sym:
        exg="IDX_I"
        inst = "INDEX"
    else:
        exg="NSE_EQ"
        inst = "EQUITY"
    print(f"getting data for {sym} id {sec_id} from {from_date} to {to_date} exg {exg} inst {inst}")
    dd=dhan.historical_daily_data(
        security_id=str(sec_id),
        exchange_segment=exg,
        instrument_type=inst,
        expiry_code=0,
        from_date=from_date.strftime('%Y-%m-%d'),
        to_date=to_date.strftime('%Y-%m-%d')
    )
    #print(dd.keys())
    #print(dd)
    data = dd.get('data', None)

    # Return empty DataFrame if no data
    if not data:
        return pd.DataFrame()
    
    
    # If data is a single dict of scalar values, wrap it in a list so pandas can build rows
    if isinstance(data, dict):
        if all(not isinstance(v, (list, tuple, dict, set)) for v in data.values()):
            data = [data]

    df = pd.DataFrame(data)

    # Guard against missing timestamp column
    if 'timestamp' in df.columns:
        df['date'] = [datetime.utcfromtimestamp(ts) for ts in df['timestamp']]
        df["date_ist"] = [datetime.utcfromtimestamp(ts) + timedelta(hours=5, minutes=30) for ts in df["timestamp"]]
    else:
        df['date'] = pd.NaT
        df['date_ist'] = pd.NaT


    return df

#this is to get the security id from symbol


def getSymbolData():
#load symbol files if not already downloaded today. download once a day
    symfileSaved=dhan_data+"symbols_detail.csv"
    download_file=False 
    if os.path.exists(symfileSaved):
        mtime = os.path.getmtime(symfileSaved)
        mdate = datetime.fromtimestamp(mtime).date()
        print(mdate,trade_date)
        
        if (datetime.now().date() - mdate).days < 30:
            print("symbol file is recent, using existing one")
        else:
            print("symbol file is old, downloading new one")
            os.remove(symfileSaved)
            download_file=True
    else:
        print("symbol file not present, downloading new one")
        download_file=True
    if download_file:
        symFileLive=r"https://images.dhan.co/api-data/api-scrip-master-detailed.csv"
        df=pd.read_csv(symFileLive, low_memory=False)
        df.to_csv(symfileSaved,index=False)
    else:
        df=pd.read_csv(symfileSaved, low_memory=False)
    #print(df.head())
    cols=['INSTRUMENT','UNDERLYING_SYMBOL','SYMBOL_NAME','SECURITY_ID']
    symdf = df[
        (
            (
                (df['INSTRUMENT'] == 'EQUITY') & 
                (df['SERIES'] == 'EQ') & 
                (df['EXCH_ID'] == 'NSE')
            ) 
            | 
            (
                (df['INSTRUMENT'] == 'INDEX') & 
                (df['EXCH_ID'] == 'NSE')
            )
        )
    ][cols]
    #print(symdf)
    return symdf

   #do a check whether to proceed with data download
   # logic is that see todays date and see if the last date in dhan download is matches with the date for this purpose use nifty


def main():
    global CHECK_NIFTY_DATA, DOWNLOAD_SYMBOLS, DOWNLOAD_TODAY_MARKET_DATA, LAOD_DHAN_SYMBOL_TO_DB, VERIFY_DATA_INTEGRITY, _, all_stats, conn, cursor, db_config, dd, df, df_stats, e, file_stats, file_symbols, files, fname, fpath, from_date, i, inst, last_date, match, max_date, min_date, missing_syms, out_csv, out_file, prepare_row, row, sec_id, sname, sql, sym, symbol, syms, syms_folder, to_date, vals
    from_date = trade_date - timedelta(days=3650) #10 years
    to_date = trade_date

    CHECK_NIFTY_DATA=False
    if CHECK_NIFTY_DATA:
        #determine last date based on data from dhan
        df=getDailyData('NIFTY',2,from_date,trade_date)
        if df.empty:
            print("no data downloaded for trade date",trade_date)
            exit(0)
        else:
            last_date = None
            last_date = df['date_ist'].max().date()
            print("last date in data is ",last_date)
            #print(df.tail())

    #instead of getting last date from dhan i am setting last date as 11-Sep-25 post that i will get data from nse cmfiles
    last_date = datetime(2025, 9, 12).date()

    #exit(0)

    DOWNLOAD_SYMBOLS=False #just to control the flow of program for debugging purpose otherwise always true
    if DOWNLOAD_SYMBOLS:
        #loading nse500 symbols
        #df=pd.read_csv(master_data+"ind_nifty500list.csv")
        #syms=df['Symbol'].tolist()
        #print(syms)
        #syms.append('NIFTY')
        #syms=['NIFTY','TCS','RELIANCE','HDFCBANK','INFY','ICICIBANK','KOTAKBANK']
        #syms=getSymbolData()
        #syms.to_csv(dhan_data+"symbols_used.csv",index=False)
        syms=pd.read_csv(dhan_data+"symbols_used.csv")
        print(syms.head())
        #exit(1)
        #syms=allsymbols['UNDERLYING_SYMBOL'].unique().tolist()
        print(len(syms))

        to_date=last_date
        print(from_date,last_date )
        for i,row in syms.iterrows():
            sym=row['UNDERLYING_SYMBOL']
            sec_id=str(row['SECURITY_ID'])
            inst=row['INSTRUMENT']
            sname=row['SYMBOL_NAME']
            out_file = dhan_data + f"\\syms\\{sym}_{sec_id}_{from_date.strftime('%Y-%m-%d')}_{to_date.strftime('%Y-%m-%d')}_dhan.csv"
            print(out_file,sym,sec_id,inst,sname)

            if os.path.exists(out_file):
                print(f"{out_file} already exists, skipping.")
                continue
            try:            
                dd=getDailyData(sym,sec_id,from_date,to_date)
                dd.insert(0, 'sym', sym)
                dd.insert(1, 'sec_id', sec_id)
                print(dd.head())
                dd.to_csv(out_file,index=False)
                #exit(1)
                #pass
            except Exception as e:
                print("error:",e)
            time.sleep(2) #to avoid too many requests in short time

    DOWNLOAD_TODAY_MARKET_DATA=False
    if DOWNLOAD_TODAY_MARKET_DATA:
        dhan.marketfeed()

    VERIFY_DATA_INTEGRITY=False
    if VERIFY_DATA_INTEGRITY:
        files=os.listdir(dhan_data+"\\syms\\")
        print("verifying data integrity of downloaded files")
        print(f"total files to verify {len(files)}")
        file_stats = []

        for fname in files:
            if not fname.endswith('_dhan.csv'):
                continue
            # Extract symbol from filename (first part before first underscore)
            match = re.match(r"([^_]+)_\d+_\d{4}-\d{2}-\d{2}_\d{4}-\d{2}-\d{2}_dhan\.csv", fname)
            if not match:
                print(f"Filename {fname} does not match expected pattern, skipping.")
                continue
            symbol = match.group(1)
            fpath = os.path.join(dhan_data, "syms", fname)
            try:
                df = pd.read_csv(fpath, low_memory=False)
                if df.empty or 'date_ist' not in df.columns:
                    print(f"{fname}: No data or missing date_ist column")
                    file_stats.append((symbol, "No Data", 0, None, None))
                    continue
                # Convert date_ist to datetime if not already
                if not pd.api.types.is_datetime64_any_dtype(df['date_ist']):
                    df['date_ist'] = pd.to_datetime(df['date_ist'], errors='coerce')
                min_date = df['date_ist'].min()
                max_date = df['date_ist'].max()
                #print(f"{fname}: {symbol} min_date_ist={min_date} max_date_ist={max_date} rows={len(df)}")
                file_stats.append((symbol, "OK", len(df), min_date, max_date))
            except Exception as e:
                print(f"Error reading {fname}: {e}")
                file_stats.append((symbol, "Error", 0, None, None))
        syms=pd.read_csv(dhan_data+"symbols_used.csv")
        print(syms.head())
        # Check for missing symbols
        file_symbols = set([x[0] for x in file_stats])
        missing_syms = []
        for i,row in syms.iterrows():
            sym=row['UNDERLYING_SYMBOL']
            if sym not in file_symbols:
                missing_syms.append((sym, "Missing", 0, None, None))
        # Combine all stats
        all_stats = file_stats + missing_syms
        # Create DataFrame and save to CSV
        df_stats = pd.DataFrame(all_stats, columns=["symbol", "status", "no_of_records", "from_date", "to_date"])
        out_csv = os.path.join(dhan_data, "syms_data_integrity_report.csv")
        df_stats.to_csv(out_csv, index=False)
        print(f"Data integrity report saved to {out_csv}")

    LAOD_DHAN_SYMBOL_TO_DB=True
    if LAOD_DHAN_SYMBOL_TO_DB:

        # Database connection parameters (update as needed)
        db_config = {
            "host": os.getenv("DB_HOST", "localhost"),
            "user": os.getenv("DB_USER", "rax"),
            "password": os.getenv("DB_PASS"),
            "database": os.getenv("DB_NAME", "stockdata")
                    }

        # Map DataFrame columns to table columns
        def prepare_row(row):
            return (
                row['date_ist'].date() if pd.notnull(row['date_ist']) else None,  # dt
                row['sym'],
                '',  # ss (series, not available)
                row['open'] if 'open' in row else None,
                row['high'] if 'high' in row else None,
                row['low'] if 'low' in row else None,
                row['close'] if 'close' in row else None,
                row['close'] if 'close' in row else None,  # lst (last, use close)
                None,  # pcls (previous close, not available)
                None,  # stlcls (settle close, not available)
                row['volume'] if 'volume' in row else None,
                None,  # tval (turnover value, not available)
                None   # notrn (number of trades, not available)
            )

        # Connect to DB
        conn = pymysql.connect(**db_config)
        cursor = conn.cursor()

        syms_folder = os.path.join(dhan_data, "syms")
        files = [f for f in os.listdir(syms_folder) if f.endswith('_dhan.csv')]
        print(f"Uploading {len(files)} files to tblcm...")

        for fname in files:
            fpath = os.path.join(syms_folder, fname)
            try:
                df = pd.read_csv(fpath, low_memory=False)
                if df.empty or 'date_ist' not in df.columns:
                    print(f"{fname}: No data or missing date_ist column, skipping.")
                    continue
                if not pd.api.types.is_datetime64_any_dtype(df['date_ist']):
                    df['date_ist'] = pd.to_datetime(df['date_ist'], errors='coerce')
                # Insert each row
                for _, row in df.iterrows():
                    vals = prepare_row(row)
                    sql = """
                    INSERT INTO tblcm
                    (dt, sym, ss, opn, hgh, low, cls, lst, pcls, stlcls, tvol, tval, notrn)
                    VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                    ON DUPLICATE KEY UPDATE
                        opn=VALUES(opn), hgh=VALUES(hgh), low=VALUES(low), cls=VALUES(cls),
                        lst=VALUES(lst), tvol=VALUES(tvol)
                """
                    try:
                        cursor.execute(sql, vals)
                    except Exception as e:
                        print(f"Error inserting row for {row.get('sym', '')} {row.get('date_ist', '')}: {e}")
                conn.commit()
                print(f"{fname}: Uploaded {len(df)} rows.")
            except Exception as e:
                print(f"Error processing {fname}: {e}")

        cursor.close()
        conn.close()
        print("Upload complete.")


if __name__ == "__main__":
    main()
