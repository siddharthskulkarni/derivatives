from __future__ import annotations

from typing import Any

from derivatives.charts._common import empty_figure, require_plotly
from derivatives.data.types import OptionChain
from derivatives.models.pipeline import PricedOptionChain


def bs_price_vs_market_figure(
    priced: PricedOptionChain,
    chain: OptionChain,
) -> Any:
    """Scatter of Black-Scholes model price vs market close."""
    go = require_plotly()
    if not priced.priced:
        return empty_figure("BS price vs market")

    labels = []
    market = []
    model = []
    for row in priced.priced:
        market.append(row.market_price)
        model.append(row.model_price)
        labels.append(row.contract_ticker)

    max_px = max(max(market), max(model)) * 1.1
    fig = go.Figure()
    fig.add_trace(
        go.Scatter(
            x=market,
            y=model,
            mode="markers",
            text=labels,
            name="Contracts",
            marker=dict(size=9, color="#f4a261"),
        )
    )
    fig.add_trace(
        go.Scatter(
            x=[0, max_px],
            y=[0, max_px],
            mode="lines",
            name="45° line",
            line=dict(dash="dash", color="#888"),
        )
    )
    fig.update_layout(
        title=f"{chain.underlying} Black-Scholes vs Market",
        xaxis_title="Market price",
        yaxis_title="Model price (GARCH σ)",
        template="plotly_white",
    )
    return fig
