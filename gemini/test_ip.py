import socket
import requests
###
# 1. Local Windows/LAN adapter IP chosen for api.icicidirect.com
with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
    s.connect(("api.icicidirect.com", 443))
    local_ip = s.getsockname()[0]

# 2. Public IPv4 (what ICICI Breeze API static IP whitelisting checks)
public_ipv4 = requests.get("https://api.ipify.org", timeout=5).text.strip()

# 3. Actual default outbound IP (will show IPv6 if your ISP/Windows prefers IPv6)
public_default = requests.get("https://ifconfig.me/ip", timeout=5).text.strip()

print(f"Local interface IP : {local_ip}")
print(f"Public IPv4        : {public_ipv4}")
print(f"Public IP (actual) : {public_default}")