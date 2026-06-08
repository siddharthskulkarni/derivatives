from __future__ import annotations

import math
from typing import Literal

from scipy.stats import norm

OptionSide = Literal["call", "put"]


def _validate_inputs(S: float, K: float, T: float, sigma: float) -> None:
    if S <= 0 or K <= 0:
        raise ValueError("Spot and strike must be positive.")
    if T < 0:
        raise ValueError("Time to expiry must be non-negative.")
    if sigma < 0:
        raise ValueError("Volatility must be non-negative.")


def d1_d2(
    S: float,
    K: float,
    T: float,
    r: float,
    sigma: float,
    q: float = 0.0,
) -> tuple[float, float]:
    _validate_inputs(S, K, T, sigma)
    if T == 0.0 or sigma == 0.0:
        return (math.inf if S >= K else -math.inf, math.inf if S >= K else -math.inf)
    sqrt_t = math.sqrt(T)
    d1 = (math.log(S / K) + (r - q + 0.5 * sigma * sigma) * T) / (sigma * sqrt_t)
    d2 = d1 - sigma * sqrt_t
    return d1, d2


def black_scholes_price(
    option_type: OptionSide,
    S: float,
    K: float,
    T: float,
    r: float,
    sigma: float,
    q: float = 0.0,
) -> float:
    """European Black-Scholes price."""
    _validate_inputs(S, K, T, sigma)
    if T == 0.0:
        intrinsic = max(S - K, 0.0) if option_type == "call" else max(K - S, 0.0)
        return intrinsic
    if sigma == 0.0:
        forward = S * math.exp((r - q) * T)
        if option_type == "call":
            return math.exp(-r * T) * max(forward - K, 0.0)
        return math.exp(-r * T) * max(K - forward, 0.0)

    d1, d2 = d1_d2(S, K, T, r, sigma, q=q)
    disc = math.exp(-r * T)
    growth = math.exp(-q * T)
    if option_type == "call":
        return growth * S * norm.cdf(d1) - disc * K * norm.cdf(d2)
    return disc * K * norm.cdf(-d2) - growth * S * norm.cdf(-d1)
