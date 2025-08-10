from flask import Flask, render_template, request
import srv_breeze as sb
from datetime import datetime, timedelta, timezone
import os
import json
import re

app = Flask(__name__)
isec = sb.getBreezeKey('icRax')


def parse_iso(dt_str):
    """Parses an ISO 8601 string into a datetime object."""
    try:
        return datetime.fromisoformat(dt_str.replace("Z", "+00:00"))
    except (ValueError, TypeError):
        return None


def last_thursday_of_month(year, month):
    """Calculates the date of the last Thursday of a given month."""
    if month == 12:
        next_month_start = datetime(year + 1, 1, 1)
    else:
        next_month_start = datetime(year, month + 1, 1)
    last_day_of_month = next_month_start - timedelta(days=1)

    offset = (last_day_of_month.weekday() - 3) % 7
    return (last_day_of_month - timedelta(days=offset)).date()


def all_thursdays_of_month(year, month):
    """Finds all Thursday dates in a given month."""
    thursdays = []
    d = datetime(year, month, 1)
    # Find the first Thursday
    while d.weekday() != 3:
        d += timedelta(days=1)
    # Add all subsequent Thursdays in the month
    while d.month == month:
        thursdays.append(d.date())
        d += timedelta(days=7)
    return thursdays


def label_expiries(expiry_list):
    """Labels expiry dates as 'Weekly' or 'Monthly' and sorts them."""
    labelled = []
    for exp_str in expiry_list:
        dt = parse_iso(exp_str)
        if not dt:
            continue

        last_thu = last_thursday_of_month(dt.year, dt.month)
        label = "Monthly" if dt.date() == last_thu else "Weekly"

        labelled.append((exp_str, f"{dt.date()} ({label})", dt))

    labelled.sort(key=lambda x: x[2])
    return labelled


def map_api_fields(option, expiry):
    """Maps API response fields to a simplified dictionary for the template."""
    if not option:
        return None
    return {
        'strike': option.get('strike_price', ''),
        'openInterest': option.get('open_interest', ''),
        'changeInOI': option.get('chnge_oi', ''),
        'volume': option.get('total_quantity_traded', ''),
        'lastPrice': option.get('ltp', ''),
        'impliedVolatility': option.get('iv', ''),
        'bidprice': option.get('best_bid_price', ''),
        'askprice': option.get('best_offer_price', ''),
        'ltt': option.get('ltt', ''),
        'expiry': expiry
    }


def merge_and_map(call_data, put_data, expiry):
    """Merge call and put option chain data into a unified list for the template."""
    # Debug logging to check what API returned (optional)
    print("DEBUG: call_data =", call_data)
    print("DEBUG: put_data  =", put_data)

    # Always produce lists, never None
    if isinstance(call_data, dict):
        call_list = call_data.get("Success") or []
    elif isinstance(call_data, list):
        call_list = call_data
    else:
        call_list = []

    if isinstance(put_data, dict):
        put_list = put_data.get("Success") or []
    elif isinstance(put_data, list):
        put_list = put_data
    else:
        put_list = []

    fetched_time = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
    lot_size = 75  # Default lot size

    # Calculate days to expiry
    try:
        expiry_dt = datetime.fromisoformat(expiry.replace('Z', '+00:00'))
    except Exception:
        expiry_dt = None
    today = datetime.now().date()
    dtoe = (expiry_dt.date() - today).days if expiry_dt else ''

    merged = {}

    for c in call_list:
        strike = c.get('strike_price')
        if strike is None:
            continue
        call_fields = map_api_fields(c, expiry)
        call_fields['lft'] = fetched_time
        call_fields['lot'] = lot_size
        call_fields['prem'] = lot_size * float(call_fields.get('lastPrice', 0) or 0)
        call_fields['dtoe'] = dtoe
        call_fields['ppd'] = round(call_fields['prem'] / dtoe, 2) if dtoe and dtoe > 0 else ''
        merged.setdefault(strike, {})['call'] = call_fields
        merged[strike]['strike'] = strike

    for p in put_list:
        strike = p.get('strike_price')
        if strike is None:
            continue
        put_fields = map_api_fields(p, expiry)
        put_fields['lft'] = fetched_time
        put_fields['lot'] = lot_size
        put_fields['prem'] = lot_size * float(put_fields.get('lastPrice', 0) or 0)
        put_fields['dtoe'] = dtoe
        merged.setdefault(strike, {})['put'] = put_fields
        merged[strike]['strike'] = strike

    # Return sorted list by strike
    return [merged[k] for k in sorted(merged.keys(), key=lambda x: float(x))]


def safe_filename(s):
    """Creates a safe filename string by replacing invalid characters."""
    return re.sub(r'[\\/*?:"<>|]', '_', s)


@app.route('/', methods=['GET'])
def display_option_chain():
    stock_code = "NIFTY"
    exchange_code = "NFO"
    product_type = "options"

    # Generate expiry list
    today = datetime.utcnow()
    expiry_dates_raw = []
    for month_offset in range(3):
        current_date = today + timedelta(days=month_offset * 30)
        year, month = current_date.year, current_date.month
        thursdays = all_thursdays_of_month(year, month)
        for thu in thursdays:
            expiry_str = f"{thu.isoformat()}T06:00:00.000Z"
            if expiry_str not in expiry_dates_raw:
                expiry_dates_raw.append(expiry_str)

    labelled_expiries = label_expiries(expiry_dates_raw)
    
    # Filter for future expiries
    now_utc = datetime.now(timezone.utc)
    future_expiries = [(exp_iso, label, dt) for exp_iso, label, dt in labelled_expiries if dt > now_utc]

    # Determine default expiry
    default_expiry = ""
    if future_expiries:
        weekly_expiries = [e for e in future_expiries if "Weekly" in e[1]]
        default_expiry = weekly_expiries[0][0] if weekly_expiries else future_expiries[0][0]

    selected_expiry = request.args.get('expiry', default_expiry)
    go_refresh = request.args.get('go_refresh')
    active_only = request.args.get('active_only')

    option_chain = []
    strike_details = None

    if selected_expiry:
        safe_expiry_str = safe_filename(selected_expiry)
        cache_file = f"option_chain_{stock_code}_{safe_expiry_str}.json"

        if go_refresh == "1" or not os.path.exists(cache_file):
            call_data = isec.get_option_chain_quotes(
                stock_code=stock_code, exchange_code=exchange_code,
                product_type=product_type, expiry_date=selected_expiry,
                right="call", strike_price=""
            )
            put_data = isec.get_option_chain_quotes(
                stock_code=stock_code, exchange_code=exchange_code,
                product_type=product_type, expiry_date=selected_expiry,
                right="put", strike_price=""
            )
            option_chain = merge_and_map(call_data, put_data, selected_expiry)
            with open(cache_file, "w", encoding="utf-8") as f:
                json.dump(option_chain, f)
        else:
            with open(cache_file, "r", encoding="utf-8") as f:
                option_chain = json.load(f)

        # **Primary Filter: Remove rows where LTT is blank**
        ltt_filtered_chain = []
        for row in option_chain:
            new_row = {'strike': row['strike']}
            # Keep call only if LTT exists
            if row.get('call') and row['call'].get('ltt'):
                new_row['call'] = row['call']
            # Keep put only if LTT exists
            if row.get('put') and row['put'].get('ltt'):
                new_row['put'] = row['put']
            # Add row back if it still has a call or a put
            if 'call' in new_row or 'put' in new_row:
                ltt_filtered_chain.append(new_row)
        option_chain = ltt_filtered_chain

        # **Secondary Filter: Filter for "active" strikes if requested**
        if active_only == '1':
            active_filtered_chain = []
            for row in option_chain:
                is_active = False
                for opt_type in ['call', 'put']:
                    if row.get(opt_type):
                        try:
                            oi = float(row[opt_type].get('openInterest', 0))
                            chg_oi = float(row[opt_type].get('changeInOI', 0))
                            if oi > 0 and chg_oi > 0:
                                is_active = True
                                break 
                        except (ValueError, TypeError):
                            continue
                if is_active:
                    active_filtered_chain.append(row)
            option_chain = active_filtered_chain

        selected_strike = request.args.get('strike')
        if selected_strike:
            for item in option_chain:
                if str(item.get('strike')) == str(selected_strike):
                    strike_details = item
                    break
    
    return render_template(
        'option_chain.html',
        expiry_dates=future_expiries,
        selected_expiry=selected_expiry,
        option_chain=option_chain,
        stock_code=stock_code,
        strike_details=strike_details,
        active_only=active_only
    )

if __name__ == '__main__':
    app.run(debug=True)