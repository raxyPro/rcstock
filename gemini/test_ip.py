import socket
import urllib.request

# 1. Local outbound interface IP used to reach ICICI Direct
with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
    s.connect(("api.icicidirect.com", 443))
    local_ip = s.getsockname()[0]

# 2. Public IPv4 seen by external HTTPS endpoints (what Breeze API whitelists)
public_ipv4 = urllib.request.urlopen("https://api.ipify.org", timeout=5).read().decode()

# 3. Public IP (IPv6 if your ISP/Windows prefers IPv6 over IPv4)
public_default = urllib.request.urlopen("https://ifconfig.me/ip", timeout=5).read().decode().strip()

print(f"Local interface IP : {local_ip}")
print(f"Public IPv4        : {public_ipv4}")
print(f"Public IP (actual) : {public_default}")