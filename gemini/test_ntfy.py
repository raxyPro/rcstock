import requests

TOPIC = "rcstock_ram_alerts_9921"

response = requests.post(
    f"https://ntfy.sh/{TOPIC}",
    data=(
        "Test Alert: RELIANCE Paper Buy Triggered\n"
        "Entry: ₹1,375.00 | Qty: 89 | SL: ₹1,325.00 | T1: ₹1,440.00"
    ).encode("utf-8"),
    headers={
        "Title": "rcstock Alert Test",
        "Priority": "high",
        "Tags": "white_check_mark,chart_with_upwards_trend",
    },
    timeout=10,
)

print("Status:", response.status_code)
print("Response:", response.text)