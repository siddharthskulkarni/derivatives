from __future__ import annotations

import math
from dataclasses import dataclass
from datetime import date

import numpy as np

from derivatives.data.types import StockHistory

TRADING_DAYS = 252


@dataclass(frozen=True)
class GarchFitResult:
    ticker: str
    as_of: date
    omega: float
    alpha: float
    beta: float
    last_return: float
    last_variance: float

    @property
    def persistence(self) -> float:
        return self.alpha + self.beta


def _log_returns(history: StockHistory) -> np.ndarray:
    closes = np.array([bar.close for bar in history.bars], dtype=float)
    if closes.size < 2:
        raise ValueError("Need at least two price observations for GARCH.")
    return np.diff(np.log(closes))


def fit_garch(history: StockHistory, *, rescale: bool = True) -> GarchFitResult:
    """Fit GARCH(1,1) to daily log returns."""
    try:
        from arch import arch_model
    except ImportError as e:  # pragma: no cover
        raise ImportError("arch is required (install derivatives[models]).") from e

    returns = _log_returns(history)
    scaled = returns * 100.0 if rescale else returns
    model = arch_model(scaled, vol="Garch", p=1, q=1, rescale=False)
    result = model.fit(disp="off")
    params = result.params
    omega = float(params["omega"])
    alpha = float(params["alpha[1]"])
    beta = float(params["beta[1]"])
    variance = float(result.conditional_volatility[-1] ** 2)
    if rescale:
        variance /= 100.0**2
    return GarchFitResult(
        ticker=history.ticker,
        as_of=history.as_of,
        omega=omega / 100.0**2 if rescale else omega,
        alpha=alpha,
        beta=beta,
        last_return=float(returns[-1]),
        last_variance=variance,
    )


def forecast_volatility(fit: GarchFitResult, *, horizon: int = 1) -> float:
    """Forecast annualized volatility over ``horizon`` trading days."""
    if horizon < 1:
        raise ValueError("horizon must be >= 1.")

    var = fit.last_variance
    for _ in range(horizon):
        var = fit.omega + fit.alpha * (fit.last_return**2) + fit.beta * var
    daily_sigma = math.sqrt(max(var, 0.0))
    return daily_sigma * math.sqrt(TRADING_DAYS)
