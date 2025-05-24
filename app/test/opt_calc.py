import math
from scipy.stats import norm

# Black-Scholes formula for European Call
def black_scholes_call(S, K, T, r, sigma, q):
    d1 = (math.log(S / K) + (r - q + 0.5 * sigma ** 2) * T) / (sigma * math.sqrt(T))
    d2 = d1 - sigma * math.sqrt(T)
    call_price = S * math.exp(-q * T) * norm.cdf(d1) - K * math.exp(-r * T) * norm.cdf(d2)
    return call_price

# Vega: derivative of option price w.r.t. volatility
def vega(S, K, T, r, sigma, q):
    d1 = (math.log(S / K) + (r - q + 0.5 * sigma ** 2) * T) / (sigma * math.sqrt(T))
    return S * math.exp(-q * T) * norm.pdf(d1) * math.sqrt(T)

# Implied volatility calculation using Newton-Raphson
def implied_volatility_call(C_market, S, K, T_days, r_percent, q_percent, initial_guess=0.2, tol=1e-6, max_iter=100):
    T = T_days / 365  # convert days to years
    r = r_percent / 100
    q = q_percent / 100
    sigma = initial_guess

    for _ in range(max_iter):
        price = black_scholes_call(S, K, T, r, sigma, q)
        v = vega(S, K, T, r, sigma, q)
        diff = price - C_market
        if abs(diff) < tol:
            return sigma * 100  # return in percentage
        sigma -= diff / v  # Newton-Raphson update

    return sigma * 100  # return last estimate if convergence fails

# Example usage with your values
option_price = 450.0
stock_price = 22535.85
strike_price = 22400
days_to_expiry = 9
interest_rate = 12.0
dividend_yield = 25.0

iv = implied_volatility_call(option_price, stock_price, strike_price, days_to_expiry, interest_rate, dividend_yield)
print(f"Implied Volatility: {iv:.2f}%")
