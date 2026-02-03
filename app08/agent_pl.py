import os
import pandas as pd


pd.set_option("display.max_rows", None)
pd.set_option("display.max_columns", None)
pd.set_option("display.width", 0)


def load_df(fl, st=None):
    print(f"fl={fl}")
    print(f"st={st}")

    ext = os.path.splitext(str(fl).lower())[1]
    if ext in [".xlsx"]:
        df = pd.read_excel(fl, sheet_name=st, engine="openpyxl")
    elif ext in [".xls"]:
        df = pd.read_excel(fl, sheet_name=st, engine="xlrd")
    elif ext == ".csv":
        df = pd.read_csv(fl)
    else:
        raise ValueError(f"Unsupported file type: {ext}")

    return df


def profile_df(df, sample_rows=5):
    print("\n--- shape ---")
    print(df.shape)

    print("\n--- dtypes ---")
    print(df.dtypes)

    print("\n--- info ---")
    df.info()

    print(f"\n--- sample (head {sample_rows}) ---")
    print(df.head(sample_rows))


def daywise_premium_summary(df):
    df = df.copy()
    df["Trade Date"] = pd.to_datetime(df["Trade Date"]).dt.date

    # Premium collected on Sell, premium paid on Buy
    df["prem_collected"] = df["Value"].where(df["Action"].str.lower() == "sell", 0.0)
    df["prem_paid"] = df["Value"].where(df["Action"].str.lower() == "buy", 0.0)
    df["net_premium"] = df["prem_collected"] - df["prem_paid"]

    per_contract = (
        df.groupby(["Trade Date", "Contract Descriptor"], as_index=False)[
            ["prem_collected", "prem_paid", "net_premium"]
        ]
        .sum()
        .sort_values(["Trade Date", "Contract Descriptor"])
    )

    per_day = (
        df.groupby("Trade Date", as_index=False)[
            ["prem_collected", "prem_paid", "net_premium"]
        ]
        .sum()
        .sort_values("Trade Date")
    )

    return per_contract, per_day


def contractwise_premium_summary(df):
    df = df.copy()
    df["Trade Date"] = pd.to_datetime(df["Trade Date"]).dt.date
    df["prem_collected"] = df["Value"].where(df["Action"].str.lower() == "sell", 0.0)
    df["prem_paid"] = df["Value"].where(df["Action"].str.lower() == "buy", 0.0)
    df["net_premium"] = df["prem_collected"] - df["prem_paid"]

    first_trade_date = (
        df.groupby("Contract Descriptor", as_index=False)["Trade Date"]
        .min()
        .rename(columns={"Trade Date": "First Trade Date"})
    )

    df = df.merge(first_trade_date, on="Contract Descriptor", how="left")

    per_contract = (
        df.groupby(["First Trade Date", "Contract Descriptor"], as_index=False)[
            ["prem_collected", "prem_paid", "net_premium"]
        ]
        .sum()
        .sort_values(["First Trade Date", "Contract Descriptor"])
    )
    return per_contract


fl = r"C:\Users\Hp\ramsc-od\OneDrive\ADocs\Trading\OptionTradeAnalysis.xlsx"
st = "Sheet1"
PROFILE = False

df = load_df(fl, st)
if PROFILE:
    profile_df(df)
    
per_contract, per_day = daywise_premium_summary(df)
contract_totals = contractwise_premium_summary(df)

print("\n--- day-wise premium by contract ---")
print(per_contract)

print("\n--- day-wise net premium (EOD) ---")
print(per_day)

print("\n--- contract-wise premium (all days) ---")
print(contract_totals)

grand_total = per_day[["prem_collected", "prem_paid", "net_premium"]].sum()
print("\n--- grand total ---")
print(grand_total)
