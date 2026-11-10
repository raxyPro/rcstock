import math
from scipy.stats import norm

# Black-Scholes formula for European Call
def black_scholes_call(S, K, T, r, sigma, q):
    d1 = (math.log(S / K) + (r - q + 0.5 * sigma ** 2) * T) / (sigma * math.sqrt(T))
    d2 = d1 - sigma * math.sqrt(T)
    call_price = S * math.exp(-q * T) * norm.cdf(d1) - K * math.exp(-r * T) * norm.cdf(d2)
    return call_price

# Inputs from your image
S = 23000.00         # Spot price
K = 22400.00         # Strike price
T_days = 8           # Time to maturity in days
T = T_days / 365     # Convert to years
r = 12 / 100         # Interest rate
q = 25 / 100         # Dividend yield
sigma = 29.1 / 100   # Volatility

# Compute option price
call_option_price = black_scholes_call(S, K, T, r, sigma, q)
print(f"Call Option Price: ₹{call_option_price:.4f}")
