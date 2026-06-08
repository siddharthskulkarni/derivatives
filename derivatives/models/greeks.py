from __future__ import annotations

import math
from dataclasses import dataclass

from scipy.stats import norm

from derivatives.data.types import ContractType
from derivatives.models.black_scholes import d1_d2


@dataclass(frozen=True)
class Greeks:
    delta: float
    gamma: float
    theta: float  # per calendar year
    vega: float  # per 1.0 vol (not per 1%)
    rho: float  # per 1.0 rate (not per 1%)


def compute_greeks(
    option_type: ContractType,
    S: float,
    K: float,
    T: float,
    r: float,
    sigma: float,
    q: float = 0.0,
) -> Greeks:
    """Analytical European greeks under Black-Scholes."""
    if T <= 0 or sigma <= 0:
        return Greeks(delta=0.0, gamma=0.0, theta=0.0, vega=0.0, rho=0.0)

    d1, d2 = d1_d2(S, K, T, r, sigma, q=q)
    pdf_d1 = norm.pdf(d1)
    disc = math.exp(-r * T)
    growth = math.exp(-q * T)
    sqrt_t = math.sqrt(T)

    gamma = growth * pdf_d1 / (S * sigma * sqrt_t)
    vega = growth * S * pdf_d1 * sqrt_t

    if option_type == "call":
        delta = growth * norm.cdf(d1)
        theta = (
            -growth * S * pdf_d1 * sigma / (2 * sqrt_t)
            - r * disc * K * norm.cdf(d2)
            + q * growth * S * norm.cdf(d1)
        )
        rho = disc * K * T * norm.cdf(d2)
    else:
        delta = -growth * norm.cdf(-d1)
        theta = (
            -growth * S * pdf_d1 * sigma / (2 * sqrt_t)
            + r * disc * K * norm.cdf(-d2)
            - q * growth * S * norm.cdf(-d1)
        )
        rho = -disc * K * T * norm.cdf(-d2)

    return Greeks(delta=delta, gamma=gamma, theta=theta, vega=vega, rho=rho)
