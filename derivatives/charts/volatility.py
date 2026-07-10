from __future__ import annotations

import math
from typing import Any

import numpy as np

from derivatives.charts._common import empty_figure, require_plotly
from derivatives.data.types import StockHistory
from derivatives.models.garch import GarchFitResult, forecast_volatility


def _log_returns(history: StockHistory) -> np.ndarray:
    closes = np.array([bar.close for bar in history.bars], dtype=float)
    if closes.size < 2:
        return np.array([])
    return np.diff(np.log(closes))


def realized_vs_garch_figure(
    history: StockHistory,
    fit: GarchFitResult,
    *,
    window: int = 21,
) -> Any:
    """Rolling realized vol vs GARCH conditional vol (annualized)."""
    go = require_plotly()
    returns = _log_returns(history)
    if returns.size < window:
        return empty_figure("Realized vs GARCH volatility")

    rolling = []
    dates = []
    bars = history.bars[1:]
    for i in range(window - 1, len(returns)):
        chunk = returns[i - window + 1 : i + 1]
        rolling.append(float(np.std(chunk, ddof=1) * math.sqrt(252)))
        dates.append(bars[i].date)

    cond = fit.last_variance
    alpha, beta = fit.alpha, fit.beta
    omega = fit.omega
    garch_path = []
    for ret in returns[-len(dates) :]:
        cond = omega + alpha * ret**2 + beta * cond
        garch_path.append(math.sqrt(max(cond, 0.0)) * math.sqrt(252))

    fig = go.Figure()
    fig.add_trace(
        go.Scatter(
            x=dates,
            y=rolling,
            mode="lines",
            name=f"Realized ({window}d)",
            line=dict(color="#264653"),
        )
    )
    fig.add_trace(
        go.Scatter(
            x=dates,
            y=garch_path,
            mode="lines",
            name="GARCH conditional",
            line=dict(color="#e76f51", dash="dash"),
        )
    )
    fig.update_layout(
        title=f"{history.symbol} Realized vs GARCH Volatility",
        xaxis_title="Date",
        yaxis_title="Annualized volatility",
        yaxis_tickformat=".1%",
        template="plotly_white",
    )
    return fig


def garch_forecast_figure(
    fit: GarchFitResult,
    *,
    horizon: int = 30,
) -> Any:
    """Project GARCH variance forward and annualize."""
    go = require_plotly()
    if horizon < 1:
        return empty_figure("GARCH forecast")

    var = fit.last_variance
    forecasts = []
    for _ in range(1, horizon + 1):
        var = fit.omega + fit.alpha * (fit.last_return**2) + fit.beta * var
        forecasts.append(math.sqrt(max(var, 0.0)) * math.sqrt(252))

    fig = go.Figure(
        data=[
            go.Scatter(
                x=list(range(1, horizon + 1)),
                y=forecasts,
                mode="lines+markers",
                name="GARCH forecast",
                line=dict(color="#2a9d8f"),
            )
        ]
    )
    fig.update_layout(
        title=f"{fit.ticker} GARCH Volatility Forecast",
        xaxis_title="Horizon (trading days)",
        yaxis_title="Annualized volatility",
        yaxis_tickformat=".1%",
        template="plotly_white",
    )
    return fig


def garch_forecast_sigma(fit: GarchFitResult, *, horizon: int = 1) -> float:
    """Convenience wrapper used by dashboards."""
    return forecast_volatility(fit, horizon=horizon)
