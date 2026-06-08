from __future__ import annotations

from datetime import date
from typing import Any

from derivatives.charts.greeks import greeks_by_strike_figure, greeks_heatmap_figure
from derivatives.charts.pricing import bs_price_vs_market_figure
from derivatives.charts.volatility import garch_forecast_figure, realized_vs_garch_figure
from derivatives.dashboards.dash._common import require_dash
from derivatives.data.types import OptionChain, StockHistory
from derivatives.models.garch import GarchFitResult, fit_garch
from derivatives.models.pipeline import PricedOptionChain


def _portfolio_greeks(priced: PricedOptionChain) -> dict[str, float]:
    totals = {"delta": 0.0, "gamma": 0.0, "theta": 0.0, "vega": 0.0, "rho": 0.0}
    for row in priced.priced:
        totals["delta"] += row.greeks.delta
        totals["gamma"] += row.greeks.gamma
        totals["theta"] += row.greeks.theta
        totals["vega"] += row.greeks.vega
        totals["rho"] += row.greeks.rho
    return totals


def _expiration_options(chain: OptionChain) -> list[date]:
    return sorted({c.expiration for c in chain.contracts})


def create_risk_monitor_app(
    priced: PricedOptionChain,
    chain: OptionChain,
    stock: StockHistory,
    *,
    garch_fit: GarchFitResult | None = None,
    use_jupyter: bool = False,
) -> Any:
    """Dash app for portfolio greeks, GARCH vol, and pricing diagnostics."""
    DashClass, dcc, html, Input, Output = require_dash(use_jupyter=use_jupyter)
    fit = garch_fit or fit_garch(stock)
    expirations = _expiration_options(chain)
    default_exp = expirations[0].isoformat() if expirations else ""

    app = DashClass(__name__)
    app.title = "Derivatives Risk Monitor"

    totals = _portfolio_greeks(priced)
    garch_text = (
        f"GARCH σ: {priced.garch_sigma:.2%}" if priced.garch_sigma else "GARCH σ: n/a"
    )
    exp_options = [{"label": e.isoformat(), "value": e.isoformat()} for e in expirations]
    card_style = {"marginRight": "1.5rem"}
    app.layout = html.Div(
        [
            html.H1(f"{chain.underlying} Risk Monitor"),
            html.Div(
                [
                    html.Div(f"Spot: {chain.spot:.2f}", style=card_style),
                    html.Div(garch_text, style=card_style),
                    html.Div(f"Portfolio Δ: {totals['delta']:.2f}", style=card_style),
                    html.Div(f"Portfolio Γ: {totals['gamma']:.4f}", style=card_style),
                    html.Div(f"Portfolio Θ: {totals['theta']:.2f}", style=card_style),
                    html.Div(f"Portfolio ν: {totals['vega']:.2f}"),
                ],
                style={"display": "flex", "flexWrap": "wrap", "padding": "0 1rem"},
            ),
            html.Div(
                [
                    html.Label("Greek"),
                    dcc.Dropdown(
                        id="greek-select",
                        options=[
                            {"label": g.title(), "value": g}
                            for g in ("delta", "gamma", "theta", "vega", "rho")
                        ],
                        value="delta",
                        clearable=False,
                    ),
                    html.Label("Expiration"),
                    dcc.Dropdown(
                        id="expiration-select",
                        options=exp_options,
                        value=default_exp,
                        clearable=False,
                    ),
                ],
                style={"width": "240px", "padding": "1rem"},
            ),
            dcc.Graph(id="greeks-strike-graph"),
            dcc.Graph(id="greeks-heatmap-graph"),
            dcc.Graph(id="pricing-graph"),
            dcc.Graph(id="garch-realized-graph"),
            dcc.Graph(id="garch-forecast-graph"),
        ]
    )

    @app.callback(
        [
            Output("greeks-strike-graph", "figure"),
            Output("greeks-heatmap-graph", "figure"),
            Output("pricing-graph", "figure"),
            Output("garch-realized-graph", "figure"),
            Output("garch-forecast-graph", "figure"),
        ],
        [
            Input("greek-select", "value"),
            Input("expiration-select", "value"),
        ],
    )
    def _update(greek: str, expiration_value: str):
        exp = date.fromisoformat(expiration_value) if expiration_value else None
        return (
            greeks_by_strike_figure(priced, chain, greek=greek, expiration=exp),
            greeks_heatmap_figure(priced, chain, greek=greek),
            bs_price_vs_market_figure(priced, chain),
            realized_vs_garch_figure(stock, fit),
            garch_forecast_figure(fit),
        )

    return app


def create_jupyter_risk_monitor_app(
    priced: PricedOptionChain,
    chain: OptionChain,
    stock: StockHistory,
    *,
    garch_fit: GarchFitResult | None = None,
) -> Any:
    return create_risk_monitor_app(
        priced,
        chain,
        stock,
        garch_fit=garch_fit,
        use_jupyter=True,
    )
