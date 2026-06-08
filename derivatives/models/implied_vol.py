from __future__ import annotations

from scipy.optimize import brentq

from derivatives.data.types import ContractType
from derivatives.models.black_scholes import black_scholes_price


def implied_volatility(
    option_type: ContractType,
    market_price: float,
    S: float,
    K: float,
    T: float,
    r: float,
    q: float = 0.0,
    *,
    vol_lower: float = 1e-6,
    vol_upper: float = 5.0,
) -> float | None:
    """Invert Black-Scholes price to implied volatility; None if no root in bracket."""
    if market_price <= 0 or T <= 0 or S <= 0 or K <= 0:
        return None

    intrinsic = max(S - K, 0.0) if option_type == "call" else max(K - S, 0.0)
    if market_price < intrinsic * 0.99:
        return None

    def objective(sigma: float) -> float:
        return black_scholes_price(option_type, S, K, T, r, sigma, q=q) - market_price

    low = black_scholes_price(option_type, S, K, T, r, vol_lower, q=q)
    high = black_scholes_price(option_type, S, K, T, r, vol_upper, q=q)
    if not (low <= market_price <= high):
        return None

    try:
        return float(brentq(objective, vol_lower, vol_upper, maxiter=200))
    except ValueError:
        return None
